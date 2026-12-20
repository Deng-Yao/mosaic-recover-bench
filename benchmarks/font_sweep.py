"""Font sweep: does the choice of chat font change how much a mosaic leaks?

The main benchmark uses Microsoft YaHei 14px.  Real chats use different fonts
on different platforms (Windows: YaHei; iOS/macOS: PingFang SC; Android: Noto
Sans CJK / Roboto; some apps: SimHei or a serif).  This script repeats the
known-alignment benchmark at a fixed font size (14px) for every usable CJK
font it can find, so the reader can see how much the *font* matters relative
to the block size.

Outputs
-------
results/font_sweep.csv
results/font_sweep.json
results/figures/font_sweep.png
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import FontSpec, TemplateBank, find_font, find_any_cjk_font, make_line, decode_line, gb2312_level1

# (file name, ttc index, display label, platform hint)
FONT_LIST = [
    ("msyh.ttc", 0, "Microsoft YaHei", "Windows WeChat"),
    ("msyhbd.ttc", 0, "Microsoft YaHei Bold", "Windows"),
    ("msyhl.ttc", 0, "Microsoft YaHei Light", "Windows"),
    ("simhei.ttf", 0, "SimHei", "Windows"),
    ("Deng.ttf", 0, "DengXian", "Windows Office"),
    ("simsun.ttc", 0, "SimSun (serif)", "Windows"),
    ("STXIHEI.TTF", 0, "STXihei", "macOS-style heiti (stand-in)"),
    ("AdobeHeitiStd-Regular.otf", 0, "Adobe Heiti Std", "Adobe"),
    ("ARIALUNI.TTF", 0, "Arial Unicode MS", "cross-platform"),
    ("NotoSansCJK-Regular.ttc", 0, "Noto Sans CJK", "Android / Linux"),
    ("NotoSansSC-Regular.otf", 0, "Noto Sans SC", "Android / Linux"),
    ("PingFang.ttc", 0, "PingFang SC", "iOS / macOS"),
    ("wqy-zenhei.ttc", 0, "WenQuanYi Zen Hei", "Linux"),
    ("wqy-microhei.ttc", 0, "WenQuanYi Micro Hei", "Linux"),
]


def run_font(font_path, spec_label, size, blocks, trials, nchar, seed, beam=5):
    rng = random.Random(seed)
    alphabet = gb2312_level1()
    spec = FontSpec(font_path, 0, size)
    bank = TemplateBank(spec, alphabet)
    rows = []
    for block in blocks:
        top1 = top5 = exact = 0
        for t in range(trials):
            text = "".join(rng.choice(alphabet) for _ in range(nchar))
            pen_x = 6 + rng.randint(0, block - 1)
            ytop = 5 + rng.randint(0, 3)
            line = make_line(text, block, spec, pen_x=pen_x, ytop=ytop)
            res = decode_line(line, bank, beam=beam, topk=5)
            for k, cell in enumerate(res.cells):
                cand = [c for c, _ in cell.top]
                top1 += int(bool(cand) and cand[0] == text[k])
                top5 += int(text[k] in cand[:5])
            exact += int(res.text == text)
        n = trials * nchar
        rows.append(dict(font=spec_label, size=size, block=block, trials=trials, nchar=nchar,
                         top1=round(top1 / n, 4), top5=round(top5 / n, 4), exact=round(exact / trials, 4)))
        print(f"  {spec_label:24s} B={block:2d}px  top1={rows[-1]['top1']:.1%} exact={exact}/{trials}", flush=True)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", default="3,4,5,6,7,9,12")
    ap.add_argument("--size", type=int, default=14)
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--nchar", type=int, default=6)
    ap.add_argument("--seed", type=int, default=314)
    ap.add_argument("--fonts-dir", default=None)
    ap.add_argument("--only", default="", help="comma list of font file names to restrict")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    blocks = [int(b) for b in args.blocks.split(",")]
    only = set(args.only.split(",")) if args.only else None
    found = []
    for fname, idx, label, hint in FONT_LIST:
        if only and fname not in only:
            continue
        p = find_font(fname, args.fonts_dir)
        if p:
            found.append((p, label, hint))
    if not found:
        raise SystemExit("no fonts found")
    print("fonts:", [f[1] for f in found])
    all_rows = []
    t0 = time.time()
    for p, label, hint in found:
        rows = run_font(p, label, args.size, blocks, args.trials, args.nchar, args.seed)
        for r in rows:
            r["file"] = Path(p).name
            r["platform_hint"] = hint
        all_rows.extend(rows)
    out = ROOT / "results"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    with open(out / "font_sweep.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["font", "file", "platform_hint", "size", "block", "trials", "nchar", "top1", "top5", "exact"])
        for r in all_rows:
            w.writerow([r["font"], r["file"], r["platform_hint"], r["size"], r["block"], r["trials"], r["nchar"],
                        r["top1"], r["top5"], r["exact"]])
    summary = dict(size=args.size, trials=args.trials, nchar=args.nchar, blocks=blocks, seed=args.seed,
                   seconds=round(time.time() - t0, 1), rows=all_rows)
    (out / "font_sweep.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved results/font_sweep.csv, results/font_sweep.json;", round(time.time() - t0, 1), "s")
    if not args.no_figures:
        try:
            make_figure(summary, out / "figures" / "font_sweep.png")
            print("saved results/figures/font_sweep.png")
        except Exception as e:  # pragma: no cover
            print("figure failed:", type(e).__name__, e)


def make_figure(summary, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = summary["rows"]
    fonts = list(dict.fromkeys(r["font"] for r in rows))
    blocks = sorted(set(r["block"] for r in rows))
    fig, ax = plt.subplots(figsize=(7.6, 4.6), dpi=150)
    cmap = plt.get_cmap("tab10")
    for i, font in enumerate(fonts):
        ys = [next((r["top1"] for r in rows if r["font"] == font and r["block"] == b), None) for b in blocks]
        ax.plot(blocks, [None if y is None else y * 100 for y in ys], "o-", lw=1.6, ms=4,
                color=cmap(i % 10), label=font)
    ax.set_xlabel("mosaic block size B (px)")
    ax.set_ylabel("top-1 character accuracy (%)")
    ax.set_title(f"Same block size, different fonts — font size {summary['size']}px, {summary['nchar']} random GB2312 hanzi/line")
    ax.set_ylim(-3, 108)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right", framealpha=0.9)
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


if __name__ == "__main__":
    main()
