"""Safety-boundary figure: which block sizes are actually safe?

Reads results/benchmark_summary.json (produced by run_benchmark.py) and draws
a two-panel figure:

  left  : the 14px accuracy curve with three shaded zones
          (red  = mosaic leaks the text, orange = coin flip, green = safe)
  right : a heat map of top-1 character accuracy over font size x block size

Writes results/figures/safety_boundary.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    summary = json.loads((ROOT / "results" / "benchmark_summary.json").read_text(encoding="utf-8"))
    runs = [r for r in summary["runs"] if r["alignment"] == "known"]
    sizes = sorted(set(r["size"] for r in runs))
    blocks = sorted(set(r["block"] for r in runs))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from mosaic_recover import find_font, find_any_cjk_font

    cjk_path = find_font("msyh.ttc") or find_any_cjk_font()
    cjk = font_manager.FontProperties(fname=cjk_path) if cjk_path else None

    def zh(ax, x, y, s, **kw):
        kw.setdefault("fontproperties", cjk)
        return ax.text(x, y, s, **kw)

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
    zh(ax, 4.2, 14, "危险：几乎全还原", ha="center", fontsize=10, color="#c0392b", weight="bold")
    zh(ax, 6.5, 80, "勉强", ha="center", fontsize=10, color="#b9770e", weight="bold")
    zh(ax, 11.5, 14, "安全：无法还原", ha="center", fontsize=10, color="#1e8449", weight="bold")
    ax.axvline(9, color="black", ls="--", lw=1.2)
    zh(ax, 9.2, 52, "微信常见 9px 块\n(14px 字)", fontsize=8.5, color="black")

    ax.plot(xs, ys, "o-", color="#c0392b", lw=2.4, ms=6, zorder=5)
    for x, y in zip(xs, ys):
        ax.annotate(f"{y:.0f}%", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=8.5, color="#c0392b", weight="bold")
    ax.set_xlim(2, 15)
    ax.set_ylim(-4, 114)
    ax.set_xticks(range(2, 15, 1))
    ax.set_xlabel("马赛克块大小 B（px）", fontproperties=cjk)
    ax.set_ylabel("逐字 top-1 准确率（%）", fontproperties=cjk)
    ax.set_title("同一字号（微软雅黑 14px）下，马赛克块越大越安全", fontproperties=cjk, fontsize=11.5)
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
    ax2.set_xlabel("马赛克块大小 B（px）", fontproperties=cjk)
    ax2.set_ylabel("字体大小（px）", fontproperties=cjk)
    ax2.set_title("字号 × 块大小：逐字准确率热力图", fontproperties=cjk, fontsize=11.5)
    for i in range(len(sizes)):
        for j in range(len(blocks)):
            v = M[i, j]
            if not np.isnan(v):
                ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.5,
                         color="white" if (v > 65 or v < 8) else "black")
    cbar = fig.colorbar(im, ax=ax2, fraction=0.045, pad=0.02)
    cbar.set_label("top-1 准确率（%）", fontproperties=cjk)
    fig.suptitle("MosaicLeak 安全边界：块越大越安全，字越大越危险（合成基准，30 行/档）",
                 fontproperties=cjk, fontsize=12.5, y=0.99)
    out = ROOT / "results" / "figures" / "safety_boundary.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("saved", out)


if __name__ == "__main__":
    main()
