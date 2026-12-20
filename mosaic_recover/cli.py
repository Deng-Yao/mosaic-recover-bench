"""Command-line interface for mosaic_recover.

Examples
--------
# 1) detect pixelated regions in a screenshot
python -m mosaic_recover list input/wechat_mosaic.png --block 9

# 2) decode detected regions (text regions: pass y0=char_count for each)
python -m mosaic_recover decode input/wechat_mosaic.png --block 9 \
       --counts 176=1,230=2,284=7,338=8,392=6 --out output/decoding_attempt.json

# 3) self-contained synthetic demo (no real screenshot needed)
python -m mosaic_recover demo --block 9 --text "祝你明天面试顺利"

# 4) synthetic accuracy demo across several block sizes
python -m mosaic_recover demo --block 3,5,7,9,12
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from .engine import (FontSpec, TemplateBank, common_charset, decode, gb2312_level1,
                     DEFAULT_FONTS, find_font, find_any_cjk_font)
from .regions import detect_mosaic_regions


def _load(image_path: str):
    return np.asarray(Image.open(image_path).convert("RGB"))


def _default_font_paths(fonts_dir: str):
    out = []
    for name, idx, label, _ in DEFAULT_FONTS:
        p = Path(fonts_dir) / name
        if p.exists():
            out.append((name, idx, p))
    return out


def cmd_list(args) -> int:
    rgb = _load(args.image)
    regions, info = detect_mosaic_regions(rgb, block=args.block, channel=args.channel,
                                          bg_value=args.bg, ink_sign=args.ink_sign)
    print(f"grid: ox={info['ox']} oy={info['oy']} ink_cells={info['ink_cells']}")
    for i, r in enumerate(regions):
        print(f"[{i}] x0={r.x0} y0={r.y0} blocks={r.rows}x{r.cols} "
              f"px={r.width}x{r.height} mean={r.values.mean():.1f} min={r.values.min():.1f}")
    return 0


def cmd_decode(args) -> int:
    rgb = _load(args.image)
    regions, info = detect_mosaic_regions(rgb, block=args.block, channel=args.channel,
                                          bg_value=args.bg, ink_sign=args.ink_sign)
    counts = {}
    if args.counts:
        for part in args.counts.split(","):
            k, v = part.split("=")
            counts[int(k)] = int(v)
    chars = common_charset()
    fonts_dir = Path(args.fonts_dir)
    fonts = _default_font_paths(str(fonts_dir))
    if args.fonts:
        fonts = []
        for f in args.fonts.split(","):
            name, _, size = f.partition(":")
            idx = 0
            if "#" in name:
                name, idx = name.split("#")
            fonts.append((name, int(idx), fonts_dir / name))
    sizes = [int(s) for s in args.sizes.split(",")]

    report = {}
    for r in regions:
        nc = counts.get(r.y0) or counts.get(r.y0 + 1)
        if nc is None:
            continue
        if args.min_mean and r.values.min() < args.min_mean and r.cols > 30:
            continue
        results = []
        for name, idx, path in fonts:
            for size in sizes:
                spec = FontSpec(str(path), idx, size)
                adv = int(round(spec.adv))
                bank = TemplateBank(spec, chars, w=adv + 10, h=size + 18, x_off=2, y_off=0)
                for dy in range(0, 12):
                    for xs in (r.x0 - 3, r.x0 - 2, r.x0 - 1, r.x0, r.x0 + 1, r.x0 + 2):
                        res = decode(r, bank, nc, x_start=xs, ytop=r.y0 + dy, bg=args.bg,
                                     ink_sign=args.ink_sign, beam=args.beam, passes=3, topk_report=8)
                        score = res.r2 - 0.0015 * abs(res.k - args.contrast)
                        results.append((score, res))
        if not results:
            continue
        results.sort(key=lambda t: -t[0])
        print(f"\n=== mosaic at y0={r.y0} ({r.rows}x{r.cols} blocks) cells={nc}")
        for score, res in results[:args.top]:
            print(f"  score={score:.4f} R2={res.r2:.4f} K={res.k:6.1f} "
                  f"{res.font.name} x={res.x_start} y={res.ytop}  {res.text}")
        best = results[0][1]
        report[str(r.y0)] = dict(
            rows=r.rows, cols=r.cols, n_cells=nc,
            candidates=[dict(score=round(s, 4), r2=round(x.r2, 4), K=round(x.k, 1),
                             font=x.font.name, x=x.x_start, ytop=x.ytop, text=x.text)
                        for s, x in results[:args.top]],
            per_position=[[[c, round(s, 4)] for c, s in cell.top] for cell in best.cells],
        )
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\nsaved", args.out)
    if not report:
        print("no region matched --counts. Run `list` first to see detected regions and y0 values.")
    return 0


def cmd_demo(args) -> int:
    from .synthetic import make_line, decode_line

    font_path = find_any_cjk_font(args.fonts_dir)
    if not font_path:
        print("No CJK font found; pass --fonts-dir.")
        return 2
    size = args.size
    spec = FontSpec(font_path, 0, size)
    alphabet = gb2312_level1()
    bank = TemplateBank(spec, alphabet)
    blocks = [int(b) for b in args.block.split(",")]
    rng = np.random.default_rng(args.seed)
    for block in blocks:
        text = args.text or "".join(alphabet[i] for i in rng.choice(len(alphabet), 6, replace=False))
        line = make_line(text, block, spec, pen_x=5 + block % 3, ytop=5)
        res = decode_line(line, bank, beam=5, topk=10)
        print(f"block={block:2d}px  truth={text}  pred={res.text}  "
              f"R2={res.r2:.4f} K={res.k:.0f}  blocks={line.region.rows}x{line.region.cols}")
        print("   top-5 per position:")
        for k, cell in enumerate(res.cells):
            mark = "OK " if cell.chosen == text[k] else "   "
            print(f"     {mark}{k}: {cell.top_str(5)}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mosaic_recover",
                                description="MosaicLeak: pixelation-mosaic information-leakage research toolkit")
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list", help="detect mosaic regions in an image")
    pl.add_argument("image")
    pl.add_argument("--block", type=int, default=9)
    pl.add_argument("--channel", type=int, default=0)
    pl.add_argument("--bg", type=float, default=238.0)
    pl.add_argument("--ink-sign", type=int, default=-1, help="-1 dark text, +1 light text (dark mode)")
    pl.set_defaults(func=cmd_list)

    pd = sub.add_parser("decode", help="try to decode mosaic regions")
    pd.add_argument("image")
    pd.add_argument("--block", type=int, default=9)
    pd.add_argument("--channel", type=int, default=0)
    pd.add_argument("--counts", default="", help="comma list y0=number_of_cells")
    pd.add_argument("--fonts", default="", help="comma list of file[#index][:size]")
    pd.add_argument("--sizes", default="13,14,15,16")
    pd.add_argument("--fonts-dir", default=r"C:\Windows\Fonts")
    pd.add_argument("--bg", type=float, default=238.0)
    pd.add_argument("--contrast", type=float, default=213.0, help="expected |ink - bg| for the plausibility penalty")
    pd.add_argument("--ink-sign", type=int, default=-1)
    pd.add_argument("--min-mean", type=float, default=150.0)
    pd.add_argument("--beam", type=int, default=3)
    pd.add_argument("--top", type=int, default=5)
    pd.add_argument("--out", default="")
    pd.set_defaults(func=cmd_decode)

    pdem = sub.add_parser("demo", help="synthetic demo: mosaic a random line and try to recover it")
    pdem.add_argument("--block", default="3,5,7,9,12")
    pdem.add_argument("--text", default="")
    pdem.add_argument("--size", type=int, default=14)
    pdem.add_argument("--seed", type=int, default=0)
    pdem.add_argument("--fonts-dir", default=None)
    pdem.set_defaults(func=cmd_demo)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
