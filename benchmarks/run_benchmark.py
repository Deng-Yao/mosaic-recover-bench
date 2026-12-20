"""MosaicLeak benchmark: how much Chinese text survives an exact B-pixel mosaic?

Runs entirely on SYNTHETIC lines rendered from a system font (no real
screenshots are used or needed).  For every block size B we:

  1. render random 6-character lines with a random sub-block pen offset,
  2. replace every B x B block by its exact mean (the pixelation mosaic),
  3. ask the template-matching decoder (GB2312 level-1 hanzi, 3755 chars) to
     recover the line from the block means alone,
  4. measure top-1 / top-5 character accuracy and the share of lines recovered
     exactly.

Outputs
-------
results/benchmark.csv              one row per (font, size, block, alignment)
results/benchmark_summary.json     same data + metadata
results/figures/examples.png       original vs mosaic for several block sizes

The headline figure (safety_boundary.png, plus a Chinese edition) is drawn
separately from results/benchmark_summary.json by make_safety_boundary.py;
the R^2-trap figure is drawn by make_r2_trap.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import (FontSpec, TemplateBank, find_any_cjk_font, make_line,
                            decode_line, decode, gb2312_level1)

DEFAULT_SIZE = 14
NCHAR = 6


def load_font(fonts_dir: str | None = None):
    p = find_any_cjk_font(fonts_dir)
    if not p:
        raise SystemExit("No usable CJK font found. Install Microsoft YaHei / Noto Sans CJK / "
                         "WenQuanYi Zen Hei, or pass --fonts-dir.")
    return p


def bench_known_alignment(alphabet, font_path, size, blocks, trials, nchar, seed=0, beam=5):
    """Decoder knows the exact pen position (upper bound of what is possible)."""
    rng = random.Random(seed)
    spec = FontSpec(font_path, 0, size)
    bank = TemplateBank(spec, alphabet)
    rows = []
    for block in blocks:
        top1 = top5 = top15 = exact = 0
        examples = []
        for t in range(trials):
            text = "".join(rng.choice(alphabet) for _ in range(nchar))
            pen_x = 6 + rng.randint(0, block - 1)
            ytop = 5 + rng.randint(0, 3)
            line = make_line(text, block, spec, pen_x=pen_x, ytop=ytop)
            res = decode_line(line, bank, beam=beam, topk=15)
            for k, cell in enumerate(res.cells):
                cand = [c for c, _ in cell.top]
                top1 += int(bool(cand) and cand[0] == text[k])
                top5 += int(text[k] in cand[:5])
                top15 += int(text[k] in cand[:15])
            exact += int(res.text == text)
            if len(examples) < 3:
                examples.append(dict(text=text, pred=res.text, r2=round(res.r2, 5),
                                     blocks=line.region.rows * line.region.cols,
                                     cols=line.region.cols))
        n = trials * nchar
        row = dict(font=Path(font_path).name, size=size, block=block, trials=trials, nchar=nchar,
                   alignment="known", top1=round(top1 / n, 4), top5=round(top5 / n, 4),
                   top15=round(top15 / n, 4), exact=round(exact / trials, 4),
                   cols=examples[0]["cols"], examples=examples)
        rows.append(row)
        print(f"  [known]  B={block:2d}px size={size}  top1={row['top1']:.1%} top5={row['top5']:.1%} "
              f"exact={exact}/{trials}  (e.g. {examples[0]['text']} -> {examples[0]['pred']})", flush=True)
    return rows


def bench_searched_alignment(alphabet, font_path, size, blocks, trials, nchar, seed=0, beam=2):
    """Decoder does not know the pen position: searches a small offset grid."""
    rng = random.Random(seed)
    spec = FontSpec(font_path, 0, size)
    bank = TemplateBank(spec, alphabet)
    rows = []
    for block in blocks:
        top1 = top5 = exact = 0
        examples = []
        for t in range(trials):
            text = "".join(rng.choice(alphabet) for _ in range(nchar))
            pen_x = 6 + rng.randint(0, block - 1)
            ytop = 5 + rng.randint(0, 3)
            line = make_line(text, block, spec, pen_x=pen_x, ytop=ytop)
            best = None
            for ddx in range(-4, 5):
                for ddy in range(-3, 4):
                    res = decode(line.region, bank, len(text),
                                 x_start=line.pen_x - bank.x_off + ddx,
                                 ytop=line.ytop - bank.y_off + ddy,
                                 bg=line.bg, ink_sign=-1, beam=beam, topk_report=15)
                    if best is None or res.r2 > best.r2:
                        best = res
            for k, cell in enumerate(best.cells):
                cand = [c for c, _ in cell.top]
                top1 += int(bool(cand) and cand[0] == text[k])
                top5 += int(text[k] in cand[:5])
            exact += int(best.text == text)
            examples.append(dict(text=text, pred=best.text, r2=round(best.r2, 5)))
        n = trials * nchar
        row = dict(font=Path(font_path).name, size=size, block=block, trials=trials, nchar=nchar,
                   alignment="searched", top1=round(top1 / n, 4), top5=round(top5 / n, 4),
                   exact=round(exact / trials, 4), examples=examples[:3])
        rows.append(row)
        print(f"  [search] B={block:2d}px size={size}  top1={row['top1']:.1%} exact={exact}/{trials}", flush=True)
    return rows


def make_figures(alphabet, font_path, outdir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image, ImageDraw

    # ---- 1) examples: original vs mosaic -----------------------------------
    spec = FontSpec(font_path, 0, DEFAULT_SIZE)
    sample = "本月团队发了奖金"
    blocks = [3, 5, 7, 9, 12]
    fig, axes = plt.subplots(len(blocks) + 1, 1, figsize=(7.6, 0.95 + 0.68 * len(blocks)), dpi=160)
    adv = spec.adv
    W = int(adv * len(sample)) + 40
    H = spec.size + 22
    for i, b in enumerate([None] + blocks):
        ax = axes[i]
        im = Image.new("L", (W, H), 238)
        ImageDraw.Draw(im).text((14, 6), sample, font=spec.load(), fill=25, anchor="la")
        a = np.asarray(im, dtype=np.float32)
        if b is not None:
            rows, cols = H // b, W // b
            m = a[:rows * b, :cols * b].reshape(rows, b, cols, b).mean(axis=(1, 3))
            a = np.kron(m, np.ones((b, b), dtype=np.float32))
        ax.imshow(a, cmap="gray", vmin=0, vmax=255, interpolation="nearest")
        ax.set_axis_off()
        ax.set_title("original" if b is None else f"block size {b}px  (one value per {b * b}px^2)",
                     loc="left", fontsize=9)
    fig.tight_layout(h_pad=0.35)
    fig.savefig(outdir / "examples.png")
    plt.close(fig)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--nchar", type=int, default=NCHAR)
    ap.add_argument("--blocks", default="3,4,5,6,7,9,12,14")
    ap.add_argument("--sizes", default="12,14,16,18")
    ap.add_argument("--search-trials", type=int, default=8)
    ap.add_argument("--search-blocks", default="5,7,9,12")
    ap.add_argument("--fonts-dir", default=None)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--quick", action="store_true", help="tiny run for smoke testing")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    if args.quick:
        args.trials, args.sizes, args.search_trials, args.blocks = 6, "14", 2, "3,5,7,9,12"
    blocks = [int(b) for b in args.blocks.split(",")]
    sizes = [int(s) for s in args.sizes.split(",")]
    font_path = load_font(args.fonts_dir)
    alphabet = gb2312_level1()
    print(f"font: {font_path}; alphabet: {len(alphabet)} hanzi; trials={args.trials}; nchar={args.nchar}")
    t0 = time.time()
    runs = []
    for size in sizes:
        runs += bench_known_alignment(alphabet, font_path, size, blocks, args.trials, args.nchar, seed=args.seed + size)
    for block in [int(b) for b in args.search_blocks.split(",")]:
        runs += bench_searched_alignment(alphabet, font_path, DEFAULT_SIZE, [block], args.search_trials, args.nchar, seed=args.seed + 999)
    summary = dict(font=Path(font_path).name, default_size=DEFAULT_SIZE, nchar=args.nchar,
                   trials_known=args.trials, trials_searched=args.search_trials,
                   alphabet="GB2312 level-1 hanzi (3755)", seed=args.seed,
                   seconds=round(time.time() - t0, 1), runs=runs)
    out = ROOT / "results"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    (out / "benchmark_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "benchmark.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["font", "size", "block", "alignment", "trials", "nchar", "top1", "top5", "top15", "exact"])
        for r in runs:
            w.writerow([r["font"], r["size"], r["block"], r["alignment"], r["trials"], r["nchar"],
                        r["top1"], r["top5"], r.get("top15", ""), r["exact"]])
    print("saved results/benchmark.csv, results/benchmark_summary.json")
    if not args.no_figures:
        try:
            make_figures(alphabet, font_path, out / "figures")
            print("saved figures in results/figures/")
        except Exception as e:  # pragma: no cover
            print("figure generation failed:", type(e).__name__, e)
    print("total", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
