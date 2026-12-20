"""Reproduce the "high R^2 is not recovery" figure (results/figures/r2_trap.png).

A 9px-block mosaic of one 8-character synthetic line is decoded under several
fonts and sizes.  Every configuration reaches R^2 > 0.99, yet the guessed
strings are completely different and none equals the hidden truth.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import (FontSpec, TemplateBank, gb2312_level1, find_font, find_any_cjk_font,
                            make_line, decode_line)

TRUTH = "祝你明天面试顺利"
BLOCK = 9


def main():
    font_path = find_any_cjk_font()
    if not font_path:
        raise SystemExit("no CJK font available")
    alphabet = gb2312_level1()
    spec14 = FontSpec(font_path, 0, 14)
    line = make_line(TRUTH, BLOCK, spec14, pen_x=5, ytop=6)
    fonts = []
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "Deng.ttf", "simsun.ttc"):
        p = find_font(name)
        if p:
            fonts.append((Path(p).name, p))
    rows = []
    for name, p in fonts[:5]:
        for size in (14, 15, 16):
            sp = FontSpec(p, 0, size)
            bk = TemplateBank(sp, alphabet)
            res = decode_line(line, bk, beam=3, topk=5)
            rows.append((f"{name} {size}px", res.text, res.r2, res.k))
    rows.sort(key=lambda r: -r[2])
    shown = rows[:8]
    np.save(ROOT / "results" / "r2_trap_rows.npy", np.array(shown, dtype=object), allow_pickle=True)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    prop = None
    for name in ("Microsoft YaHei", "SimHei", "DengXian", "Noto Sans CJK SC"):
        try:
            prop = font_manager.FontProperties(fname=font_manager.findfont(name, fallback_to_default=False))
            break
        except Exception:
            continue

    fig, ax = plt.subplots(figsize=(9.2, 0.5 * len(shown) + 1.4), dpi=150)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(shown) + 1.2)
    ax.set_axis_off()
    head = (f"Hidden truth (synthetic): {TRUTH}      mosaic: {BLOCK}x{BLOCK}px blocks, "
            f"{line.region.rows * line.region.cols} block means only")
    ax.text(0.05, len(shown) + 0.55, head, fontsize=9.5, fontproperties=prop)
    for i, (label, txt, r2, k) in enumerate(shown):
        y = len(shown) - i - 0.25
        ax.text(0.05, y, label, fontsize=9, va="center")
        ax.text(2.7, y, txt, fontsize=13, va="center", fontproperties=prop)
        ax.text(6.9, y, f"R^2 = {r2:.4f}   K = {k:.0f}", fontsize=9, va="center", color="#b22222")
    ax.set_title("High R^2 is not recovery: every font fits, every 'answer' is different", fontsize=11)
    out = ROOT / "results" / "figures" / "r2_trap.png"
    fig.tight_layout()
    fig.savefig(out)
    print("saved", out)
    print("truth:", TRUTH)
    for r in shown:
        print("  ", r)


if __name__ == "__main__":
    main()
