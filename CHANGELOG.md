# Changelog

All notable changes to MosaicLeak (`mosaic-recover-bench`) are documented here.

## v1.0 — 2026-12-20

### Added

- **Context / word-frequency prior experiment** (`benchmarks/context_prior.py`, `benchmarks/data/common_words_zh.txt`, `results/context_prior.{json,csv}`, `results/figures/context_prior.png`): at 9 px blocks, random hanzi vs common-word lines with the same full 3,755-character alphabet and pixel-only ranking (top-1 5.2% vs 5.8%, 100 lines each, not significant), vs a prior-restricted decoder told the answer is one of the N = 30/100/300/800 most common two-character words (100% word accuracy, 60 trials per N — an optimistic upper bound that measures candidate-set narrowing, not pixel inversion).
- **Other mask types** (`benchmarks/other_masks.py`, `results/other_masks.{json,csv}`, `results/figures/other_masks.png`): Gaussian blur σ = 1.0/2.0/3.0 px (8/8, 8/8, 1/8 characters right), semi-transparent black brush at 90/95/99% opacity after contrast stretch (8/8 each), pixelation 9 px reference (1/8), and 100% solid black / crop (unrecoverable by construction), on one synthetic MS YaHei 14 px line. The figure now shows the actual processed images, not placeholders.
- **Animated demo GIF** (`examples/demo.gif`, `examples/make_demo_gif.py`): 8 frames, 960×548, ~18 s loop, ~194 KB; every prediction, hit count and R² is real decoder output for the synthetic line `这份方案周五提交`.
- **Comparison with public reports** (`docs/public-reports.md`): a sourced table of viral/media claims (新智元/智源, 第一财经/南方+, 阿里云开发者社区, IT之家/泡泡网), how each maps onto our measured boundary, why the cases are not contradictory, how to read the claims, and what is safe. Clearly marked as reported, not reproduced; no real screenshots.
- **README overhaul** (English and Chinese): CI / release / license / Python / stars badges, the animated demo at the top, TL;DR updated with context and other-mask findings, new sections for the context-prior experiment, other mask types, public-report comparison and limitations, and refreshed repository layout.
- **`CHANGELOG.md`** (this file).
- **New helper** `find_any_cjk_font()`; broader `FONT_FALLBACKS` (Noto Sans CJK SC OTF, Source Han Sans SC); `find_font()` now respects `--fonts-dir` strictly and the `MOSAIC_FONTS_DIR` environment variable (restricts the font search to that single directory) — useful for reproducible runs on CI.

### Fixed

- **CI on Linux** (`ubuntu-latest`, Python 3.11, WenQuanYi Zen Hei): `test_region_detection_finds_synthetic_mosaic` compared the detected region with the exact pre-quantisation glyph bounding box, which differs by one faint edge block across FreeType/Pillow builds. The test now compares against the rounded image's own ink bounding box, and a new font-independent `test_region_detection_finds_handcrafted_mosaic` checks exact detection geometry on an image painted block by block.
- **Figure wording**: the 9 px marker in `safety_boundary.png` / `safety_boundary_zh.png` no longer calls 9 px "WeChat-style" / "微信常见"; it now says "9 px blocks (measured in the two screenshots we tested)" / "实测两张截图中的 9px 块".
- **Orphan figure**: removed unreferenced `results/figures/boundary_curve.png` and the duplicate drawing code in `run_benchmark.py` (the headline figure is `safety_boundary*.png` from `make_safety_boundary.py`; the R²-trap figure is `make_r2_trap.py`).

### Changed

- Package version `0.1.0` → `1.0.0`.
- `README` quickstart / `CONTRIBUTING.md` cover the new scripts and the `MOSAIC_FONTS_DIR` override.
- `docs/how-it-works.md` limits section points to the new experiments.

## v0.2 — 2026-12-19

- Chinese README (`README.zh-CN.md`), localized safety-boundary figures (`safety_boundary.png` English, `safety_boundary_zh.png` Chinese), nine-font sweep, defense guide; removed the Chinese blurb from the English README.

## v0.1 — 2026-12-18

- Initial release: pixelation-mosaic leakage benchmark on synthetic MS YaHei 14 px text, template-matching/beam-search toolkit (`mosaic_recover`), unit tests, negative real-screenshot results, R²-trap and examples figures.
