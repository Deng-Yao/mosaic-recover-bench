# Contributing

Thanks for helping! This project measures how much information pixelation mosaics leak, and documents honest limits.

## Good contributions (all welcome)

- **Font sweep coverage**: run `python benchmarks/font_sweep.py` on your platform (macOS/iOS → PingFang SC; Android/Linux → Noto Sans CJK / WenQuanYi; Windows → already covered) and attach the CSV/JSON; the candidate list lives at the top of `benchmarks/font_sweep.py`.
- **New fonts and sizes** in the main benchmark: `benchmarks/run_benchmark.py` uses one font (`--fonts-dir`); add sweeps via `font_sweep.py`.
- **Other platforms**: QQ, Telegram, DingTalk, Feishu, Slack, Discord chat bubbles (block size, background colour, font, bubble padding).
- **Half-width / mixed text**: digits, punctuation, English words (the current benchmark uses full-width hanzi only).
- **More synthetic benchmark tools**: multi-line messages, emoji, centered bubbles, rounded-corner clipping.
- **Other masks**: blur radii, translucent brush colours/opacities, resampling/JPEG after redaction (extend `benchmarks/other_masks.py`).
- **Language priors**: larger/other word-frequency lists, real n-gram models or a context-conditioned prior (extend `benchmarks/context_prior.py`, but report the assumptions — a closed candidate list with known alignment is an upper bound).
- **Docs and visualisations**: README explanations, translations (中文 / 日本語 / 한국어), better plots.

## Hard rules

1. **Synthetic data only in the repo.** Do not attach real chat screenshots, private messages, or anything you do not own. If you report a real-screenshot experiment, describe it (dimensions, block size, what was tried, why it failed) without the image.
2. **No "how to spy on someone" framing.** The goal is measuring leakage and improving redaction.
3. Or you can open an issue with a proposed experiment first — we're happy to point to the right place in the code.

## How to run the checks before a PR

```bash
python tests/run_tests.py                                   # no pytest required
python -m mosaic_recover demo --block 3,5,7,9,12             # smoke demo
python -m mosaic_recover list my_own_screenshot.png --block 9   # only if you own it

# regenerate the published benchmark (~4 min on a laptop; needs matplotlib)
python benchmarks/run_benchmark.py --trials 30 --sizes 12,14,16,18 --blocks 3,4,5,6,7,9,12,14
python benchmarks/make_r2_trap.py
python benchmarks/make_safety_boundary.py
python benchmarks/make_safety_boundary.py --lang zh
python benchmarks/font_sweep.py --trials 20 --blocks 3,4,5,6,7,9,12 --size 14
python benchmarks/context_prior.py --trials 100 --prior-trials 60   # ~2 min
python benchmarks/other_masks.py                                    # ~15 s
python examples/make_demo_gif.py                                    # examples/demo.gif
```

## Code pointers

- `mosaic_recover/engine.py` — forward model (`TemplateBank.block_weights`), scoring (`_r2`), search (`decode`).
- `mosaic_recover/regions.py` — mosaic rectangle detection; channel / `ink_sign` for dark mode and green bubbles.
- `mosaic_recover/synthetic.py` — synthetic line generator used by benchmark & tests.
- `benchmarks/run_benchmark.py` — grid and figures.
- `benchmarks/make_r2_trap.py` — the high-R²-but-wrong figure.
- `benchmarks/make_safety_boundary.py` — the safety-boundary figure (zones + font-size × block-size heatmap).
- `benchmarks/font_sweep.py` — font sweep across all CJK fonts available locally.
- `benchmarks/context_prior.py` — random hanzi vs common-word lines vs a closed common-word candidate set at 9 px; word list in `benchmarks/data/common_words_zh.txt`.
- `benchmarks/other_masks.py` — Gaussian blur, translucent black brush after contrast stretch, 9 px pixelation reference, solid black/crop on the same synthetic line.
- `examples/make_demo_gif.py` — builds `examples/demo.gif` from real decoder output (Pillow only).

## Environment notes

- Fonts are searched in the usual system font directories. `--fonts-dir DIR` (or the `MOSAIC_FONTS_DIR` environment variable) restricts the search to one directory, which makes tests and benchmarks reproducible with a specific font file (e.g. a downloaded WenQuanYi Zen Hei on CI). Font files themselves are not committed.
- `python tests/run_tests.py` passes with Microsoft YaHei, Noto Sans CJK SC, or WenQuanYi Zen Hei; the region-detection tests do not depend on a particular font rasterisation.

## Style

- Keep it dependency-light: `numpy` + `Pillow` (+ `matplotlib` only for figures).
- Prefer small, documented functions; Chinese comments are fine in docs, English in code.
- If you add a result figure, also commit the script that produced it and the raw data (CSV/JSON).
