#!/usr/bin/env python3
"""Check butteraugli 3-norm and ssimulacra2 against human scores on HDR images (AIC-HDR2025).

The AIC-HDR2025 dataset (https://github.com/jpeg-aic/AIC-HDR2025, scores under CC BY 4.0) gives
quality in just-noticeable differences (JND) for 5 HDR PQ sources, each compressed with AVIF and
JPEG XL (and two other codecs) at 5 bit rates, together with the authors' metric scores.
Download its data/*.csv files into work/aic-hdr first. No images are needed.

Three questions, for the JPEG XL and AVIF images only:
1. How well does each metric rank the images as people do?
2. What do people say about AVIF bits / JPEG XL bits at equal quality?
3. Is a metric biased towards one codec? For a JND target, people give a bit ratio R_h. The
   metric gives R_m: the AVIF bits needed for the metric score that the JPEG XL image has at that
   target. R_m / R_h above 1 means the metric makes AVIF look worse than people find it.

Writes results/aic_hdr_check.json. Run with: .venv/bin/python -I scripts/analyze_aic_hdr.py
"""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "work/aic-hdr"
METRICS = {"Butteraugli-pnorm": "butteraugli 3-norm", "SSIMULACRA 2": "ssimulacra2",
           "Butteraugli-max": "butteraugli max", "HDR-VDP-2": "HDR-VDP-2", "CVVDP": "ColorVideoVDP"}
PAIR = ("JPEG-XL", "AVIF")
JND_TARGETS = [0.5, 1.0, 1.5, 2.0, 2.5]
# This study's HDR quality levels, as ssimulacra2 targets (results/summary.json).
OUR_SSIM2_LEVELS = {85: 80.8, 90: 84.0, 95: 88.4, 98: 90.6}


def read(name):
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def spearman(a, b):
    return pearson(ranks(a), ranks(b))


def interpolate(points, x):
    """Piecewise-linear y at x for points sorted by x; None outside their range."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if min(x0, x1) <= x <= max(x0, x1) and x0 != x1:
            return y0 + (x - x0) / (x1 - x0) * (y1 - y0)
    return None


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def main():
    scores = [r for r in read("metric_scores.csv") if r["codec"] in PAIR]
    curves = defaultdict(list)  # (source, codec) -> [(jnd, log bpp)] from the fitted human curves
    for r in read("rd_curves.csv"):
        if r["codec"] in PAIR:
            curves[(r["source"], r["codec"])].append((float(r["jnd"]), math.log(float(r["bpp"]))))
    sources = sorted({r["source"] for r in scores})
    result = {"images": len(scores), "sources": sources}

    # 1. Rank agreement with people.
    result["correlation"] = {}
    for col, name in METRICS.items():
        row = {}
        for label, rs in [("both", scores)] + [(c, [r for r in scores if r["codec"] == c]) for c in PAIR]:
            row[label] = abs(spearman([float(r[col]) for r in rs], [float(r["jnd"]) for r in rs]))
        per_source = [abs(spearman([float(r[col]) for r in scores if r["source"] == s],
                                   [float(r["jnd"]) for r in scores if r["source"] == s])) for s in sources]
        row["within_source_median"] = sorted(per_source)[len(per_source) // 2]
        result["correlation"][name] = row

    # 2 and 3. Bit ratios at equal JND, from people and from each metric.
    human, bias = defaultdict(dict), {name: defaultdict(dict) for name in METRICS.values()}
    for s in sources:
        metric_curve = {c: {col: sorted((math.log(float(r["bpp"])), float(r[col])) for r in scores
                                        if r["source"] == s and r["codec"] == c) for col in METRICS} for c in PAIR}
        for t in JND_TARGETS:
            lb = {c: interpolate(sorted(curves[(s, c)]), t) for c in PAIR}
            if None in lb.values():
                continue
            r_h = math.exp(lb["AVIF"] - lb["JPEG-XL"])
            human[t][s] = r_h
            for col, name in METRICS.items():
                m_jxl = interpolate(metric_curve["JPEG-XL"][col], lb["JPEG-XL"])
                if m_jxl is None:
                    continue
                lb_avif = interpolate(sorted((m, b) for b, m in metric_curve["AVIF"][col]), m_jxl)
                if lb_avif is None:
                    continue
                bias[name][t][s] = math.exp(lb_avif - lb["JPEG-XL"]) / r_h
    result["human_avif_over_jxl_bits"] = {
        str(t): {"per_source": v, "geomean": geomean(list(v.values())), "n": len(v)} for t, v in human.items()}
    result["metric_ratio_over_human_ratio"] = {
        name: {str(t): {"per_source": v, "geomean": geomean(list(v.values())), "n": len(v)}
               for t, v in d.items() if v} for name, d in bias.items()}
    for name, d in bias.items():
        pooled = [x for v in d.values() for x in v.values()]
        result["metric_ratio_over_human_ratio"][name]["all"] = {
            "geomean": geomean(pooled), "n": len(pooled), "min": min(pooled), "max": max(pooled)}

    # 4. Where this study's quality levels fall on the JND scale, through ssimulacra2.
    xs = [float(r["SSIMULACRA 2"]) for r in scores]
    ys = [float(r["jnd"]) for r in scores]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    result["jnd_at_our_levels"] = {
        "ssimulacra2_range_in_dataset": [min(xs), max(xs)], "jnd_range_in_dataset": [min(ys), max(ys)],
        "linear_fit": {"slope_jnd_per_point": slope, "intercept": my - slope * mx},
        "levels": {str(q): my + slope * (v - mx) for q, v in OUR_SSIM2_LEVELS.items()}}

    (ROOT / "results/aic_hdr_check.json").write_text(json.dumps(result, indent=1))

    print(f"{len(scores)} JPEG XL and AVIF images from {len(sources)} sources")
    print("\nSpearman correlation with JND (absolute value):")
    for name, row in result["correlation"].items():
        print(f"  {name:20s} both {row['both']:.3f}  JPEG XL {row['JPEG-XL']:.3f}  AVIF {row['AVIF']:.3f}  "
              f"within source (median) {row['within_source_median']:.3f}")
    print("\nPeople: AVIF bits / JPEG XL bits at equal JND:")
    for t, v in result["human_avif_over_jxl_bits"].items():
        print(f"  JND {t}: geomean {v['geomean']:.2f} (n={v['n']}) "
              + " ".join(f"{s}={x:.2f}" for s, x in v["per_source"].items()))
    print("\nMetric's bit ratio / people's bit ratio (above 1: the metric makes AVIF look worse than people do):")
    for name, d in result["metric_ratio_over_human_ratio"].items():
        a = d["all"]
        print(f"  {name:20s} all {a['geomean']:.2f} (n={a['n']}, range {a['min']:.2f}-{a['max']:.2f})  "
              + " ".join(f"JND {t}: {v['geomean']:.2f}" for t, v in d.items() if t != "all"))
    j = result["jnd_at_our_levels"]
    print(f"\nssimulacra2 in the dataset: {j['ssimulacra2_range_in_dataset'][0]:.1f} to "
          f"{j['ssimulacra2_range_in_dataset'][1]:.1f}; JND {j['jnd_range_in_dataset'][0]:.2f} to "
          f"{j['jnd_range_in_dataset'][1]:.2f}")
    print("This study's levels on the JND scale (linear fit through ssimulacra2): "
          + ", ".join(f"q{q}: {v:.2f}" for q, v in j["levels"].items()))


if __name__ == "__main__":
    main()
