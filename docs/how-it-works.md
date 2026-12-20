# How it works

## 1. The forward model

A pixelation mosaic replaces every `B × B` block by the mean of its pixels. For text drawn with anti-aliased coverage `α ∈ [0,1]` on bubble background `BG` with ink value `INK`:

```
original pixel  = BG + (INK − BG) · α
observed block  = mean(original pixels)
                = BG + (INK − BG) · mean(α over the block)
contrast    D   = (observed − BG) · s = K · mean(α),   K = |INK − BG|,  s = sign(INK − BG)
```

For dark text on a light bubble `s = −1`; for light text on a dark bubble `s = +1`.

So a candidate `(character, font, size, pen position)` predicts a contrast pattern over the block grid simply by rendering the glyph and box-filtering its coverage. Nothing is inverted; we only ask: *which rendered character, summed over the line, best predicts the observed block values?*

## 2. Scoring a candidate line

Given observations `D` (one value per block) and a predicted pattern `P` (same length, alpha units), fit the single scalar `K`:

```
K = (P·D) / (P·P)
R² = 1 − |D − K·P|² / |D|²
```

`K` is physically bounded: for the bubbles we studied, `INK` is around 25 and `BG` around 238 (light mode) → `K ≈ 213`; dark mode `BG = 47`, ink up to ~230 → `K ≤ 208`; green bubble (`G` channel, bg 210) → dark text `K ≤ ~190`. Configurations whose fitted `K` is outside the plausible range are rejected or penalised.

A single character occupies ~`a/B` blocks horizontally and ~`1–2` rows vertically; its own contribution is gathered from all blocks it overlaps, weighted by the fraction of the block it covers (`TemplateBank.block_weights`).

## 3. Search

For a line of `n` characters:

1. Render the 3,755 GB2312 level-1 hanzi (plus ASCII/punctuation) with the chosen font and size → `TemplateBank`.
2. For each character position `k`, compute `contrib[k]` = predicted block pattern for every candidate at pen `x_start + k·advance`.
3. **Beam search** left→right: keep the `beam` best partial sums under `R²` (beam 5–8 in the benchmark).
4. **Coordinate ascent**: re-score each position given the others, several passes.
5. Report top-k candidates per position and the best full string.

The decoder must be told (or search for) the number of characters, the font, the size and the pen position. The benchmark measures **known alignment** (upper bound) and **searched alignment** (a small offset grid around the true position).

## 4. Why it fails at 9 px blocks with 14 px type

A 14 px full-width glyph gets an advance of 14 px, so under 9 px blocks it overlaps about `14/9 ≈ 1.56` block columns and 2 block rows → **≈ 2–4 block values per character**. Four real-valued numbers cannot identify one character out of 3,755 alternatives: thousands of hanzi share the same coarse "ink map". The benchmark confirms: 6% top-1 at 9 px, 0/30 lines exact.

This is an information problem, not a search problem. Longer context, language priors or partial plaintext can narrow the candidates, but with fully mosaicked, context-free text there is generally nothing to narrow.

## 5. The R² trap

With only a handful of observations, a high `R²` is cheap. At 9 px blocks, `benchmarks/make_r2_trap.py` decodes the same 26 block means under several fonts/sizes; every fit is ≥ 0.995, yet the strings are all different and all wrong. A "perfect fit" only says the predicted pattern has the same *shape* as the observed one after scaling — a necessary, not sufficient, condition for correctness.

Practical rule: **never report a single "decoded" string from a small number of blocks as fact.** Report candidate lists, contrast consistency, and an honest confidence (near zero when top candidates are close).

## 6. Dark mode, colour and rounded clipping

- **Light text on dark bubble**: set `ink_sign=+1`; `D = observed − BG` (positive for ink).
- **Green bubble**: read the **G channel** (green background 210, dark text lowers G); pass `channel=1, bg_value=210, ink_sign=+1` or `-1` depending on which direction you measure.
- **Rounded corners**: blocks straddling the bubble's rounded border mix bubble colour and page colour, so they are not pure block means. Exclude them (they have within-block `std > 0`) and do not use them as observations.
- **Multi-line messages** need a line count / line spacing; the current tool assumes single-line regions.

## 7. Limits

- The main benchmark and toolkit only model **pixelation (block-mean) mosaics**. Resampling, JPEG compression or a screenshot that was resized change the effective block phase and blur block means; those are not modelled. [`benchmarks/other_masks.py`](../benchmarks/other_masks.py) is a separate small experiment on Gaussian blur and semi-transparent brush strokes (see the README section "Other mask types"): blur decoders know σ, brush decoders know the ink/background extremes, and the study covers one synthetic line only.
- Fonts must be available locally; the match is only as good as the font guess. WeChat uses different fonts on Windows / macOS / iOS / Android.
- No language model is bundled. Candidate ranking here is purely pixel-based; [`benchmarks/context_prior.py`](../benchmarks/context_prior.py) only *simulates* a prior by restricting or listing candidates, it does not add a language model.
- The whole approach is a research/educational measurement; see the ethics note in the README.
