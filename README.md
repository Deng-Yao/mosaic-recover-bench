# MosaicLeak

**English** | [简体中文](README.zh-CN.md)

**How much Chinese text survives a pixelation mosaic?** A reproducible benchmark and toolkit that measures what a mosaic actually hides — and shows why a high fit score is not a recovered message.

<p align="center">
  <img src="results/figures/safety_boundary.png" alt="Mosaic safety boundary: larger blocks are safer, larger text is riskier" width="820">
</p>

> The safety boundary at a glance. Microsoft YaHei 14 px, 6 random GB2312 level-1 hanzi per line, 30 lines per setting, exact B×B block-mean mosaic; the decoder knows the exact pen position (best case). The right panel is the full font-size × block-size grid. Raw numbers: [`results/benchmark.csv`](results/benchmark.csv).

**TL;DR**

- **≤ 5 px blocks:** pixelation leaks almost everything — 100% per-character accuracy at 3 px, 90% at 5 px.
- **7 px blocks:** coin flip — ~52% per-character, only 10/30 lines recovered completely.
- **9 px blocks:** **6% per-character, 0/30 lines exact** — about as good as guessing.
- **≥ 12 px blocks:** nothing survives — *for 12–14 px text*. Larger fonts survive larger blocks (18 px text at 9 px blocks: still 52%).
- And the fit score lies: at 9 px, six different font/size combinations all reach **R² > 0.995** for the same mosaic while producing six different, all-wrong "answers". See [the R² trap](docs/how-it-works.md#the-r2-trap).

---

## Why this exists

After a wave of viral posts claiming multimodal LLMs can "remove WeChat mosaic", we reproduced the underlying technique from scratch and measured its limits. The technique is not magic: a pixelation mosaic replaces each B×B block by its mean, and a fixed-font chat UI turns recovering text into **template matching against a glyph library**, followed by **language priors**. News coverage itself split: a reporter's fully-mosaicked, context-free screenshots were never recovered, while a second screenshot with partial plaintext and context was.

This repository packages that experiment:

| | |
|---|---|
| **Benchmark** | [`benchmarks/run_benchmark.py`](benchmarks/run_benchmark.py) — synthetic text, exact block-mean mosaics, accuracy vs block size / font size / alignment knowledge; plus [`make_safety_boundary.py`](benchmarks/make_safety_boundary.py) for the headline figure. |
| **Font sweep** | [`benchmarks/font_sweep.py`](benchmarks/font_sweep.py) — nine Windows CJK fonts at 14 px (YaHei regular/bold/light, SimHei, DengXian, SimSun, STXihei, Adobe Heiti, Arial Unicode); PingFang SC / Noto Sans CJK / WenQuanYi are listed and measured automatically when installed. |
| **Toolkit** | [`mosaic_recover/`](mosaic_recover/) — detect mosaic rectangles, render glyph templates, beam-search decode with a physical contrast constraint. Only `numpy` + `Pillow`. |
| **Negative results** | [`docs/negative-results.md`](docs/negative-results.md) — two real screenshots (light and dark mode) that were *not* recovered, and why. |
| **Defense** | [`docs/defense.md`](docs/defense.md) — what to do instead of mosaicking. |

## Quickstart

```bash
pip install -e .            # numpy + Pillow only; matplotlib only for figures

# self-contained synthetic demo — no screenshot needed
python -m mosaic_recover demo --block 9 --text "祝你明天面试顺利"
python -m mosaic_recover demo --block 3,5,7,9,12

# reproduce the benchmark + figures (takes ~4 min on a laptop)
python benchmarks/run_benchmark.py --trials 30 --sizes 12,14,16,18 --blocks 3,4,5,6,7,9,12,14
python benchmarks/make_r2_trap.py
python benchmarks/make_safety_boundary.py

# font sweep: 9 fonts x 7 block sizes, 14 px, 20 lines/setting (~2 min)
python benchmarks/font_sweep.py --trials 20 --blocks 3,4,5,6,7,9,12 --size 14

# tests without pytest installed
python tests/run_tests.py
```

Using it on a screenshot of your own (e.g. to check whether your redaction is safe):

```bash
# 1) find mosaic rectangles (light mode defaults; dark mode: --ink-sign 1)
python -m mosaic_recover list my_chat.png --block 9

# 2) try to decode a region — y0 is printed by `list`, count is the guessed character count
python -m mosaic_recover decode my_chat.png --block 9 --counts 284=7,338=8 --out out.json

# dark-mode screenshots: light text on dark bubble, or green bubble (channel 1, bg 210)
python -m mosaic_recover list my_dark_chat.png --block 9 --ink-sign 1
python -m mosaic_recover decode my_dark_chat.png --block 9 --channel 1 --bg 210 --ink-sign 1 --counts 190=2
```

> Fonts come from your own system (`--fonts-dir` to override). The benchmark used **Microsoft YaHei** from Windows; on Linux install a metric-similar CJK font (e.g. Noto Sans CJK) and pass `--fonts-dir`. The **boundary curve depends on font size vs block size**; absolute numbers will shift with a different font, the shape will not.

## How it works

A pixelation mosaic replaces every B×B block with its mean. Chat text is drawn with anti-aliased coverage α ∈ [0,1] on a bubble of background `BG` with ink value `INK`:

```
original pixel = BG + (INK − BG) · α
observed block = mean(original pixels)
contrast  D    = (observed − BG) · sign = |INK − BG| · mean(α over block)
```

So for every candidate character, font, size and pen position we render the glyph, box-filter its coverage onto the block grid, and compare against the observed block values. The decoder maximises the explained variance `R²` after fitting the single scalar contrast `K = |INK − BG|`, and can reject physically impossible fits (`K` outside the plausible range for the bubble's colours).

That's the whole trick. It is a **maximum-likelihood template match with a language prior**, not an inverse transform. Details: [`docs/how-it-works.md`](docs/how-it-works.md).

### The R² trap

<p align="center">
  <img src="results/figures/r2_trap.png" alt="High R2 is not recovery" width="760">
</p>

The hidden line is synthetic (`祝你明天面试顺利`), mosaicked with 9 px blocks. Decoding the same 26 block means with different fonts/sizes gives eight completely different, all-wrong strings — every one with **R² > 0.995**. With ~26 observations and ~3,755 candidates per character, the problem is under-determined; a high score means "fits the pixels", not "is the text". See [`benchmarks/make_r2_trap.py`](benchmarks/make_r2_trap.py).

## Benchmark

Exact block-mean mosaic of random 6-character GB2312 level-1 lines; Microsoft YaHei 14 px; 30 lines per setting; random sub-block pen offsets. `known` = decoder is told the exact pen position (upper bound). `searched` = decoder also searches pen offsets (8 lines).

| Block size | top-1 char | top-5 char | whole line exact | searched top-1 |
|---:|---:|---:|---:|---:|
| 3 px | 100.0% | 100.0% | 30/30 | – |
| 4 px | 96.7% | 97.8% | 27/30 | – |
| 5 px | 90.0% | 93.3% | 23/30 | 85.4% |
| 6 px | 64.4% | 68.9% | 12/30 | – |
| 7 px | 51.7% | 63.3% | 10/30 | 47.9% |
| **9 px** | **6.1%** | **10.6%** | **0/30** | **6.2%** |
| 12 px | 0.6% | 1.7% | 0/30 | 0.0% |
| 14 px | 3.9% | 5.0% | 1/30 | – |

(3, 12, 14 px rows are ±sampling noise at 180 characters per setting. Full grid for font sizes 12/14/16/18 in [`results/benchmark.csv`](results/benchmark.csv) and [`results/benchmark_summary.json`](results/benchmark_summary.json).)

**Rule of thumb:** each full-width character of advance `a` gets about `(a / B)²` block values. A 14 px glyph under 9 px blocks leaves ≈ 2.4 values per character — far below the ~20–30 needed to pin down a hanzi from 3,755 candidates. Larger fonts survive larger blocks: at 18 px, 9 px blocks still give 52% top-1; at 12 px font, 5 px blocks drop to 64%.

<p align="center">
  <img src="results/figures/examples.png" alt="Original vs mosaic at 3/5/7/9/12 px" width="520">
</p>

### Font sweep (14 px, same conditions)

Does the chat font change the boundary? Nine fonts available on Windows were measured with the same protocol (20 lines per setting). Full data: [`results/font_sweep.csv`](results/font_sweep.csv); figure: [`results/figures/font_sweep.png`](results/figures/font_sweep.png).

| Font | Platform hint | 3 px | 5 px | 7 px | 9 px | 12 px |
|---|---|---:|---:|---:|---:|---:|
| Microsoft YaHei | Windows WeChat | 100% | 90.8% | 57.5% | 2.5% | 0% |
| Microsoft YaHei Bold | Windows | 100% | 96.7% | 62.5% | 8.3% | 0% |
| Microsoft YaHei Light | Windows | 100% | 83.3% | 52.5% | 2.5% | 0% |
| SimHei | Windows | 100% | 85.8% | 35.0% | 6.7% | 3.3% |
| DengXian | Windows Office | 100% | 83.3% | 60.8% | 16.7% | 0.8% |
| SimSun (serif) | Windows | 100% | 81.7% | 43.3% | 18.3% | 2.5% |
| STXihei | macOS-style heiti stand-in | 100% | 87.5% | 70.0% | 8.3% | 0% |
| Adobe Heiti Std | Adobe | 100% | 92.5% | 48.3% | 19.2% | 1.7% |
| Arial Unicode MS | cross-platform | 100% | 82.5% | 63.3% | 8.3% | 0% |

**Takeaway:** heavier or wider strokes help a little (9 px: 2.5% → up to 19.2%), but **no font turns 9 px blocks + 14 px text from "unusable" into "recovered"** — the best is still under 20% per character and 0/20 lines exact. The decisive factor is the block-size-to-font-size ratio, not the typeface. PingFang SC, Noto Sans CJK and WenQuanYi are already in the candidate list; install them on your machine and `font_sweep.py` will include them automatically (see [`CONTRIBUTING.md`](CONTRIBUTING.md)).

## What we tested on real screenshots (and did not recover)

Two real WeChat screenshots were tested and **neither could be reliably recovered**; see [`docs/negative-results.md`](docs/negative-results.md). They are not included in this repository (privacy).

- **Light-mode screenshot**, 568×713, five mosaic bubbles, 9×9 px blocks, ~14 px text. Geometry (block size, rectangle bounds, columns) is exact; the guessed character counts are ~1 / 2 / 7 / 8 / 6. Decoding across 5 fonts × 4 sizes gave R² ≈ 0.99 but mutually contradictory strings; **no reliable text**.
- **Dark-mode screenshot**, 349×245, three bubbles, 9×9 px blocks — light text on dark bubbles and dark text on a green bubble, with rounded-corner clipping contaminating edge blocks. Exhaustive pair search over all 3867² character pairs gave plausible-K, R² ≈ 0.9999 "answers" that were all nonsense (e.g. 静史 / 屡茧 / 罩帘); the two short bubbles have only 8 block means for 2 characters.

This matches the published field reports: fully-masked, context-free screenshots failed; screenshots with *partial* plaintext / context succeeded. Context and partial text provide far more information than the mosaic itself.

## When can a mosaic be broken at all?

| Condition | Effect |
|---|---|
| Block size B ≤ 5–7 px with normal chat fonts | Realistic attack surface |
| Each character still covered by ≳ 5×5–7×7 blocks | Needed for reliable per-character matching |
| Unknown font/size/position | Large penalty; usually fatal without reference text |
| Partial plaintext or a same-font reference screenshot | Huge help — gives font, size, spacing, context |
| Common phrases / chat context | Narrows candidates; turns "top-50" into plausible text |
| Dark mode, green bubbles, rounded clipping, multi-line | More unknowns; edge blocks must be excluded |
| 9 px blocks + 14 px Chinese text | Percentage-level per-character accuracy; not usable without extra priors |

## Defense

If you want to hide text in a screenshot, **a pixelation mosaic is a lossy average, not redaction**. Use one of:

1. **Opaque solid fill** (e.g. 100% black/white rectangle drawn over the region), or
2. **Crop** the sensitive region out entirely, or
3. Re-render from scratch — never ship the original pixels under a translucent brush or blur.

Gaussian blur and semi-transparent strokes are also recoverable (deconvolution / contrast stretching), and are out of scope here. More: [`docs/defense.md`](docs/defense.md).

## Repository layout

```
mosaic_recover/      toolkit: regions.py, engine.py, synthetic.py, cli.py
benchmarks/          run_benchmark.py (full grid + figures), font_sweep.py (9 fonts),
                     make_r2_trap.py, make_safety_boundary.py
results/             benchmark.csv / _summary.json / font_sweep.csv / figures/*.png
tests/               test_engine.py + run_tests.py (no pytest needed)
docs/                how-it-works.md, negative-results.md, defense.md
examples/            demo images generated purely from synthetic text
```

## Scope & ethics

This is a **measurement and education** project: to quantify how much information pixelation leaves, to show why "R² = 0.999" is not a recovered message, and to help people pick safe redaction. Use it only on images you own or have explicit permission to test. Do not use it to read other people's private messages. Contributions of new fonts, sizes and platforms are welcome — synthetic data only, please (see [`CONTRIBUTING.md`](CONTRIBUTING.md)).

## 中文简介

**MosaicLeak** 量化“像素化马赛克到底还剩下多少信息”。对合成中文文本做精确 B×B 块平均马赛克后，用字形模板匹配 + 束搜索还原：块 ≤5 px 几乎可逐字还原，7 px 约一半，**9 px 时逐字仅 6%、整句 0/30**，≥12 px 归零。并给出“R² 陷阱”演示：同一张 9 px 马赛克在多种字体下都能拟合到 R²>0.995，却给出八个互不相同、全部错误的“答案”。仓库还记录了两张真实微信截图（浅色 / 深色）**未能还原**的负结果。防护请用不透明纯色块或直接裁剪，不要再用马赛克。

完整中文版：[**README.zh-CN.md**](README.zh-CN.md) · 安全边界图：[safety_boundary.png](results/figures/safety_boundary.png) · 字体扫描：[font_sweep.csv](results/font_sweep.csv)

## License

MIT — see [`LICENSE`](LICENSE). If you use this work, a link back is appreciated.
