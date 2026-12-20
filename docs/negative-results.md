# Negative results: two real screenshots that were not recovered

These two experiments motivated the benchmark. Both images were provided by the author for testing; **the screenshots are not included in this repository** for privacy. All observations below are measurements of those images.

## 1) Light-mode WeChat screenshot (568×713)

Five left-aligned grey bubbles, each masked by a pure grey pixelation mosaic. Measured facts:

| Bubble | Mosaic blocks (9×9 px) | Pixel size | Block values (R, top / bottom row) | Bubble width | Estimated chars |
|---|---|---|---|---|---:|
| 1 | 2×2 | 18×18 | 180 185 / 224 225 | 44 px | 1 |
| 2 | 2×4 | 36×18 | 185 171 150 219 / 196 190 182 231 | 57 px | 2 |
| 3 | 2×11 | 99×18 | 209 … / 172 … | 127 px | 7 |
| 4 | 2×13 | 117×18 | 213 … / 160 … | 141 px | 8 |
| 5 | 3×10 (bottom clipped by bubble corner) | 90×27 | 188 177 150 … / 220 217 214 … | 116 px | 6 |

- Bubble background ≈ 238, title-text ink ≈ 25 → expected contrast `K ≈ 213`.
- Blocks are perfectly flat (std = 0) on one global 9 px grid; edges confirmed by run-length scans.
- Character counts follow from the bubble geometry: `width = 14·n + 24` for 14 px text.

**Decoding attempt.** 3,760 templates (GB2312 level 1 + ASCII + punctuation), 5 fonts (Microsoft YaHei normal/bold/light, SimHei, DengXian) × 4 sizes × offsets, beam search + coordinate ascent, physical `K ≈ 213` penalty. Per bubble, best configurations had `R²` 0.989–0.999 and `K` within the plausible range — yet:

- Bubble 1 best guesses: 歼 / 呼 / 守 (depends on font)
- Bubble 2: 调提 / 漂寿 / 荧荧
- Bubble 3: 芯严二刀工汀【 / 已瘫壮怎骋汁滴 / 础凯刃列扎祁贸
- Bubble 4: 诉糟违活十篇赴泪 / 崭圃讹诚人融必嵌 / 配飘谜忙滚附忻几
- Bubble 5: 忧告头卞址嗓 / 血血九穴泣峭

All are nonsense and mutually contradictory. **No reliable text.** What is reliable: block geometry and the approximate character counts. Why: 2 rows of blocks per line, ~2–4 block values per character (see §4 of [how-it-works.md](how-it-works.md)).

## 2) Dark-mode WeChat screenshot (349×245)

Three masked bubbles; page background 30, incoming bubble background 47, outgoing bubble green `(53, 210, 141)`. Same 9 px blocks, different grid origin.

- **D1** (incoming, long): 2×15 block grid. Full flat blocks (R): top row `94 73 71 90 64 71 77 87 91 82 76 77 74`, bottom row `119 110 112 108 104 116 119 102 122 125 129 138 101`; the first and last columns are cut by rounded corners. Bottom row is much brighter than top → light text on dark bubble. Estimated **9–10 characters**.
- **D2** (incoming, short): 2×4 blocks. `52 66 50 50 / 77 148 128 100`. Bubble width 52 px → **2 characters**. Good blocks are only the 2×4 = **8 block means**.
- **D3** (outgoing, green): 2×4 blocks, G channel `177 177 182 204 / 150 145 144 202` (green bg 210) → dark text, **2 characters**, again 8 block means.

**Attempts.**

1. Beam-search decoding over 3,760 characters × 7 fonts × 5 sizes × offsets, with a `K` plausibility penalty (`work` history, not shipped). Every configuration produced different nonsense (e.g. D1: 罢寐源山槛顶翻晌睹% / 表症勃洼挝埂埔盖剂).
2. **Exhaustive pair search** for the two 2-character bubbles: all 3,867 × 3,867 ≈ 15 million character pairs, 4 fonts × 2 sizes × pen-position grids, vectorised least squares with `K` bounds. Top hits: D2 静史 (R² 0.99996, K 143) / 妻赦 / 屡茧 / 勇籍; D3 罩帘 (R² 0.99990, K 202) / 笑拭 / 嘲馆 / 糊馆. Every top hit is a nonsense word; common chat words (好的/哈哈/嗯嗯/晚安/在吗/收到…) never ranked. With 8 observations for 2 characters, thousands of pairs attain R² > 0.999.
3. A 340k-entry dictionary prior over jieba's lexicon produced equally meaningless low-confidence winners. It is not part of the shipped toolkit (no lexicon is bundled; bring your own).

**Conclusion.** Dark mode and two-character messages are *harder* than the light screenshot. The honest output is "unknown", with geometry + character count only.

## 3) What the failures taught us

1. A mosaic with ~2–4 block values per character is effectively **irreversible without extra information** for a 3,755-character alphabet.
2. `R² > 0.999` is not evidence of correctness (the [R² trap](how-it-works.md#the-r2-trap)).
3. Geometry is the reliable part: block size, rectangle bounds, number of block columns, bubble geometry → character count.
4. This agrees with field reports: fully-masked, context-free screenshots failed; a second screenshot with partial plaintext (giving font, size, spacing and context) succeeded.
5. The published "AI breaks mosaic" demos are therefore best explained by **small blocks, known/aligned font, partial cues or context**, not by an inverse operation on the mosaic.
