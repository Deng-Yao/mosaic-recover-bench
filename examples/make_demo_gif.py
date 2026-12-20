"""Generate examples/demo.gif — an animated demo of pixelation leakage.

Every predicted string, hit count and R^2 value in the GIF is produced by the
real decoder (`mosaic_recover.decode_line`) on a SYNTHETIC line rendered with
a local CJK font (Microsoft YaHei 14 px on the machine that produced the
committed GIF).  No real screenshot is used.

Story: original line -> 3, 5, 7, 9, 12 px block-mean mosaics -> summary.
At small blocks the line comes back exactly; at 9 and 12 px the decoder
returns wrong characters while R^2 stays above 0.99 — the "R^2 trap".

Dependencies: numpy, Pillow (matplotlib is NOT needed).

Usage:
    python examples/make_demo_gif.py                  # writes examples/demo.gif
    python examples/make_demo_gif.py --text "明天下午三点开会" --out out.gif
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import FontSpec, TemplateBank, decode_line, find_any_cjk_font, gb2312_level1, make_line

TEXT = "这份方案周五提交"
BLOCKS = (3, 5, 7, 9, 12)
BG, INK = 238.0, 25.0

W, H = 960, 548
C_BG = (15, 23, 32)
C_PANEL = (24, 34, 48)
C_LINE = (40, 54, 72)
C_TEXT = (229, 233, 240)
C_MUTED = (148, 163, 184)
C_ACCENT = (56, 189, 248)
C_OK = (52, 211, 153)
C_BAD = (248, 113, 113)
C_WARN = (251, 191, 36)

PEN_X, YTOP = 16, 5
BASE_W, BASE_H = 14 * len(TEXT) + 48, 40
SCALE = 4          # integer nearest-neighbour upscale of the pixel evidence


# --------------------------------------------------------------------------- #
# fonts / text helpers
# --------------------------------------------------------------------------- #
def _bold_path(cjk_path: str) -> str:
    p = Path(cjk_path)
    for name in ("msyhbd.ttc", "msyhbd.ttf"):
        cand = p.with_name(name)
        if cand.exists():
            return str(cand)
    return cjk_path


def _font(cjk_path: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(_bold_path(cjk_path) if bold else cjk_path, size)
    except Exception:
        return ImageFont.truetype(cjk_path, size)


def _text(draw: ImageDraw.ImageDraw, xy, s: str, font, fill=C_TEXT, anchor="la") -> None:
    draw.text(xy, s, font=font, fill=fill, anchor=anchor)


# --------------------------------------------------------------------------- #
# pixel evidence
# --------------------------------------------------------------------------- #
def render_clean(spec: FontSpec, text: str) -> np.ndarray:
    """Clear synthetic chat line on a light bubble (before mosaic)."""
    im = Image.new("L", (BASE_W, BASE_H), int(BG))
    ImageDraw.Draw(im).text((PEN_X, YTOP), text, font=spec.load(), fill=int(INK), anchor="la")
    return np.asarray(im, dtype=np.float32)


def mosaic_grid(clean: np.ndarray, block: int) -> np.ndarray:
    """Full-canvas block means on the grid anchored at (0, 0) — exactly the
    values `make_line` hands to the decoder (pad to a whole number of blocks)."""
    h, w = clean.shape
    hb, wb = -(-h // block) * block, -(-w // block) * block
    pad = np.full((hb, wb), BG, dtype=np.float32)
    pad[:h, :w] = clean
    m = pad.reshape(hb // block, block, wb // block, block).mean(axis=(1, 3))
    return np.kron(m, np.ones((block, block), dtype=np.float32))


def upscale_gray(arr: np.ndarray, factor: int, radius: int = 14) -> Image.Image:
    """Nearest-neighbour upscale so blocks stay crisp; rounded corners."""
    g = np.clip(np.round(arr), 0, 255).astype(np.uint8)
    im = Image.fromarray(g).resize((arr.shape[1] * factor, arr.shape[0] * factor), Image.NEAREST)
    rgb = Image.merge("RGB", (im, im, im))
    mask = Image.new("L", rgb.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, rgb.size[0] - 1, rgb.size[1] - 1), radius=radius, fill=255)
    out = Image.new("RGB", rgb.size, C_BG)
    out.paste(rgb, (0, 0), mask)
    return out


# --------------------------------------------------------------------------- #
# frames
# --------------------------------------------------------------------------- #
def _base(cjk: str):
    im = Image.new("RGB", (W, H), C_BG)
    d = ImageDraw.Draw(im)
    _text(d, (40, 24), "MosaicLeak", _font(cjk, 27, True), C_ACCENT)
    x = 40 + d.textlength("MosaicLeak", font=_font(cjk, 27, True)) + 14
    _text(d, (x, 34), "· how much Chinese text survives a pixelation mosaic?", _font(cjk, 17), C_TEXT)
    _text(d, (40, 66),
          "Synthetic demo · Microsoft YaHei 14 px · 8 hanzi · 3,755-glyph alphabet · decoder knows the exact pen position",
          _font(cjk, 13), C_MUTED)
    d.line((40, 94, 920, 94), fill=C_LINE, width=1)
    return im, d


def _pills(d: ImageDraw.ImageDraw, cjk: str, states: dict[int, str], current: int | None) -> None:
    """Bottom progress pills: 'todo' | 'ok' | 'bad'; `current` is highlighted."""
    x, y = 40, 494
    f = _font(cjk, 14, True)
    for b in BLOCKS:
        st = states.get(b, "todo")
        label = f"{b} px"
        w = int(d.textlength(label, font=f) + 30)
        if b == current:
            fill, outline, fg = C_ACCENT, C_ACCENT, (8, 20, 30)
        elif st == "ok":
            fill, outline, fg = (16, 52, 44), C_OK, C_OK
        elif st == "bad":
            fill, outline, fg = (58, 26, 28), C_BAD, C_BAD
        else:
            fill, outline, fg = C_PANEL, (51, 65, 85), C_MUTED
        d.rounded_rectangle((x, y, x + w, y + 32), radius=16, fill=fill, outline=outline, width=1)
        _text(d, (x + w / 2, y + 16), label, f, fg, anchor="mm")
        x += w + 10
    _text(d, (x + 6, y + 16), "← block size B", _font(cjk, 13), C_MUTED, anchor="lm")


def frame_intro(cjk: str) -> Image.Image:
    im, d = _base(cjk)
    _text(d, (W / 2, 200), "Can a template matcher read a pixelated chat line?", _font(cjk, 34, True), C_TEXT, anchor="mm")
    _text(d, (W / 2, 258), "Same synthetic line, five mosaic block sizes: 3, 5, 7, 9 and 12 px.", _font(cjk, 19), C_MUTED, anchor="mm")
    _text(d, (W / 2, 298), "We show the decoder's real output — including when it is wrong.", _font(cjk, 19), C_MUTED, anchor="mm")
    items = [("pixelation = block mean", C_ACCENT), ("template matching + beam search", C_TEXT), ("no language model", C_MUTED)]
    widths = [d.textlength(s, font=_font(cjk, 15, True)) + 36 for s, _ in items]
    x = (W - (sum(widths) + 2 * 14)) / 2
    for (s, col), w in zip(items, widths):
        d.rounded_rectangle((x, 356, x + w, 394), radius=19, fill=C_PANEL, outline=(51, 65, 85))
        _text(d, (x + w / 2, 375), s, _font(cjk, 15, True), col, anchor="mm")
        x += w + 14
    _text(d, (W / 2, 506), "Synthetic data only · research & education · MIT", _font(cjk, 13), C_MUTED, anchor="mm")
    return im


def frame_original(cjk: str, clean: np.ndarray) -> Image.Image:
    im, d = _base(cjk)
    panel = upscale_gray(clean, SCALE)
    im.paste(panel, ((W - panel.size[0]) // 2, 122))
    _text(d, (W / 2, 122 + panel.size[1] + 16), "original · clear synthetic text", _font(cjk, 15), C_MUTED, anchor="mm")
    _text(d, (40, 378), "This is the hidden line. The decoder will only see block averages.", _font(cjk, 21), C_TEXT)
    _text(d, (40, 420), "Font, size, pen position and character count are given to the decoder — the best case for an attacker.",
          _font(cjk, 15), C_MUTED)
    _pills(d, cjk, {}, current=None)
    return im


def frame_result(cjk: str, clean: np.ndarray, block: int, res, truth: str, states: dict[int, str]) -> Image.Image:
    im, d = _base(cjk)
    ok = res.text == truth
    n = len(truth)
    hits = sum(1 for k, c in enumerate(res.cells) if c.top and c.top[0][0] == truth[k])

    # --- the actual pixel evidence the decoder fitted ------------------------
    shown = mosaic_grid(clean, block)
    panel = upscale_gray(shown, SCALE)
    im.paste(panel, ((W - panel.size[0]) // 2, 114))
    rows, cols = shown.shape[0] // block, shown.shape[1] // block
    _text(d, (W / 2, 114 + panel.size[1] + 14),
          f"pixelation mosaic · B = {block} px · grid {rows} × {cols} blocks", _font(cjk, 15), C_MUTED, anchor="mm")

    # --- headline ------------------------------------------------------------
    _text(d, (40, 354), f"B = {block} px", _font(cjk, 26, True), C_TEXT)
    xx = 40 + d.textlength(f"B = {block} px", font=_font(cjk, 26, True)) + 16
    _text(d, (xx, 364), f"one number per {block} × {block} px of original", _font(cjk, 15), C_MUTED)

    # --- the decoder's answer ------------------------------------------------
    _text(d, (40, 392), "Decoder's answer:" if ok else "Decoder's answer — wrong:", _font(cjk, 15), C_MUTED)
    _text(d, (40, 414), res.text, _font(cjk, 36, True), C_OK if ok else C_BAD)
    verdict = "MATCH: whole line exact" if ok else f"WRONG: only {hits}/{n} characters right"
    _text(d, (920, 432), f"{verdict}   ·   top-1 chars {hits}/{n}", _font(cjk, 16, True), C_OK if ok else C_BAD, anchor="ra")

    # --- the fit score -------------------------------------------------------
    warn = (not ok) and res.r2 > 0.99
    r2s = f"R² = {res.r2:.4f}" + ("   ← R² is ~1 even though the text is wrong!" if warn else "")
    _text(d, (920, 458), r2s, _font(cjk, 15, True), C_WARN if warn else C_MUTED, anchor="ra")

    states = dict(states)
    states[block] = "ok" if ok else "bad"
    _pills(d, cjk, states, current=block)
    return im


def frame_summary(cjk: str, results: list[dict]) -> Image.Image:
    im, d = _base(cjk)
    _text(d, (40, 120), "What this synthetic demo shows", _font(cjk, 28, True), C_TEXT)
    good = [r["block"] for r in results if r["ok"]]
    bad = [r for r in results if not r["ok"]]
    r2_wrong = [r["r2"] for r in bad]
    y = 182
    rows = []
    if good:
        rows.append((C_OK, "OK", f"{', '.join(str(b) for b in good)} px blocks: the line is recovered exactly, character for character."))
    if bad:
        rows.append((C_BAD, "x", f"{', '.join(str(r['block']) for r in bad)} px blocks: the decoder returns nonsense — "
                                f"yet R² = {min(r2_wrong):.3f}–{max(r2_wrong):.3f}."))
    rows.append((C_WARN, "!", "A high fit score means \"fits the pixels\", not \"is the text\"."))
    for col, mark, s in rows:
        d.rounded_rectangle((40, y + 1, 74, y + 27), radius=7, fill=col)
        _text(d, (57, y + 14), mark, _font(cjk, 15, True), (8, 20, 30), anchor="mm")
        _text(d, (90, y), s, _font(cjk, 20, True if col == C_WARN else False), C_TEXT if col != C_WARN else C_WARN)
        y += 50
    y += 10
    d.line((40, y, 920, y), fill=C_LINE, width=1)
    y += 24
    _text(d, (40, y), "If you need to hide text in a screenshot, don't mosaic it:", _font(cjk, 19), C_TEXT)
    y += 38
    for s in ("•  Draw a 100% opaque solid block over the whole bubble, or crop the region out entirely.",
              "•  Blur and semi-transparent brushes also leak; re-render instead of editing pixels."):
        _text(d, (40, y), s, _font(cjk, 16), C_MUTED)
        y += 30
    _text(d, (W / 2, 506), "github.com/Deng-Yao/mosaic-recover-bench   ·   synthetic data only   ·   MIT",
          _font(cjk, 13), C_MUTED, anchor="mm")
    return im


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def build(text: str = TEXT, size: int = 14, beam: int = 5, fonts_dir: str | None = None,
          out: Path = ROOT / "examples" / "demo.gif"):
    font_path = find_any_cjk_font(fonts_dir)
    if not font_path:
        raise SystemExit("no CJK font available (pass --fonts-dir)")
    spec = FontSpec(font_path, 0, size)
    bank = TemplateBank(spec, gb2312_level1())
    clean = render_clean(spec, text)

    results = []
    for block in BLOCKS:
        # same pen/ytop convention as `python -m mosaic_recover demo`
        line = make_line(text, block, spec, pen_x=5 + block % 3, ytop=5, bg=BG, ink=INK)
        res = decode_line(line, bank, beam=beam, topk=10)
        ok = res.text == text
        hits = sum(1 for k, c in enumerate(res.cells) if c.top and c.top[0][0] == text[k])
        results.append(dict(block=block, text=res.text, r2=float(res.r2), k=float(res.k), ok=ok,
                            hits=hits, rows=int(line.region.rows), cols=int(line.region.cols)))
        print(f"B={block:2d}px  pred={res.text}  R2={res.r2:.4f}  top1={hits}/{len(text)}  {'OK' if ok else 'WRONG'}")

    frames: list[Image.Image] = []
    durations: list[int] = []
    frames.append(frame_intro(font_path)); durations.append(2000)
    frames.append(frame_original(font_path, clean)); durations.append(1800)

    states: dict[int, str] = {}
    for block, r in zip(BLOCKS, results):
        line = make_line(text, block, spec, pen_x=5 + block % 3, ytop=5, bg=BG, ink=INK)
        res = decode_line(line, bank, beam=beam, topk=10)
        frames.append(frame_result(font_path, clean, block, res, text, states))
        states[block] = "ok" if r["ok"] else "bad"
        durations.append(2600 if not r["ok"] else 1600)

    frames.append(frame_summary(font_path, results)); durations.append(4400)

    # one shared 128-colour palette for all frames, no dithering (crisp text)
    rgb = [f.convert("RGB") for f in frames]
    pal = rgb[len(rgb) // 2].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    qframes = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in rgb]
    out.parent.mkdir(parents=True, exist_ok=True)
    qframes[0].save(out, save_all=True, append_images=qframes[1:], duration=durations, loop=0,
                    optimize=True, disposal=2)
    print(f"wrote {out}  ({len(frames)} frames, {sum(durations) / 1000:.1f} s loop, {out.stat().st_size / 1024:.0f} KB)")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=TEXT)
    ap.add_argument("--size", type=int, default=14)
    ap.add_argument("--beam", type=int, default=5)
    ap.add_argument("--fonts-dir", default=None)
    ap.add_argument("--out", default=str(ROOT / "examples" / "demo.gif"))
    args = ap.parse_args(argv)
    build(args.text, args.size, args.beam, args.fonts_dir, Path(args.out))


if __name__ == "__main__":
    main()
