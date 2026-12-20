"""Other mask types on the same synthetic chat line (MS YaHei 14px).

We compare what happens to the SAME text line under several redaction methods
that people commonly use in screenshot editors:

  * pixelation mosaic (the main benchmark object, for reference; block-level
    decoder, same 653-character alphabet as the pixel-level cases below)
  * Gaussian blur (sigma 1.0 / 2.0 / 3.0 px)
  * a semi-transparent black brush (90% / 95% / 99% opaque black)
  * 100% solid black (opaque fill) and cropping  -> should be unrecoverable

The decoder is the same template-matching engine at pixel level:
  - for blur: each glyph template is blurred with the same Gaussian, then the
    blurred glyphs are summed and compared to the observed image (R^2);
  - for a translucent brush: the observed image is contrast-stretched back to
    [ink, bg] and decoded like clear text.  A brush is just a linear contrast
    reduction, so the pixel evidence is unchanged until quantization kills it;
  - for solid black / crop: there is nothing to fit -> no result.

Outputs: results/other_masks.json, results/other_masks.csv,
         results/figures/other_masks.png
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import FontSpec, TemplateBank, find_any_cjk_font, decode, MosaicRegion

TEXT = "本月团队发了奖金"
BG, INK = 238.0, 25.0
SIZE = 14


def render_clear(spec: FontSpec, text: str, pen_x: int, ytop: int, W: int, H: int):
    im = Image.new("L", (W, H), int(BG))
    ImageDraw.Draw(im).text((pen_x, ytop), text, font=spec.load(), fill=int(INK), anchor="la")
    return np.asarray(im, dtype=np.float32)


def gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    # separable 1-D Gaussian convolution, zero-padded at the border
    r = max(1, int(round(3 * sigma)))
    xs = np.arange(-r, r + 1)
    k = np.exp(-0.5 * (xs / sigma) ** 2)
    k /= k.sum()
    out = arr.astype(np.float32)
    out = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), 1, out)
    out = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), 0, out)
    return out


def blur_templates(bank: TemplateBank, sigma: float) -> TemplateBank:
    """Return a shallow copy of the bank whose templates are Gaussian-blurred."""
    import copy
    b = copy.copy(bank)
    T = np.empty_like(bank.templates)
    for i in range(len(bank.chars)):
        T[i] = gaussian_blur(bank.templates[i], sigma)
    b.templates = T
    b._flat = T.reshape(len(bank.chars), -1)
    return b


def pixel_region(img: np.ndarray) -> MosaicRegion:
    """A block=1 region covering the full image (pixel-level decoding)."""
    H, W = img.shape
    return MosaicRegion(row=0, col=0, rows=H, cols=W, x0=0, y0=0, block=1, values=img.astype(np.float32))


def run_case(name: str, observed: np.ndarray, bank: TemplateBank, spec: FontSpec, pen_x: int, ytop: int,
             n_cells: int, beam: int = 3, topk: int = 5, bg: float = BG):
    """Decode a processed image (observed: 0..255 grey, dark text on light bg)."""
    reg = pixel_region(observed)
    xs = pen_x - bank.x_off
    ys = ytop - bank.y_off
    res = decode(reg, bank, n_cells, x_start=xs, ytop=ys, bg=bg, ink_sign=-1, beam=beam, topk_report=topk)
    hit1 = sum(1 for k, c in enumerate(res.cells) if c.top and c.top[0][0] == TEXT[k])
    hit5 = sum(1 for k, c in enumerate(res.cells) if TEXT[k] in [x for x, _ in c.top[:5]])
    return dict(case=name, pred=res.text, r2=round(res.r2, 4), k=round(float(res.k), 1),
                top1_chars=hit1, top5_chars=hit5, n_cells=n_cells)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts-dir", default=None)
    args = ap.parse_args(argv)
    font_path = find_any_cjk_font(args.fonts_dir)
    if not font_path:
        raise SystemExit("no CJK font available")
    spec = FontSpec(font_path, 0, SIZE)
    W, H = 14 * len(TEXT) + 48, SIZE + 26
    pen_x, ytop = 16, 6
    clean = render_clear(spec, TEXT, pen_x, ytop, W, H)

    # alphabet: common hanzi from the common-word list + the text's own chars
    words_file = ROOT / "benchmarks" / "data" / "common_words_zh.txt"
    common = sorted(set("".join(w.strip() for w in words_file.read_text(encoding="utf-8").splitlines() if w.strip())))
    alphabet = sorted(set(common) | set(TEXT))
    print("alphabet:", len(alphabet), "font:", Path(font_path).name)

    # pixel-level bank (pad big enough for blur tails)
    pad = 14
    base_bank = TemplateBank(spec, alphabet, w=int(round(spec.adv)) + 2 * pad + 6,
                             h=SIZE + 2 * pad + 6, x_off=pad + 2, y_off=pad + 2)
    out_dir = ROOT / "results"
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)
    rows = []
    panels: list[tuple[str, np.ndarray]] = [("original (synthetic, MS YaHei 14px)", clean)]
    t0 = time.time()

    # --- 1) Gaussian blur ---------------------------------------------------
    for sigma in (1.0, 2.0, 3.0):
        obs = gaussian_blur(clean, sigma)
        bank = blur_templates(base_bank, sigma)
        r = run_case(f"gaussian_blur_sigma{sigma}", obs, bank, spec, pen_x, ytop, len(TEXT))
        r["sigma"] = sigma
        rows.append(r)
        panels.append((f"Gaussian blur sigma={sigma:.1f}  ->  {r['top1_chars']}/{len(TEXT)} chars", obs))
        print("blur", sigma, "->", r["pred"], "R2", r["r2"], "top1", r["top1_chars"], "/", len(TEXT), flush=True)

    # --- 2) semi-transparent black brush -----------------------------------
    # out = (1 - t) * clean ; with t = opacity of the black brush
    for t in (0.90, 0.95, 0.99):
        obs = np.clip((1 - t) * clean, 0, 255)                # brush-over: image -> mostly black
        obs = np.round(obs)                                   # 8-bit quantisation of the screenshot
        # "contrast stretch": linear rescale back using known bubble bg / ink extremes
        lo, hi = float(obs.min()), float(obs.max())
        if hi - lo < 1.0:
            r = dict(case=f"translucent_brush_{int(t*100)}pct", pred="(no information: 0-1 level left)", r2=0.0,
                     k=0.0, top1_chars=0, top5_chars=0, n_cells=len(TEXT), opacity=t)
            rows.append(r); print("brush", t, "-> no information", flush=True); continue
        stretched = (obs - lo) / (hi - lo) * (BG - INK) + INK
        r = run_case(f"translucent_brush_{int(t*100)}pct", stretched, base_bank, spec, pen_x, ytop, len(TEXT))
        r["opacity"] = t
        rows.append(r)
        panels.append((f"black brush {int(t*100)}% opaque, contrast-stretched  ->  {r['top1_chars']}/{len(TEXT)} chars", stretched))
        print("brush", t, "->", r["pred"], "R2", r["r2"], "top1", r["top1_chars"], "/", len(TEXT), flush=True)

    # --- 3) pixelation 9px reference (block-mean decoder on the same line) ---
    from mosaic_recover import make_line, decode_line
    line9 = make_line(TEXT, 9, spec, pen_x=pen_x, ytop=ytop, bg=BG, ink=INK)
    res9 = decode_line(line9, TemplateBank(spec, alphabet), beam=3, topk=5)
    hit1 = sum(1 for k, c in enumerate(res9.cells) if c.top and c.top[0][0] == TEXT[k])
    hit5 = sum(1 for k, c in enumerate(res9.cells) if TEXT[k] in [x for x, _ in c.top[:5]])
    rows.append(dict(case="pixelation_9px_reference", pred=res9.text, r2=round(res9.r2, 4), k=round(float(res9.k), 1),
                     top1_chars=hit1, top5_chars=hit5, n_cells=len(TEXT)))
    print("pixelation 9px ->", res9.text, "R2", round(res9.r2, 4), "top1", hit1, "/", len(TEXT), flush=True)
    # visual: the actual block-mean mosaic of the same clean panel (9px grid at 0,0)
    rows9, cols9 = H // 9, W // 9
    m9 = clean[:rows9 * 9, :cols9 * 9].reshape(rows9, 9, cols9, 9).mean(axis=(1, 3))
    mosaic9 = np.full_like(clean, BG)
    mosaic9[:rows9 * 9, :cols9 * 9] = np.kron(m9, np.ones((9, 9), dtype=np.float32))
    panels.append((f"pixelation 9px blocks (block decoder, {len(alphabet)}-char alphabet)  ->  {hit1}/{len(TEXT)} chars", mosaic9))

    # --- 4) solid black (100%) & crop ---------------------------------------
    rows.append(dict(case="solid_black_100pct", pred="(unrecoverable: no original pixels)", r2=0.0, k=0.0,
                     top1_chars=0, top5_chars=0, n_cells=len(TEXT), opacity=1.0))
    rows.append(dict(case="crop", pred="(unrecoverable: region removed)", r2=0.0, k=0.0,
                     top1_chars=0, top5_chars=0, n_cells=len(TEXT)))
    panels.append(("solid black 100% opaque (or cropped away)  ->  no pixel evidence left", np.zeros_like(clean)))
    print("solid black / crop -> unrecoverable by construction")

    with open(out_dir / "other_masks.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["case", "pred", "r2", "k", "top1_chars", "top5_chars", "n_cells"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in w.fieldnames})
    (out_dir / "other_masks.json").write_text(json.dumps(dict(text=TEXT, font=Path(font_path).name,
                                                               size=SIZE, seconds=round(time.time() - t0, 1),
                                                               rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved results/other_masks.csv/.json in", round(time.time() - t0, 1), "s")

    # ---- figure -------------------------------------------------------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    cjk = None
    try:
        cjk = font_manager.FontProperties(fname=font_path)
    except Exception:
        pass
    # two columns; each panel is the actual processed image (not an illustration)
    ncol = 2
    nrow = (len(panels) + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(11.6, 1.62 * nrow + 0.55), dpi=150)
    for ax, (label, img) in zip(axes.ravel(), panels):
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="nearest", aspect="auto")
        ax.set_axis_off()
        ax.set_title(label, loc="left", fontsize=8.6, fontproperties=cjk)
    for ax in axes.ravel()[len(panels):]:
        ax.set_axis_off()
    fig.suptitle("Same synthetic line, different redactions (MS YaHei 14px, 653-character alphabet):\n"
                 "blur and translucent brushes leak; opaque black does not. Predictions and R^2: results/other_masks.json",
                 fontsize=9.8, fontproperties=cjk)
    fig.tight_layout(h_pad=0.55, rect=(0, 0, 1, 0.925))
    fig.savefig(out_dir / "figures" / "other_masks.png")
    plt.close(fig)
    print("saved results/figures/other_masks.png (actual processed images)")


if __name__ == "__main__":
    main()
