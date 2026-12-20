"""Unit tests for mosaic_recover (synthetic data only).

Run with ``python tests/run_tests.py`` (no pytest required) or ``pytest``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import (FontSpec, TemplateBank, MosaicRegion, gb2312_level1,
                            find_any_cjk_font, make_line, decode_line)
from mosaic_recover.regions import detect_mosaic_regions


def _spec():
    p = find_any_cjk_font()
    if not p:
        raise RuntimeError("no CJK font available (need Microsoft YaHei / SimHei / Noto Sans CJK / WenQuanYi)")
    return FontSpec(p, 0, 14)


def test_gb2312_level1_size():
    han = gb2312_level1()
    assert len(han) == 3755
    assert "啊" in han and "座" in han


def test_region_detection_finds_handcrafted_mosaic():
    """Detector geometry is exact on a mosaic built from explicit block values.

    This test does not depend on how a particular font / Pillow / FreeType
    build rasterises glyphs: the image is painted block by block.
    """
    block, size = 9, 160
    bg, ink_blocks = 238, {(2, 3), (2, 4), (2, 5), (3, 4), (3, 5), (3, 6), (4, 5)}
    img = np.full((size, size, 3), 250, dtype=np.uint8)
    for r in range(size // block):
        for c in range(size // block):
            v = 150 if (r, c) in ink_blocks else bg
            img[r * block:(r + 1) * block, c * block:(c + 1) * block] = v
    regions, info = detect_mosaic_regions(img, block=block, bg_value=float(bg), ink_sign=-1)
    assert [(r.x0, r.y0, r.rows, r.cols) for r in regions] == [(3 * block, 2 * block, 3, 4)]
    assert info["ink_cells"] == len(ink_blocks)


def test_block_mean_model_is_exact():
    """For a synthetic block-mean mosaic, the true characters fit with R^2 ~ 1 and
    are recovered exactly at 3px blocks."""
    spec = _spec()
    bank = TemplateBank(spec, gb2312_level1())
    line = make_line("今天天气不错", 3, spec, pen_x=7, ytop=6)
    res = decode_line(line, bank, beam=5)
    assert res.text == "今天天气不错"
    assert res.r2 > 0.999
    assert abs(res.k - (line.bg - line.ink)) < 3


def test_region_detection_finds_synthetic_mosaic():
    """The block-mean mosaic of a synthetic dark-text line is detected as a region.

    Glyph pixel footprints differ slightly between fonts and Pillow versions, so
    the expected box is computed from the rounded image itself rather than from
    the pre-quantisation ``reg`` geometry.  A faint edge block may round back to
    the background value and then correctly is not reported as ink.
    """
    spec = _spec()
    line = make_line("今天天气不错", 9, spec, pen_x=6, ytop=6)
    reg = line.region
    img = np.full((reg.y0 + reg.height + 20, reg.x0 + reg.width + 20, 3), 250, dtype=np.uint8)
    for r in range(reg.rows):
        for c in range(reg.cols):
            v = int(round(reg.values[r, c]))
            img[reg.y0 + r * 9: reg.y0 + r * 9 + 9, reg.x0 + c * 9: reg.x0 + c * 9 + 9] = v
    # Independent oracle: bounding box of blocks whose rounded value is ink.
    rows, cols = img.shape[0] // 9, img.shape[1] // 9
    grid = img[:rows * 9:9, :cols * 9:9, 0].astype(np.float32)
    rr, cc = np.nonzero(grid <= 238 - 2.5)
    assert len(rr) >= 2, "synthetic line produced no detectable ink blocks"
    expected = (int(cc.min()) * 9, int(rr.min()) * 9, int(rr.max() - rr.min() + 1),
                int(cc.max() - cc.min() + 1))
    regions, info = detect_mosaic_regions(img, block=9, bg_value=238.0, ink_sign=-1)
    got = [(r.x0, r.y0, r.rows, r.cols) for r in regions]
    assert expected in got, (expected, got)


def test_small_blocks_recover_large_blocks_do_not():
    """Sanity: 3px blocks recover a line, 9px blocks do not."""
    spec = _spec()
    bank = TemplateBank(spec, gb2312_level1())
    text = "祝你明天面试顺利"
    small = decode_line(make_line(text, 3, spec, pen_x=6, ytop=6), bank, beam=5)
    big = decode_line(make_line(text, 9, spec, pen_x=6, ytop=6), bank, beam=5)
    assert small.text == text
    assert big.text != text


def test_decode_length_matches_n_cells():
    spec = _spec()
    bank = TemplateBank(spec, gb2312_level1()[:200])
    line = make_line("你好世界", 5, spec, pen_x=6, ytop=6)
    res = decode_line(line, bank, n_cells=4, beam=2)
    assert len(res.text) == 4


def test_region_properties():
    reg = MosaicRegion(row=0, col=0, rows=2, cols=4, x0=10, y0=20, block=9, values=np.zeros((2, 4)))
    assert reg.width == 36 and reg.height == 18 and reg.n_blocks == 8
