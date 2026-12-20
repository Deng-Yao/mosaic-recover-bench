"""Generate the example images in examples/ from purely synthetic text."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mosaic_recover import FontSpec, find_any_cjk_font
from mosaic_recover.synthetic import render_pair_image


def main():
    font = find_any_cjk_font()
    if not font:
        raise SystemExit("no CJK font available")
    out = Path(__file__).resolve().parent
    spec = FontSpec(font, 0, 14)
    for block in (5, 7, 9):
        p = out / f"demo_pair_{block}px.png"
        render_pair_image("本月团队发了奖金", block, spec, str(p))
        print("wrote", p)


if __name__ == "__main__":
    main()
