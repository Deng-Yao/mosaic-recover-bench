"""Does context / a common-word prior change how much a 9px mosaic leaks?

The main benchmark uses random GB2312 level-1 hanzi, which is the hardest
possible case (no common words, no language prior).  Real chat messages are
full of very common words, and a human (or an LLM) uses context to narrow the
candidates.  This experiment measures what that buys on the SAME mosaic
protocol (MS YaHei 14px):

  A. random hanzi                  -> full 3755-hanzi alphabet, pixel evidence only
  B. common-word lines             -> lines built from very common 2-char words,
                                       decoded with the SAME full alphabet (no
                                       extra information at decode time!)
  C. prior-restricted decoding     -> the decoder only gets to choose among the
                                       N most frequent 2-char words, i.e. it KNOWS
                                       the answer is one of the most common replies.

So the gap B vs A measures how much common words alone help pixel matching;
C measures what happens when a context/language prior narrows the candidates
to N.  (Chinese frequency data: benchmarks/data/common_words_zh.txt, top 800
two-character hanzi words exported from jieba's dictionary.)

Outputs
-------
results/context_prior.csv
results/context_prior.json
results/figures/context_prior.png
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mosaic_recover import FontSpec, TemplateBank, find_any_cjk_font, make_line, decode_line, gb2312_level1

WORDS_FILE = ROOT / "benchmarks" / "data" / "common_words_zh.txt"


def load_common_words():
    return [w.strip() for w in WORDS_FILE.read_text(encoding="utf-8").splitlines() if w.strip()]


def acc_known_alignment(spec, bank, texts, block=9, seed=0, beam=5):
    rng = random.Random(seed)
    top1 = top5 = exact = 0
    n = 0
    for text in texts:
        pen_x = 6 + rng.randint(0, block - 1)
        ytop = 5 + rng.randint(0, 3)
        line = make_line(text, block, spec, pen_x=pen_x, ytop=ytop)
        res = decode_line(line, bank, beam=beam, topk=5)
        for k, cell in enumerate(res.cells):
            cand = [c for c, _ in cell.top]
            top1 += int(bool(cand) and cand[0] == text[k])
            top5 += int(text[k] in cand[:5])
            n += 1
        exact += int(res.text == text)
    return dict(top1=round(top1 / n, 4), top5=round(top5 / n, 4), exact=round(exact / len(texts), 4), n=len(texts))


def prior_restricted(words, spec, block=9, seed=0, trials=20):
    """The decoder knows the answer is one of `words` (length-2); which one?

    For each trial a random word from the set is mosaicked, then EVERY word in
    the set is scored by template matching against the block values; report the
    top-1 word accuracy.  This is the best a pixel-only decoder can do with the
    prior; a real LLM would also use the sentence context.
    """
    rng = random.Random(seed)
    chars = sorted(set("".join(words)))
    cidx = {c: i for i, c in enumerate(chars)}
    bank = TemplateBank(spec, chars, w=int(round(spec.adv)) + 10, h=spec.size + 18, x_off=2, y_off=0)
    hit = 0
    total = 0
    for t in range(trials):
        truth = rng.choice(words)
        pen_x = 6 + rng.randint(0, block - 1)
        ytop = 5 + rng.randint(0, 3)
        line = make_line(truth, block, spec, pen_x=pen_x, ytop=ytop)
        D = (line.bg - line.region.values).reshape(-1).astype(np.float64)
        nb = D @ D
        scores = []
        for w in words:
            P = np.zeros_like(D)
            for k, ch in enumerate(w):
                P += bank.cell_contrib(int(round(line.pen_x - bank.x_off + k * spec.adv)),
                                       int(line.ytop - bank.y_off), line.region)[cidx[ch]]
            pp = float(P @ P)
            r2 = float((P @ D) ** 2) / (pp * nb) if pp > 1e-9 and nb > 0 else 0.0
            scores.append((r2, w))
        scores.sort(key=lambda x: -x[0])
        total += 1
        hit += int(scores[0][1] == truth)
    return dict(prior_size=len(words), trials=total, prior_top1=round(hit / total, 4))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", type=int, default=9)
    ap.add_argument("--size", type=int, default=14)
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--prior-trials", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fonts-dir", default=None)
    args = ap.parse_args(argv)
    font_path = find_any_cjk_font(args.fonts_dir)
    if not font_path:
        raise SystemExit("no CJK font available")
    spec = FontSpec(font_path, 0, args.size)
    hanzi = gb2312_level1()
    words800 = load_common_words()
    print("font:", font_path, "block:", args.block, "size:", args.size, "words:", len(words800))
    rng = random.Random(args.seed)
    t0 = time.time()
    report = dict(font=Path(font_path).name, block=args.block, size=args.size, seed=args.seed,
                  words_source="jieba dictionary top-800 two-char hanzi words", runs=[])
    bank_full = TemplateBank(spec, hanzi, w=int(round(spec.adv)) + 10, h=spec.size + 18, x_off=2, y_off=0)

    # A. random hanzi, full alphabet (the main-benchmark regime)
    texts = ["".join(rng.choice(hanzi) for _ in range(6)) for _ in range(args.trials)]
    a = acc_known_alignment(spec, bank_full, texts, block=args.block, seed=args.seed + 1)
    report["runs"].append(dict(regime="A_random_hanzi_full_alphabet", **a))
    print("A random hanzi / full alphabet:", a, flush=True)

    # B. common-word lines (3 random top-800 words = 6 chars), SAME full alphabet
    lines = ["".join(rng.choice(words800) for _ in range(3)) for _ in range(args.trials)]
    b = acc_known_alignment(spec, bank_full, lines, block=args.block, seed=args.seed + 2)
    report["runs"].append(dict(regime="B_common_word_lines_full_alphabet", **b))
    print("B common-word lines / full alphabet:", b, flush=True)

    # C. prior-restricted: decoder knows the answer is one of the N most common words
    prior = []
    for n in (30, 100, 300, 800):
        words_n = words800[:n]
        pr = prior_restricted(words_n, spec, block=args.block, seed=args.seed + n, trials=args.prior_trials)
        prior.append({"N": n, **pr})
        print(f"C prior N={n}: {pr}", flush=True)
    report["C_word_prior"] = prior
    report["seconds"] = round(time.time() - t0, 1)

    out = ROOT / "results"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    with open(out / "context_prior.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["experiment", "block", "size", "trials", "top1", "top5", "exact", "prior_N", "prior_top1"])
        for r in report["runs"]:
            w.writerow([r["regime"], args.block, args.size, r["n"], r["top1"], r["top5"], r["exact"], "", ""])
        for p in prior:
            w.writerow(["C_prior_restricted", args.block, args.size, p["trials"], "", "", "", p["prior_size"], p["prior_top1"]])
    (out / "context_prior.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved results/context_prior.csv / .json;", report["seconds"], "s")
    try:
        make_figure(report, out / "figures" / "context_prior.png")
        print("saved results/figures/context_prior.png")
    except Exception as e:  # pragma: no cover
        print("figure failed:", type(e).__name__, e)


def make_figure(report, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    runs = {r["regime"]: r for r in report["runs"]}
    a = runs["A_random_hanzi_full_alphabet"]
    b = runs["B_common_word_lines_full_alphabet"]
    prior = report["C_word_prior"]
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.3), dpi=160)
    ax = axes[0]
    labels = ["A. random hanzi\n(no prior)", "B. common-word lines\n(full alphabet)"]
    vals = [a["top1"] * 100, b["top1"] * 100]
    bars = ax.bar(labels, vals, color=["#95a5a6", "#e67e22"], width=0.55)
    for bb, v in zip(bars, vals):
        ax.text(bb.get_x() + bb.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", fontsize=10.5, weight="bold")
    ax.set_ylim(0, 100)
    ax.set_ylabel("top-1 character accuracy (%)")
    ax.set_title(f"Pixel evidence only: {report['block']}px blocks, {report['size']}px YaHei, 6 chars")
    ax.grid(axis="y", alpha=0.3)

    ax2 = axes[1]
    xs = [p["prior_size"] for p in prior]
    ys = [p["prior_top1"] * 100 for p in prior]
    ax2.plot(xs, ys, "o-", color="#2e86de", lw=2.2, ms=6)
    for x, y in zip(xs, ys):
        ax2.annotate(f"{y:.0f}%", (x, y), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9)
    ax2.set_xscale("log")
    ax2.set_xticks(xs)
    ax2.set_xticklabels([str(x) for x in xs])
    ax2.set_ylim(0, 108)
    ax2.set_xlabel("candidate-set size N (most common two-character words)")
    ax2.set_ylabel("top-1 word accuracy (%)")
    ax2.set_title("C. If the answer is known to be one of N common words")
    ax2.grid(alpha=0.3)
    fig.suptitle("What a language prior buys at 9px blocks: context narrows the candidate set, not the pixels", fontsize=11.5)
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


if __name__ == "__main__":
    main()
