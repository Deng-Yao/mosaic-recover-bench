"""Safety-boundary figure: which block sizes are actually safe?

Reads results/benchmark_summary.json (produced by run_benchmark.py) and draws
a two-panel figure:

  left  : the 14px accuracy curve with three shaded zones
          (red  = mosaic leaks the text, orange = coin flip, green = safe)
  right : a heat map of top-1 character accuracy over font size x block size

Outputs (English is the default; pass --lang zh for the Chinese edition):
  results/figures/safety_boundary.png       English labels (used by README.md)
  results/figures/safety_boundary_zh.png    Chinese labels (used by README.zh-CN.md)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEXTS = {
    "en": dict(
        suptitle="MosaicLeak safety boundary: larger blocks are safer, larger text is riskier (synthetic benchmark, 30 lines/setting)",
        danger="DANGER: nearly full recovery",
        coin="coin flip",
        safe="SAFE: not recoverable",
        nine="9px blocks (measured in the\ntwo screenshots we tested)\nwith 14px text",
        xlabel="mosaic block size B (px)",
        ylabel="top-1 character accuracy (%)",
        title_left="Same font size (MS YaHei 14px): larger blocks are safer",
        xlabel2="mosaic block size B (px)",
        ylabel2="font size (px)",
        title_right="Font size x block size: top-1 accuracy heatmap",
        cbar="top-1 accuracy (%)",
        font="DejaVu Sans",
    ),
    "zh": dict(
        suptitle="MosaicLeak 安全边界：块越大越安全，字越大越危险（合成基准，30 行/档）",
        danger="危险：几乎全还原",
        coin="勉强",
        safe="安全：无法还原",
        nine="实测两张截图中的 9px 块\n(14px 字)",
        xlabel="马赛克块大小 B（px）",
        ylabel="逐字 top-1 准确率（%）",
        title_left="同一字号（微软雅黑 14px）下，马赛克块越大越安全",
        xlabel2="马赛克块大小 B（px）",
        ylabel2="字体大小（px）",
        title_right="字号 × 块大小：逐字准确率热力图",
        cbar="top-1 准确率（%）",
        font="Microsoft YaHei",
    ),
}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=("en", "zh"), default="en")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    T = TEXTS[args.lang]

    summary = json.loads((ROOT / "results" / "benchmark_summary.json").read_text(encoding="utf-8"))
    runs = [r for r in summary["runs"] if r["alignment"] == "known"]
    sizes = sorted(set(r["size"] for r in runs))
    blocks = sorted(set(r["block"] for r in runs))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    prop = None
    if args.lang == "zh":
        from mosaic_recover import find_font, find_any_cjk_font
        cjk_path = find_font("msyh.ttc") or find_any_cjk_font()
        prop = font_manager.FontProperties(fname=cjk_path) if cjk_path else None
    kw_font = {"fontproperties": prop} if prop is not None else {}

    fig = plt.figure(figsize=(12.2, 4.9), dpi=160)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.22)
    ax = fig.add_subplot(gs[0, 0])

    # ---- left: 14px curve with zones --------------------------------------
    s14 = [r for r in runs if r["size"] == 14]
    s14.sort(key=lambda r: r["block"])
    xs = [r["block"] for r in s14]
    ys = [r["top1"] * 100 for r in s14]

    ax.axvspan(0, 5.5, color="#e74c3c", alpha=0.10)
    ax.axvspan(5.5, 7.5, color="#f39c12", alpha=0.12)
    ax.axvspan(7.5, 15, color="#2ecc71", alpha=0.10)
    ax.text(4.2, 14, T["danger"], ha="center", fontsize=9.5 if args.lang == "en" else 10, color="#c0392b", weight="bold", **kw_font)
    ax.text(6.5, 80, T["coin"], ha="center", fontsize=9.5 if args.lang == "en" else 10, color="#b9770e", weight="bold", **kw_font)
    ax.text(11.5, 14, T["safe"], ha="center", fontsize=9.5 if args.lang == "en" else 10, color="#1e8449", weight="bold", **kw_font)
    ax.axvline(9, color="black", ls="--", lw=1.2)
    ax.text(9.2, 52, T["nine"], fontsize=8.5, color="black", **kw_font)

    ax.plot(xs, ys, "o-", color="#c0392b", lw=2.4, ms=6, zorder=5)
    for x, y in zip(xs, ys):
        ax.annotate(f"{y:.0f}%", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=8.5, color="#c0392b", weight="bold")
    ax.set_xlim(2, 15)
    ax.set_ylim(-4, 114)
    ax.set_xticks(range(2, 15, 1))
    ax.set_xlabel(T["xlabel"], **kw_font)
    ax.set_ylabel(T["ylabel"], **kw_font)
    ax.set_title(T["title_left"], fontsize=11.5, **kw_font)
    ax.grid(alpha=0.25)

    # ---- right: heatmap font size x block size ----------------------------
    ax2 = fig.add_subplot(gs[0, 1])
    M = np.full((len(sizes), len(blocks)), np.nan)
    for r in runs:
        if r["block"] in blocks and r["size"] in sizes:
            M[sizes.index(r["size"]), blocks.index(r["block"])] = r["top1"] * 100
    im = ax2.imshow(M, cmap="RdYlGn_r", vmin=0, vmax=100, aspect="auto")
    ax2.set_xticks(range(len(blocks)))
    ax2.set_xticklabels([str(b) for b in blocks])
    ax2.set_yticks(range(len(sizes)))
    ax2.set_yticklabels([str(s) for s in sizes])
    ax2.set_xlabel(T["xlabel2"], **kw_font)
    ax2.set_ylabel(T["ylabel2"], **kw_font)
    ax2.set_title(T["title_right"], fontsize=11.5, **kw_font)
    for i in range(len(sizes)):
        for j in range(len(blocks)):
            v = M[i, j]
            if not np.isnan(v):
                ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.5,
                         color="white" if (v > 65 or v < 8) else "black")
    cbar = fig.colorbar(im, ax=ax2, fraction=0.045, pad=0.02)
    cbar.set_label(T["cbar"], **kw_font)
    fig.suptitle(T["suptitle"], fontsize=12.5, y=0.99, **kw_font)
    suffix = "_zh" if args.lang == "zh" else ""
    out = Path(args.out) if args.out else ROOT / "results" / "figures" / f"safety_boundary{suffix}.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("saved", out)


if __name__ == "__main__":
    main()
