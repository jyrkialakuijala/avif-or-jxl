#!/usr/bin/env python3
"""Check butteraugli 3-norm and ssimulacra2 against human scores on 8-bit SDR images (CID22).

Input: results/cid22_metrics.jsonl from scripts/run_cid22_metrics.py: the CID22 validation set
(49 source images, 512x512) with its mean opinion scores (MCOS; higher is better) and our two
metrics. ssimulacra2 was fitted to the CID22 training set, which shares no source image with
this validation set but has the same encoders and viewing protocol.

Questions, for JPEG XL (libjxl effort 7) against AVIF (libaom speed 7 and speed 1):
1. How well does each metric rank images as people do, overall and at high quality?
2. What do people say about AVIF bits / JPEG XL bits at equal opinion score?
3. Is a metric biased towards one codec? For an opinion-score target, people give a bit ratio
   R_h. The metric gives R_m: the AVIF bits needed for the metric score that the JPEG XL image
   has at that target. R_m / R_h above 1 means the metric makes AVIF look worse than people
   find it.

Writes results/cid22_check.json. Run with: .venv/bin/python -I scripts/analyze_cid22.py
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402
from bench.rng import Rng  # noqa: E402

JXL = "JPEG_XL"
AVIFS = {"AVIF_aom_s7": "AVIF, libaom speed 7", "AVIF_aom_s1": "AVIF, libaom speed 1"}
METRICS = {"ba_p3": "butteraugli 3-norm", "ssim2": "ssimulacra2"}
MCOS_TARGETS = [55, 60, 65, 70, 75, 80, 85]
HIGH_QUALITY_MCOS = 70


def ranks(xs):
    order = np.argsort(xs, kind="stable")
    out = np.empty(len(xs))
    xs = np.asarray(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        out[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a, b):
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def metric_at_bpp(rows, metric, bpp):
    """Piecewise-linear metric value at a bit rate, in log bits per pixel; None outside the range."""
    pts = sorted((math.log(r["bpp"]), r[metric]) for r in rows)
    x = math.log(bpp)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return y0 + (x - x0) / (x1 - x0) * (y1 - y0)
    return None


def summarise(log_values, rng):
    """Geometric mean and bootstrap interval of per-image ratios given as logs."""
    v = np.array(log_values)
    if len(v) < 2:
        return {"n": len(v)}
    lo, hi = analyze.bootstrap_ci(np.exp(v), rng)
    return {"n": len(v), "geomean": float(math.exp(v.mean())), "ci95": [lo, hi]}


def main():
    rows = [json.loads(l) for l in (ROOT / "results/cid22_metrics.jsonl").read_text().splitlines()]
    rng = Rng(analyze.SEED)
    result = {"images": len(rows), "sources": len({r["reference_img"] for r in rows})}

    # 1. Rank agreement.
    subsets = {
        "all codecs": rows,
        "JPEG XL and AVIF (libaom)": [r for r in rows if r["encoder"] == JXL or r["encoder"] in AVIFS],
        f"JPEG XL and AVIF, opinion score at least {HIGH_QUALITY_MCOS}":
            [r for r in rows if (r["encoder"] == JXL or r["encoder"] in AVIFS) and r["mcos"] >= HIGH_QUALITY_MCOS],
    }
    result["spearman"] = {}
    for label, rs in subsets.items():
        result["spearman"][label] = {"n": len(rs), **{
            name: abs(spearman([r[m] for r in rs], [r["mcos"] for r in rs])) for m, name in METRICS.items()}}

    # 2 and 3. Bit ratios at equal opinion score.
    curves = defaultdict(list)
    for r in rows:
        curves[(r["reference_img"], r["encoder"])].append(r)
    sources = sorted({r["reference_img"] for r in rows})
    result["pairs"] = {}
    for avif, avif_name in AVIFS.items():
        human = {t: {} for t in MCOS_TARGETS}
        bias = {m: {t: {} for t in MCOS_TARGETS} for m in METRICS}
        for s in sources:
            jx, av = curves.get((s, JXL)), curves.get((s, avif))
            if not jx or not av:
                continue
            for t in MCOS_TARGETS:
                b_jxl = analyze.value_at(jx, "mcos", t)
                b_avif = analyze.value_at(av, "mcos", t)
                if b_jxl is None or b_avif is None:
                    continue
                human[t][s] = math.log(b_avif / b_jxl)
                for m in METRICS:
                    score = metric_at_bpp(jx, m, b_jxl)
                    if score is None:
                        continue
                    b_avif_metric = analyze.value_at(av, m, score)
                    if b_avif_metric is None:
                        continue
                    bias[m][t][s] = math.log(b_avif_metric / b_jxl) - human[t][s]
        pair = {"human_avif_over_jxl_bits": {str(t): summarise(list(v.values()), rng) for t, v in human.items()},
                "metric_ratio_over_human_ratio": {}}
        for m, name in METRICS.items():
            per_target = {str(t): summarise(list(v.values()), rng) for t, v in bias[m].items()}
            # One value per source image: its mean over the targets it reaches.
            per_image = defaultdict(list)
            for v in bias[m].values():
                for s, x in v.items():
                    per_image[s].append(x)
            per_target["all targets, per image"] = summarise([float(np.mean(x)) for x in per_image.values()], rng)
            high = defaultdict(list)
            for t in MCOS_TARGETS:
                if t >= HIGH_QUALITY_MCOS:
                    for s, x in bias[m][t].items():
                        high[s].append(x)
            per_target[f"targets at least {HIGH_QUALITY_MCOS}, per image"] = summarise(
                [float(np.mean(x)) for x in high.values()], rng)
            pair["metric_ratio_over_human_ratio"][name] = per_target
        result["pairs"][avif_name] = pair

    # 4. Where the metric scores of this study's SDR quality levels fall on the opinion scale.
    levels = json.loads((ROOT / "results/sdr_summary.json").read_text())["all"]["targets"]
    xs = np.array([r["ssim2"] for r in rows])
    ys = np.array([r["mcos"] for r in rows])
    result["opinion_score_at_our_levels"] = {}
    for q, target in sorted(levels["ssim2"].items(), key=lambda kv: int(kv[0])):
        near = ys[np.abs(xs - target) <= 1.0]
        result["opinion_score_at_our_levels"][q] = {
            "ssim2_target": target, "images_within_1_point": int(len(near)),
            "mcos_median": float(np.median(near)) if len(near) else None}
    result["note_reference"] = "The dataset rates its undistorted reference images at 84.4 to 91.9, median 88.5."

    (ROOT / "results/cid22_check.json").write_text(json.dumps(result, indent=1))

    print(f"{result['images']} distorted images from {result['sources']} sources")
    print("\nSpearman correlation with opinion scores (absolute value):")
    for label, v in result["spearman"].items():
        print(f"  {label} (n={v['n']}): " + ", ".join(f"{name} {v[name]:.3f}" for name in METRICS.values()))
    for avif_name, pair in result["pairs"].items():
        print(f"\nJPEG XL effort 7 against {avif_name}")
        print("  People: AVIF bits / JPEG XL bits at equal opinion score:")
        for t, v in pair["human_avif_over_jxl_bits"].items():
            if v["n"] >= 2:
                print(f"    score {t}: {v['geomean']:.2f} [{v['ci95'][0]:.2f}, {v['ci95'][1]:.2f}] n={v['n']}")
        print("  Metric's bit ratio / people's bit ratio (above 1: the metric makes AVIF look worse than people do):")
        for name, d in pair["metric_ratio_over_human_ratio"].items():
            for t, v in d.items():
                if v["n"] >= 2:
                    print(f"    {name:20s} {t}: {v['geomean']:.2f} [{v['ci95'][0]:.2f}, {v['ci95'][1]:.2f}] n={v['n']}")
    print("\nOpinion score of images whose ssimulacra2 is within 1 point of this study's SDR levels:")
    for q, v in result["opinion_score_at_our_levels"].items():
        print(f"  q{q}: ssimulacra2 {v['ssim2_target']:.1f}, {v['images_within_1_point']} images, "
              f"median opinion score {v['mcos_median']}")


if __name__ == "__main__":
    main()
