"""Template-matching engine for pixelation-mosaic text recovery (for research).

Mosaic model
------------
A pixelation mosaic replaces every B x B block with the mean colour of that
block.  For text rendered with coverage alpha in [0, 1] on a bubble of
background BG with ink value INK::

    original pixel  = BG + (INK - BG) * alpha
    observed block  = mean(original pixels)
    contrast D      = (observed - BG) * sign = |INK - BG| * mean(alpha over block)

where sign = -1 for dark text on a light bubble and +1 for light text on a
dark bubble.  A candidate (character, font, size, pen position) therefore
predicts a contrast pattern over the block grid by rendering the glyph and
box-filtering its anti-aliased coverage.  Candidates are scored by the
coefficient of determination R^2 after fitting the single scalar contrast K::

    K = (P . D) / (P . P),      R^2 = 1 - |D - K P|^2 / |D|^2

High R^2 is NOT proof of a correct answer: with few blocks per character many
different strings fit almost perfectly.  See docs/negative-results.md.

Dependencies: numpy + Pillow.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .regions import MosaicRegion


# --------------------------------------------------------------------------- #
# Character sets
# --------------------------------------------------------------------------- #
def gb2312_level1() -> list[str]:
    """3755 common simplified Chinese characters (GB2312 level 1)."""
    out = []
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def common_charset(extra: str = "") -> list[str]:
    """ASCII printable + common CJK punctuation + GB2312 level-1 hanzi."""
    ascii_chars = [chr(i) for i in range(0x21, 0x7F)] + [" "]
    punct = list("，。？！、；：""''（）《》【】…—～·")
    return list(dict.fromkeys(ascii_chars + punct + gb2312_level1() + list(extra)))


# --------------------------------------------------------------------------- #
# Fonts and templates
# --------------------------------------------------------------------------- #
@dataclass
class FontSpec:
    path: str
    index: int = 0
    size: int = 14
    advance: float | None = None     # pen advance of a full-width hanzi

    def load(self) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(self.path, self.size, index=self.index)

    @property
    def adv(self) -> float:
        if self.advance is not None:
            return self.advance
        return self.load().getlength("测")

    @property
    def name(self) -> str:
        return f"{Path(self.path).name}#{self.index}@{self.size}"


DEFAULT_FONTS = [
    # (file name, ttc index, human label, platform hint)
    ("msyh.ttc", 0, "Microsoft YaHei", "Windows wechat"),
    ("msyhbd.ttc", 0, "Microsoft YaHei Bold", "Windows"),
    ("msyhl.ttc", 0, "Microsoft YaHei Light", "Windows"),
    ("simhei.ttf", 0, "SimHei", "Windows"),
    ("Deng.ttf", 0, "DengXian", "Windows Office"),
    ("simsun.ttc", 0, "SimSun", "Windows"),
]


FONT_FALLBACKS = ["msyh.ttc", "msyh.ttf", "simhei.ttf", "Deng.ttf", "simsun.ttc",
                  "NotoSansCJK-Regular.ttc", "NotoSansCJKsc-Regular.otf", "NotoSansSC-Regular.otf",
                  "NotoSansCJK-Regular.otf", "SourceHanSansSC-Regular.otf",
                  "wqy-zenhei.ttc", "wqy-microhei.ttc", "PingFang.ttc"]


def find_font(name: str, fonts_dir: str | None = None) -> str | None:
    """Search common font directories (recursively) for a font file.

    If the environment variable MOSAIC_FONTS_DIR is set it is searched first
    (handy on CI machines and for testing with a specific font set).
    """
    import os
    env_dir = os.environ.get("MOSAIC_FONTS_DIR")
    if fonts_dir:
        cands = [Path(fonts_dir)]
    elif env_dir:
        # explicit override: use ONLY this directory (reproducible tests / CI)
        cands = [Path(env_dir)]
    else:
        cands = [Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                 Path.home() / ".fonts", Path.home() / ".local/share/fonts",
                 Path.home() / "Library" / "Fonts", Path("/System/Library/Fonts")]
    for d in cands:
        p = d / name
        if p.exists():
            return str(p)
    for d in cands:
        if not d.is_dir():
            continue
        try:
            for p in d.rglob(name):
                return str(p)
        except OSError:
            continue
    return None


def find_any_cjk_font(fonts_dir: str | None = None) -> str | None:
    """Return the first available CJK font among common candidates."""
    for name in FONT_FALLBACKS:
        p = find_font(name, fonts_dir)
        if p:
            return p
    return None


def render_alpha(font: ImageFont.FreeTypeFont, text: str, w: int, h: int,
                 x: int = 0, y: int = 0) -> np.ndarray:
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((x, y), text, font=font, fill=255, anchor="la")
    return np.asarray(im, dtype=np.float32) / 255.0


class TemplateBank:
    """Alpha templates for one font/size, cached as a flat (N, h*w) matrix."""

    def __init__(self, spec: FontSpec, chars: Sequence[str], w: int | None = None,
                 h: int | None = None, x_off: int = 2, y_off: int = 0):
        self.spec = spec
        self.font = spec.load()
        self.chars = list(chars)
        self.x_off, self.y_off = x_off, y_off
        self.w = w if w is not None else int(round(spec.adv)) + 12
        self.h = h if h is not None else spec.size + 16
        self.templates = np.stack([render_alpha(self.font, ch, self.w, self.h, x_off, y_off)
                                   for ch in chars])
        self._flat = self.templates.reshape(len(chars), -1)

    def block_weights(self, pen_x: int, ytop: int, region: MosaicRegion) -> np.ndarray:
        """Area fraction of each template pixel inside each mosaic block.

        Template pixel (i, j) sits at global (ytop + i, pen_x + j).  Because the
        glyph was drawn at template offset (x_off, y_off), the glyph's drawing
        origin is at global (pen_x + x_off, ytop + y_off).
        Returns (rows*cols, h*w).
        """
        H, W = self.h, self.w
        out = np.zeros((region.rows, region.cols, H, W), dtype=np.float32)
        b = region.block
        for r in range(region.rows):
            gy0 = region.y0 + r * b
            for c in range(region.cols):
                gx0 = region.x0 + c * b
                ix0 = max(0, gx0 - pen_x); ix1 = min(W, gx0 + b - pen_x)
                iy0 = max(0, gy0 - ytop); iy1 = min(H, gy0 + b - ytop)
                if ix1 > ix0 and iy1 > iy0:
                    out[r, c, iy0:iy1, ix0:ix1] = 1.0 / (b * b)
        return out.reshape(region.rows * region.cols, H * W)

    def cell_contrib(self, pen_x: int, ytop: int, region: MosaicRegion) -> np.ndarray:
        """Predicted contrast pattern (in alpha units) per character at a pen
        position.  Returns (N, n_blocks)."""
        W = self.block_weights(pen_x, ytop, region)
        return self._flat @ W.T


# --------------------------------------------------------------------------- #
# Decoding
# --------------------------------------------------------------------------- #
@dataclass
class CellResult:
    index: int
    x: int
    top: list[tuple[str, float]]
    chosen: str = ""

    def top_str(self, n: int = 5) -> str:
        return " ".join(f"{c}:{s:.4f}" for c, s in self.top[:n])


@dataclass
class DecodeResult:
    text: str
    r2: float
    k: float
    cells: list[CellResult]
    font: FontSpec
    x_start: int
    ytop: int
    n_cells: int
    region: MosaicRegion
    predicted: np.ndarray | None = None

    def summary(self) -> str:
        return (f"font={self.font.name} x_start={self.x_start} ytop={self.ytop} "
                f"n={self.n_cells} R2={self.r2:.4f} K={self.k:.1f} text={self.text}")


def _r2(P: np.ndarray, D: np.ndarray) -> tuple[float, float]:
    pp = float(P @ P)
    if pp < 1e-9:
        return -1e9, 0.0
    kk = float(P @ D) / pp
    resid = D - kk * P
    return 1.0 - float(resid @ resid) / float(D @ D), kk


def decode(region: MosaicRegion, bank: TemplateBank, n_cells: int, x_start: float, ytop: int,
           bg: float = 238.0, ink_sign: int = -1, beam: int = 8, topk_report: int = 8,
           passes: int = 6) -> DecodeResult:
    """Decode `n_cells` characters starting at pen x_start / top ytop.

    bg : bubble background value in the analysed channel.
    ink_sign : -1 for dark text on light bubble, +1 for light text on dark bubble.
    """
    adv = bank.spec.adv
    nb = region.rows * region.cols
    D = ((region.values - bg) * ink_sign).reshape(-1).astype(np.float32)
    contrib = np.zeros((n_cells, len(bank.chars), nb), dtype=np.float32)
    for k in range(n_cells):
        contrib[k] = bank.cell_contrib(int(round(x_start + k * adv)), int(ytop), region)

    beams: list[tuple[float, list[int], np.ndarray]] = [(-1e9, [], np.zeros(nb, dtype=np.float32))]
    for k in range(n_cells):
        cand = []
        for _, idxs, P in beams:
            C = contrib[k]
            Q = P[None, :] + C
            sc = (Q @ D) / (np.linalg.norm(Q, axis=1) + 1e-9)
            order = np.argsort(-sc)[:beam]
            for j in order:
                Q2 = P + C[j]
                r2, _ = _r2(Q2, D)
                cand.append((r2, idxs + [int(j)], Q2))
        cand.sort(key=lambda t: -t[0])
        seen = set()
        beams = []
        for sc, idxs, P in cand:
            key = tuple(idxs)
            if key in seen:
                continue
            seen.add(key)
            beams.append((sc, idxs, P))
            if len(beams) >= beam:
                break
    _, best_idxs, P = beams[0]

    # coordinate-ascent refinement (re-score each cell against the others)
    idxs = list(best_idxs)
    for _ in range(passes):
        improved = False
        for k in range(n_cells):
            base = P - contrib[k, idxs[k]]
            Q = base[None, :] + contrib[k]
            sc = (Q @ D) / (np.linalg.norm(Q, axis=1) + 1e-9)
            j = int(np.argmax(sc))
            if j != idxs[k]:
                idxs[k] = j
                improved = True
            P = base + contrib[k, idxs[k]]
        if not improved:
            break
    r2, kk = _r2(P, D)

    cells: list[CellResult] = []
    for k in range(n_cells):
        base = P - contrib[k, idxs[k]]
        Q = base[None, :] + contrib[k]
        sc = (Q @ D) / (np.linalg.norm(Q, axis=1) + 1e-9)
        order = np.argsort(-sc)[:topk_report]
        cells.append(CellResult(index=k, x=int(round(x_start + k * adv)),
                                top=[(bank.chars[j], float(sc[j])) for j in order],
                                chosen=bank.chars[idxs[k]]))
    predicted = (kk * P).reshape(region.rows, region.cols)
    return DecodeResult(text="".join(c.chosen for c in cells), r2=r2, k=kk, cells=cells,
                        font=bank.spec, x_start=int(round(x_start)), ytop=int(ytop),
                        n_cells=n_cells, region=region, predicted=predicted)
