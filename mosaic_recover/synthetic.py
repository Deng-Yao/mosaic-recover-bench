"""Synthetic chat-like text lines and exact block-mean mosaics.

Everything here is generated from scratch (no real screenshots): render a
string with a system font, apply an exact B x B block-mean mosaic, and return
the observed block grid as a MosaicRegion.  Used by benchmarks/ and tests/.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from .engine import FontSpec, TemplateBank, common_charset, decode, gb2312_level1
from .regions import MosaicRegion


@dataclass
class SyntheticLine:
    text: str
    block: int
    spec: FontSpec
    pen_x: int          # glyph drawing origin (x of the first character)
    ytop: int           # glyph drawing origin (y)
    region: MosaicRegion
    bg: float
    ink: float

    def summary(self) -> str:
        r = self.region
        return (f"text={self.text!r} block={self.block}px pen=({self.pen_x},{self.ytop}) "
                f"region={r.rows}x{r.cols} blocks ({r.cols * r.block}px wide)")


def hanzi_alphabet() -> list[str]:
    """GB2312 level-1 hanzi only (3755 common characters)."""
    return gb2312_level1()


def make_line(text: str, block: int, spec: FontSpec, pen_x: int = 7, ytop: int = 6,
              bg: float = 238.0, ink: float = 25.0, pad: int = 6) -> SyntheticLine:
    """Render `text` and return the exact block-mean mosaic region covering it.

    The mosaic grid is anchored at (0, 0); the text may start at any sub-block
    offset (pen_x, ytop).  Block means are taken over the full B x B block.
    """
    adv = spec.adv
    W = int(np.ceil(adv * len(text))) + 60
    H = spec.size + 24
    # snap canvas to a whole number of blocks
    Wb = ((W + block - 1) // block) * block
    Hb = ((H + block - 1) // block) * block
    im = Image.new("L", (Wb, Hb), 0)
    ImageDraw.Draw(im).text((pen_x, ytop), text, font=spec.load(), fill=255, anchor="la")
    alpha = np.asarray(im, dtype=np.float32) / 255.0
    # block means of coverage alpha
    rows, cols = Hb // block, Wb // block
    ablk = alpha.reshape(rows, block, cols, block).mean(axis=(1, 3))
    # observed grey = bg + (ink - bg) * ablk
    values = bg + (ink - bg) * ablk

    # region = blocks touched by the glyph advance box (padded by one block each side
    # only when they carry ink), i.e. bounding box of blocks with ablk > 0.004
    nz = np.argwhere(ablk > 0.004)
    r0, c0 = nz.min(axis=0)
    r1, c1 = nz.max(axis=0)
    reg = MosaicRegion(row=int(r0), col=int(c0), rows=int(r1 - r0 + 1), cols=int(c1 - c0 + 1),
                       x0=int(c0) * block, y0=int(r0) * block, block=block,
                       values=values[r0:r1 + 1, c0:c1 + 1].copy())
    return SyntheticLine(text=text, block=block, spec=spec, pen_x=pen_x, ytop=ytop,
                         region=reg, bg=bg, ink=ink)


def decode_line(line: SyntheticLine, bank: TemplateBank, n_cells: int | None = None,
                beam: int = 5, topk: int = 10, ink_sign: int = -1):
    """Decode a synthetic line assuming the true alignment is known."""
    n = len(line.text) if n_cells is None else n_cells
    # TemplateBank draws the glyph at template offset (x_off, y_off); the pen
    # passed to decode is the template origin, so subtract that offset.
    xs = line.pen_x - bank.x_off
    ys = line.ytop - bank.y_off
    return decode(line.region, bank, n, x_start=xs, ytop=ys, bg=line.bg,
                  ink_sign=ink_sign, beam=beam, topk_report=topk)


def decode_with_offset_search(line: SyntheticLine, bank: TemplateBank, n_cells: int | None = None,
                              dx: int = 4, dy: int = 3, beam: int = 2, topk: int = 10):
    """Decode without knowing the exact alignment: search small offsets."""
    n = len(line.text) if n_cells is None else n_cells
    best = None
    for ddx in range(-dx, dx + 1):
        for ddy in range(-dy, dy + 1):
            r = decode_line(line, bank, n, beam=beam, topk=topk) if False else None
            xs = line.pen_x - bank.x_off + ddx
            ys = line.ytop - bank.y_off + ddy
            res = decode(line.region, bank, n, x_start=xs, ytop=ys, bg=line.bg,
                         ink_sign=-1, beam=beam, topk_report=topk)
            if best is None or res.r2 > best.r2:
                best = res
    return best


def evaluate(pred_text: str, cells, truth: str, topk: int = 10) -> dict:
    """Character-level exact-match stats for one decoded line."""
    hit1 = hit5 = hitk = 0
    for k, cell in enumerate(cells):
        cand = [c for c, _ in cell.top]
        if k < len(truth):
            hit1 += int(bool(cand) and cand[0] == truth[k])
            hit5 += int(truth[k] in cand[:5])
            hitk += int(truth[k] in cand[:topk])
    return dict(top1=hit1, top5=hit5, top15=hitk, exact=int(pred_text == truth))


def render_pair_image(text: str, block: int, spec: FontSpec, out_png: str,
                      labels: tuple[str, str] | None = None) -> None:
    """Save a two-panel image: original text vs its pixelated version."""
    from PIL import Image as I

    if labels is None:
        labels = ("Original", f"{block}px mosaic")

    adv = spec.adv
    W = int(np.ceil(adv * len(text))) + 48
    H = spec.size + 28
    im = I.new("RGB", (W * 2 + 12, H + 30), (250, 250, 250))
    d = ImageDraw.Draw(im)
    f = spec.load()
    # left: original
    d.text((16, 8), text, font=f, fill=(25, 25, 25), anchor="la")
    # right: mosaic
    small = I.new("L", (W, H), 238)
    ImageDraw.Draw(small).text((16, 8), text, font=f, fill=25, anchor="la")
    a = np.asarray(small, dtype=np.float32)
    rows, cols = H // block, W // block
    m = a[:rows * block, :cols * block].reshape(rows, block, cols, block).mean(axis=(1, 3))
    mosaic = np.kron(m, np.ones((block, block), dtype=np.float32))
    im.paste(I.fromarray(np.clip(mosaic, 0, 255).astype(np.uint8)).convert("RGB"), (W + 12, 0))
    try:
        d.text((16, H + 4), labels[0], fill=(90, 90, 90))
        d.text((W + 28, H + 4), labels[1], fill=(90, 90, 90))
    except Exception:
        pass
    im.save(out_png)
