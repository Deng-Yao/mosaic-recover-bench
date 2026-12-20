# MosaicLeak

**English** | [简体中文](README.zh-CN.md)

[![CI](https://github.com/Deng-Yao/mosaic-recover-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/Deng-Yao/mosaic-recover-bench/actions/workflows/ci.yml)
[![Release v1.0](https://img.shields.io/badge/release-v1.0-blue.svg)](https://github.com/Deng-Yao/mosaic-recover-bench/releases/tag/v1.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![GitHub stars](https://img.shields.io/github/stars/Deng-Yao/mosaic-recover-bench?style=social)](https://github.com/Deng-Yao/mosaic-recover-bench/stargazers)

**How much Chinese text survives a pixelation mosaic?** A reproducible benchmark and toolkit that measures what a mosaic actually hides — and shows why a high fit score is not a recovered message.

<p align="center">
  <img src="examples/demo.gif" alt="Animated synthetic demo: the same line is recovered exactly at 3, 5 and 7 px blocks, but at 9 and 12 px the decoder returns wrong text while R² stays above 0.99" width="820">
</p>

> **Animated demo** ([`examples/demo.gif`](examples/demo.gif), 8 frames, 18 s loop, 194 KB): one synthetic line (`这份方案周五提交`, "submit this plan on Friday"), Microsoft YaHei 14 px, 3,755-hanzi alphabet, exact pen position known to the decoder. Every prediction, hit count and R² is real decoder output from [`examples/make_demo_gif.py`](examples/make_demo_gif.py) — nothing is mocked up. 3 / 5 / 7 px blocks: exact recovery. 9 px: `氛轮频庞蘸耻疆司` (0/8 characters right, R² = 0.9988). 12 px: `傅浴予蛾服温躇学` (0/8, R² = 0.9998). No real screenshot is involved.

<p align="center">
  <img src="results/figures/safety_boundary.png" alt="Mosaic safety boundary: larger blocks are safer, larger text is riskier" width="820">
</p>

> The safety boundary at a glance. Microsoft YaHei 14 px, 6 random GB2312 level-1 hanzi per line, 30 lines per setting, exact B×B block-mean mosaic; the decoder knows the exact pen position (best case). The right panel is the full font-size × block-size grid. Raw numbers: [`results/benchmark.csv`](results/benchmark.csv).

**TL;DR**

- **≤ 5 px blocks:** pixelation leaks almost everything — 100% per-character accuracy at 3 px, 90% at 5 px.
- **7 px blocks:** coin flip — ~52% per-character, only 10/30 lines recovered completely.
- **9 px blocks:** **6% per-character, 0/30 lines exact** — about as good as guessing.
- **≥ 12 px blocks:** nothing survives — *for 12–14 px text*. Larger fonts survive larger blocks (18 px text at 9 px blocks: still 52%).
- **Context is the real lever, not better pixel inversion.** At 9 px, building lines from very common words barely changes pixel-only accuracy when the decoder still chooses among all 3,755 hanzi (5.8% vs 5.2% top-1; not significant). But if the decoder is *told* the answer is one of the N = 30–800 most common two-character words, it names the right word 100% of the time (60 trials per N; best-case upper bound, exact alignment given). See [context & word-frequency prior](#does-context-or-a-word-frequency-prior-change-the-boundary).
- **Blur and translucent brushes are not safe either.** On the same synthetic line, Gaussian blur σ = 1–2 px and a 90–99% opaque black brush were recovered 8/8 by the appropriate decoder; only 100% opaque fill or cropping left nothing. See [other mask types](#other-mask-types-blur-translucent-brush-and-opaque-fill).
- **The fit score lies:** at 9 px, six different font/size combinations all reach **R² > 0.995** for the same mosaic while producing six different, all-wrong "answers". See [the R² trap](docs/how-it-works.md#the-r2-trap).
- **Public "AI breaks mosaics" stories fit this picture.** Reported successes used far more blocks per character, tiny candidate sets (a Latin word, digits), a guessed exact font, multiple screenshots or partial plaintext; a reporter's fully-masked, context-free screenshots failed. We did not reproduce those cases — read [our comparison and caveats](docs/public-reports.md).

---

## Why this exists

After a wave of viral posts claiming multimodal LLMs can "remove WeChat mosaic", we reproduced the underlying technique from scratch and measured its limits. The technique is not magic: a pixelation mosaic replaces each B×B block by its mean, and a fixed-font chat UI turns recovering text into **template matching against a glyph library**, followed by **language priors**. News coverage itself split: a reporter's fully-mosaicked, context-free screenshots were never recovered, while a second screenshot with partial plaintext and context was.

This repository packages that experiment:

| | |
|---|---|
| **Benchmark** | [`benchmarks/run_benchmark.py`](benchmarks/run_benchmark.py) — synthetic text, exact block-mean mosaics, accuracy vs block size / font size / alignment knowledge; plus [`make_safety_boundary.py`](benchmarks/make_safety_boundary.py) for the headline figure. |
| **Font sweep** | [`benchmarks/font_sweep.py`](benchmarks/font_sweep.py) — nine Windows CJK fonts at 14 px (YaHei regular/bold/light, SimHei, DengXian, SimSun, STXihei, Adobe Heiti, Arial Unicode); PingFang SC / Noto Sans CJK / WenQuanYi are listed and measured automatically when installed. |
| **Context / prior** | [`benchmarks/context_prior.py`](benchmarks/context_prior.py) — random hanzi vs common-word lines vs a closed common-word candidate set at 9 px. |
| **Other masks** | [`benchmarks/other_masks.py`](benchmarks/other_masks.py) — Gaussian blur, semi-transparent black brush, 100% solid black and crop, on the same synthetic line. |
| **Toolkit** | [`mosaic_recover/`](mosaic_recover/) — detect mosaic rectangles, render glyph templates, beam-search decode with a physical contrast constraint. Only `numpy` + `Pillow`. |
| **Negative results** | [`docs/negative-results.md`](docs/negative-results.md) — two real screenshots (light and dark mode) that were *not* recovered, and why. |
| **Public reports** | [`docs/public-reports.md`](docs/public-reports.md) — what viral/media reports claim, how that maps onto our numbers, and how to read the claims. |
| **Defense** | [`docs/defense.md`](docs/defense.md) — what to do instead of mosaicking. |

## Quickstart

```bash
pip install -e .            # numpy + Pillow only; matplotlib only for figures

# self-contained synthetic demo — no screenshot needed
python -m mosaic_recover demo --block 9 --text "祝你明天面试顺利"
python -m mosaic_recover demo --block 3,5,7,9,12

# regenerate the animated demo GIF (examples/demo.gif; ~5 s, Pillow only)
python examples/make_demo_gif.py

# reproduce the benchmark + figures (takes ~4 min on a laptop)
python benchmarks/run_benchmark.py --trials 30 --sizes 12,14,16,18 --blocks 3,4,5,6,7,9,12,14
python benchmarks/make_r2_trap.py
python benchmarks/make_safety_boundary.py            # English figure; add --lang zh for safety_boundary_zh.png

# font sweep: 9 fonts x 7 block sizes, 14 px, 20 lines/setting (~2 min)
python benchmarks/font_sweep.py --trials 20 --blocks 3,4,5,6,7,9,12 --size 14

# context / word-frequency prior (~2 min) and other mask types (~15 s)
python benchmarks/context_prior.py --trials 100 --prior-trials 60
python benchmarks/other_masks.py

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

> Fonts come from your own system (`--fonts-dir` to override; `MOSAIC_FONTS_DIR` restricts the search to one directory). The benchmark used **Microsoft YaHei** from Windows; on Linux install a metric-similar CJK font (e.g. Noto Sans CJK) and pass `--fonts-dir`. The **boundary curve depends on font size vs block size**; absolute numbers will shift with a different font, the shape will not.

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

## Does context or a word-frequency prior change the boundary?

The main benchmark uses *random* GB2312 hanzi — the hardest case for an attacker: no common words, no syntax, no context. Real messages are full of very common words, and a human or an LLM uses context to narrow the candidates. We tested what that buys at **9 px blocks** (MS YaHei 14 px, 6 characters per line, exact alignment known, same synthetic protocol). Data: [`results/context_prior.json`](results/context_prior.json), [`results/context_prior.csv`](results/context_prior.csv); script: [`benchmarks/context_prior.py`](benchmarks/context_prior.py).

<p align="center">
  <img src="results/figures/context_prior.png" alt="Context prior experiment: pixel-only accuracy stays near 5% for random hanzi and common-word lines; a closed candidate set of N common words is ranked correctly 100% of the time" width="820">
</p>

| Regime | What the decoder is given | top-1 char | top-5 char | whole line exact |
|---|---|---:|---:|---:|
| **A. Random hanzi**, full alphabet | 100 lines / 600 chars; chooses among all 3,755 hanzi | 5.2% | 8.3% | 0/100 |
| **B. Common-word lines**, full alphabet | 3 random words from the top-800 two-character words, 100 lines / 600 chars; *same* 3,755-hanzi alphabet, no prior at decode time | 5.8% | 12.2% | 0/100 |
| **C. Prior-restricted**, N = 30 / 100 / 300 / 800 | decoder is *told* the answer is one of the N most common two-character words; every word in that closed list is scored by template matching (60 trials per N) | **100% word accuracy** at every N | — | — |

What this means:

- **Common words alone do not help the pixel matcher.** B vs A is +0.7 points, 35 vs 31 correct characters out of 600 — a two-proportion z = 0.51, p ≈ 0.61, i.e. noise. The pixels at 9 px simply do not discriminate; using common words does not change the alphabet or the evidence.
- **Narrowing the candidate set is decisive.** When the decoder knows the answer is one of N common words (peak: N = 800), the right word is ranked first in every one of the 60 trials at each N. The gap between ~5% and 100% is *information supplied from outside the pixels*: a semantic/context prior, here modelled as a closed word list.
- **This is an optimistic upper bound, not a claim about real chat.** C assumes the exact alignment and that the true word is in the list; the near-ties are real (e.g. `应该` vs `业务` at R² ≈ 1.00 vs 0.995), so the pixel score alone would not separate them confidently. A real LLM reading a conversation can bring a far richer prior than a frequency list — and can also be wrong. The word list is the top 800 two-character hanzi words from jieba's dictionary ([`benchmarks/data/common_words_zh.txt`](benchmarks/data/common_words_zh.txt)).

## Other mask types: blur, translucent brush, and opaque fill

The main benchmark is about pixelation. What about the other tools in a screenshot editor? On the same synthetic line `本月团队发了奖金` ("the team got a bonus this month"; MS YaHei 14 px, 8 characters), decoded at pixel level with the exact font, size, pen position and a 653-character alphabet (the 651 distinct hanzi in the common-word list, plus the line's own characters). Data: [`results/other_masks.json`](results/other_masks.json), [`results/other_masks.csv`](results/other_masks.csv); script: [`benchmarks/other_masks.py`](benchmarks/other_masks.py).

<p align="center">
  <img src="results/figures/other_masks.png" alt="Same synthetic line under Gaussian blur, semi-transparent black brush after contrast stretch, 9 px pixelation, and solid black" width="860">
</p>

| Redaction applied | What the decoder saw | Characters correct (top-1) | R² |
|---|---|---:|---:|
| Gaussian blur, σ = 1.0 px | image blurred; templates blurred with the same σ | 8/8 | 0.7629 |
| Gaussian blur, σ = 2.0 px | same | 8/8 | 0.5048 |
| Gaussian blur, σ = 3.0 px | same | 1/8 | 0.3544 |
| Black brush, 90% opaque | linearly contrast-stretched back to [ink, bg] | 8/8 | 0.9995 |
| Black brush, 95% opaque | same | 8/8 | 0.9984 |
| Black brush, 99% opaque | same | 8/8 | 0.9315 |
| Pixelation, 9 px (reference) | block means, block-level decoder on the same alphabet | 1/8 | 0.9970 |
| **Solid black, 100% opaque** | nothing (single constant) | **0/8 — unrecoverable** | — |
| **Crop / remove region** | nothing | **0/8 — unrecoverable** | — |

**How to read this honestly:**

- These are **ideal synthetic conditions**: exact integer-position rendering, no JPEG, no resize, no screenshot noise, no rounded-corner clipping, exact knowledge of the font/size/position, and no antialiasing mismatch. Real editors blur at unknown radius and may resample afterwards.
- For blur, the decoder is given the true σ and blurs every template the same way; a real attacker would have to estimate σ, and larger or unknown blur would be harder. Even so, σ up to 2 px was fully recovered, and σ = 3 px still got one character right. Blur is a lossy filter, not a one-way door.
- For the brush, "contrast-stretched" uses the observed minimum and maximum (i.e. the known bubble background and ink levels). A black brush at 90–99% opacity leaves an 8-bit image whose dark values still differ; rescaling reveals the glyph shapes. At 100% opacity every pixel becomes the same value and nothing remains.
- **The safe options are the ones with no original pixel information left: a 100% opaque solid fill over the whole bubble, cropping, or re-rendering.** See [`docs/defense.md`](docs/defense.md).

## What we tested on real screenshots (and did not recover)

Two real WeChat screenshots were tested and **neither could be reliably recovered**; see [`docs/negative-results.md`](docs/negative-results.md). They are not included in this repository (privacy).

- **Light-mode screenshot**, 568×713, five mosaic bubbles, 9×9 px blocks, ~14 px text. Geometry (block size, rectangle bounds, columns) is exact; the guessed character counts are ~1 / 2 / 7 / 8 / 6. Decoding across 5 fonts × 4 sizes gave R² ≈ 0.99 but mutually contradictory strings; **no reliable text**.
- **Dark-mode screenshot**, 349×245, three bubbles, 9×9 px blocks — light text on dark bubbles and dark text on a green bubble, with rounded-corner clipping contaminating edge blocks. Exhaustive pair search over all 3867² character pairs gave plausible-K, R² ≈ 0.9999 "answers" that were all nonsense (e.g. 静史 / 屡茧 / 罩帘); the two short bubbles have only 8 block means for 2 characters.

This matches the published field reports: fully-masked, context-free screenshots failed; screenshots with *partial* plaintext / context succeeded. Context and partial text provide far more information than the mosaic itself.

## How our numbers compare with public reports

Several "AI breaks the mosaic" stories went viral, and readers often ask why our 9 px result is so pessimistic when those posts report near-perfect recovery. The short answer: **the setups differ**. Our synthetic benchmark deliberately uses the worst case for the attacker in candidate set (random rare hanzi from 3,755) while giving them the best case in alignment and font; the viral cases typically have far more blocks per character, a tiny candidate set (a Latin word, digits), a guessed exact font, multiple screenshots or partial plaintext — and an interactive agent with tens of commands and minutes per bubble.

| Reported case (not reproduced by us) | Setup as reported | Where it sits relative to our boundary |
|---|---|---|
| [新智元 / 智源](https://hub.baai.ac.cn/view/60773) (English: [36Kr EU](https://eu.36kr.com/en/p/4115508681836293)) — "GPT-6.3 Astra" removes a heavy mosaic | ~14×14 px mosaic where **one character spans only ~4×4 blocks**; PingFang font comparison; 9m06s, ~40 chars nearly exact; a separate run took 27 commands / 9m22s to get `Anthropic` | A character spanning 4×4 blocks is our *easy* regime: 4 px blocks at 14 px text give 96.7% top-1 and 27/30 exact in our table; 3 px blocks give 100%. A Latin word is a tiny candidate set. "Nearly exact" is not exact. We did not test the claimed model or vendor. |
| [第一财经 / 南方+](https://www.nfnews.com/content/5yppNQvEyp.html) — reporter tries it | 3 attempts on **fully mosaicked, context-free** screenshots failed (only character counts from bubble widths); with a second screenshot retaining **partial plaintext / context**, ~22 min guessed most characters, some punctuation wrong | Mirrors our [negative results](docs/negative-results.md) and our context-prior result: full-mask, context-free is the hard case; partial plaintext supplies the candidate set. An expert quoted there recommends opaque solid-colour blocks. |
| [阿里云开发者社区](https://developer.aliyun.com/article/1801024) — five redaction "exploits" | Pixel mosaic brute-forced with a **27,000+ glyph library** recovered a sentence with digits; Gaussian blur radius ~7.5 px recovered; **~96.47% opaque** iPhone marker recovered by stretching; **100% solid black failed** | Same direction as our [other masks](#other-mask-types-blur-translucent-brush-and-opaque-fill) experiment (blur and translucent brush leak; 100% opaque does not). A 27,000+ glyph library plus known font is a stronger attacker than our 653–3,755-character tests. |
| [IT之家](https://www.ithome.com/1/043/767.htm) / [泡泡网](https://www.pcpop.com/article/6965771.shtml) — blogger 笪屹超人 | **3 screenshots, residual strokes, 6,763-character** matching set; 1m51s; says a single block ≥ 20×20 px is unidentifiable | "Residual strokes" and multiple screenshots mean the input was not a clean full-mask mosaic; the large-block statement agrees with our boundary (larger B/glyph ratio collapses recovery). |

The full table with sources, caveats and reading notes is in [`docs/public-reports.md`](docs/public-reports.md). All external claims are reported as published and were **not** independently verified by this project; no real screenshots are included here.

## When can a mosaic be broken at all?

| Condition | Effect |
|---|---|
| Block size B ≤ 5–7 px with normal chat fonts | Realistic attack surface |
| Each character still covered by ≳ 5×5–7×7 blocks | Needed for reliable per-character matching |
| Unknown font/size/position | Large penalty; usually fatal without reference text |
| Partial plaintext or a same-font reference screenshot | Huge help — gives font, size, spacing, context |
| Common phrases / chat context | Narrows candidates; turns "top-50" into plausible text. In our experiment, common words *alone* (full alphabet) did not help at 9 px; a closed N ≤ 800 candidate list did (100% top-1) |
| Dark mode, green bubbles, rounded clipping, multi-line | More unknowns; edge blocks must be excluded |
| 9 px blocks + 14 px Chinese text | Percentage-level per-character accuracy; not usable without extra priors |

## Defense

If you want to hide text in a screenshot, **a pixelation mosaic is a lossy average, not redaction**. Use one of:

1. **Opaque solid fill** (e.g. 100% black/white rectangle drawn over the region), or
2. **Crop** the sensitive region out entirely, or
3. Re-render from scratch — never ship the original pixels under a translucent brush or blur.

Our [other-masks experiment](#other-mask-types-blur-translucent-brush-and-opaque-fill) confirms this synthetically: Gaussian blur up to σ = 2 px and black brushes at 90–99% opacity were fully recovered; 100% solid black and cropping left nothing. More: [`docs/defense.md`](docs/defense.md).

## Limitations

- **Synthetic and idealised.** Text is rendered cleanly at integer positions with MS YaHei; mosaics are exact block means with no JPEG, resize, screenshot noise or colour management. Real screenshots add unknown fonts, sizes, sub-pixel phase, rounding and compression — usually making recovery harder, but we have not quantified every factor.
- **Known alignment, known font, known length.** The main benchmark gives the decoder the exact pen position, font, size and character count. The `searched` rows probe a small offset grid only; the `demo` CLI and the GIF use the same best-case convention. Real attackers must search or guess.
- **One alphabet, one language.** The main table is random GB2312 level-1 hanzi (3,755 characters). Digits, Latin letters, punctuation, emoji, Traditional Chinese and mixed text have different (often much smaller) candidate sets and are not covered by the headline numbers. Our [other-masks](#other-mask-types-blur-translucent-brush-and-opaque-fill) and [context-prior](#does-context-or-a-word-frequency-prior-change-the-boundary) experiments use narrower 653-character alphabets and are not directly comparable to the main table.
- **The context-prior 100% is an upper bound.** It assumes the true word is in a closed list of common words and that alignment is exact; ties between top candidates are close. It measures the value of candidate-set narrowing, not the accuracy of any real LLM.
- **Other masks are a separate, small study.** One line, one font, 8 characters, 8-bit synthesis, no resampling; blur decoders know σ and brush decoders know the extremes. Results show the direction (blur/translucent leak; opaque fill does not), not universal success rates.
- **Small samples.** 30 lines per main setting (180 characters), 20 per font-sweep setting, 100 lines per context-prior regime, 60 trials per N, one line per other-mask case. Differences of a few points are sampling noise.
- **Negative real-screenshot results are two screenshots**, not a survey; see [`docs/negative-results.md`](docs/negative-results.md).
- **Public-report comparisons are not reproductions.** See [`docs/public-reports.md`](docs/public-reports.md).

## Repository layout

```
mosaic_recover/      toolkit: regions.py, engine.py, synthetic.py, cli.py
benchmarks/          run_benchmark.py (full grid + examples figure), font_sweep.py (9 fonts),
                     make_r2_trap.py, make_safety_boundary.py, context_prior.py, other_masks.py,
                     data/common_words_zh.txt (top-800 two-character words, frequency sorted)
results/             benchmark.csv / _summary.json, font_sweep.csv/.json, context_prior.csv/.json,
                     other_masks.csv/.json, figures/*.png
tests/               test_engine.py + run_tests.py (no pytest needed)
docs/                how-it-works.md, negative-results.md, defense.md, public-reports.md
examples/            make_example.py, make_demo_gif.py, demo.gif, demo_pair_*.png (synthetic only)
CHANGELOG.md         release notes and version history
```

## Scope & ethics

This is a **measurement and education** project: to quantify how much information pixelation leaves, to show why "R² = 0.999" is not a recovered message, and to help people pick safe redaction. Use it only on images you own or have explicit permission to test. Do not use it to read other people's private messages. Contributions of new fonts, sizes and platforms are welcome — synthetic data only, please (see [`CONTRIBUTING.md`](CONTRIBUTING.md)).

## License

MIT — see [`LICENSE`](LICENSE). If you use this work, a link back is appreciated.
