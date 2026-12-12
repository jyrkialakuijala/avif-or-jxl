#!/usr/bin/env python3
"""Turns the raw sweeps into the numbers the report is built from (results/summary.json).

Quality tiers: "quality Q" = the median butteraugli 3-norm / ssimulacra2 that libjpeg-turbo
4:4:4 -quality Q reaches on the corpus (results/jpeg_anchor.jsonl). For every image and
encoder config, the rate-distortion curve is interpolated (log bpp, on its monotone upper
envelope) to find the bits needed to reach each tier's target. Comparisons are per image,
summarized as a geometric mean of bpp ratios with a bootstrap 95% CI over images.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.rng import Rng  # noqa: E402

TIERS = [85, 90, 95, 98]
METRICS = {"ba_p3": "butteraugli 3-norm", "ssim2": "ssimulacra2"}
# (label, jxl config, avif config)
PAIRS = [
    ("default speed (cjxl e7 vs avifenc s6)", "jxl-e7", "avif-s6"),
    ("fast (cjxl e5 vs avifenc s8)", "jxl-e5", "avif-s8"),
    ("slow (cjxl e9 vs avifenc s4)", "jxl-e9", "avif-s4"),
    ("AVIF 12-bit (cjxl e7 vs avifenc s6 -d 12)", "jxl-e7", "avif-s6-12bit"),
    ("AVIF tune=ssimulacra2 (cjxl e7 vs avifenc s6)", "jxl-e7", "avif-s6-tssim2"),
    ("AVIF 8-bit 4:4:4 (cjxl e7 vs avifenc s6 -d 8)", "jxl-e7", "avif-s6-8bit"),
    ("AVIF 8-bit 4:2:0 (cjxl e7 vs avifenc s6 -d 8 -y 420)", "jxl-e7", "avif-s6-8bit-420"),
    ("AVIF 10-bit 4:2:0 (cjxl e7 vs avifenc s6 -y 420)", "jxl-e7", "avif-s6-420"),
    ("AVIF 12-bit 4:2:0 (cjxl e7 vs avifenc s6 -d 12 -y 420)", "jxl-e7", "avif-s6-12bit-420"),
]
BOOTSTRAP = 4000
# Primary anchor: libjpeg-turbo (results/jpeg_anchor.jsonl). Alternatives, for sensitivity.
ALT_ANCHORS = [("jpegli", "results/jpegli_anchor.jsonl"), ("webp", "results/webp_anchor.jsonl")]
SEED = 20261212


def goodness(metric, value):
    """Larger is better for both metrics."""
    return -value if metric == "ba_p3" else value


def envelope(rows, metric, key):
    """Monotone upper envelope of (key, goodness) sorted by key."""
    pts = sorted((r[key], goodness(metric, r[metric])) for r in rows)
    env = []
    for x, g in pts:
        if not env or g > env[-1][1]:
            env.append((x, g))
    return env


def value_at(rows, metric, target, key="bpp", log=True):
    """Interpolated `key` (bpp or q) at which the curve first reaches `target` metric.
    None if the config never reaches it within the sweep."""
    env = envelope(rows, metric, key)
    g_t = goodness(metric, target)
    if g_t <= env[0][1]:
        return env[0][0] if g_t == env[0][1] else None  # below sweep range: not expected
    for (x0, g0), (x1, g1) in zip(env, env[1:]):
        if g1 >= g_t:
            f = (g_t - g0) / (g1 - g0)
            if log:
                return math.exp(math.log(x0) + f * (math.log(x1) - math.log(x0)))
            return x0 + f * (x1 - x0)
    return None


def geomean(xs):
    return float(math.exp(np.mean(np.log(xs)))) if len(xs) else float("nan")


def bootstrap_ci(ratios, rng):
    n = len(ratios)
    if n < 2:
        return [float("nan"), float("nan")]
    logs = np.log(ratios)
    means = np.empty(BOOTSTRAP)
    for b in range(BOOTSTRAP):
        idx = [rng.below(n) for _ in range(n)]
        means[b] = logs[idx].mean()
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [float(math.exp(lo)), float(math.exp(hi))]


def paired_stats(ratios, jxl_bpp, rng):
    """Tests on per-image log ratios (paired by image). TOST = two one-sided t-tests for
    equivalence within +-margin in bytes."""
    from scipy import stats
    l = np.log(ratios)
    n = len(l)
    out = {"median_ratio": float(np.median(ratios))}
    if n < 3:
        return out
    t = stats.ttest_1samp(l, 0.0)
    out["t_p"] = float(t.pvalue)
    out["wilcoxon_p"] = float(stats.wilcoxon(l).pvalue)
    k = int((l > 0).sum())
    out["sign_p"] = float(stats.binomtest(k, int((l != 0).sum()), 0.5).pvalue)
    se = l.std(ddof=1) / math.sqrt(n)
    for m in (0.05, 0.10):
        lo, hi = math.log(1 / (1 + m)), math.log(1 + m)
        p_lo = 1 - stats.t.cdf((l.mean() - lo) / se, n - 1)
        p_hi = stats.t.cdf((l.mean() - hi) / se, n - 1)
        out[f"tost{int(m*100)}_p"] = float(max(p_lo, p_hi))
    rho = stats.spearmanr(l, np.log(jxl_bpp))
    out["spearman_logratio_logbpp"] = [float(rho.statistic), float(rho.pvalue)]
    return out


def total_ci(avif, jxl, rng):
    n = len(avif)
    if n < 2:
        return [float("nan"), float("nan")]
    a, j = np.array(avif), np.array(jxl)
    vals = np.empty(BOOTSTRAP)
    for b in range(BOOTSTRAP):
        idx = [rng.below(n) for _ in range(n)]
        vals[b] = a[idx].sum() / j[idx].sum()
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def tier_analysis(anchor, curves, images, configs, rng):
    """Targets from one anchor's rows, bits needed per image/config, and all pairwise comparisons."""
    # ---- tier targets from the anchor ----
    targets = {m: {} for m in METRICS}
    anchor_tab = []
    for q in sorted({a["q"] for a in anchor}):
        rs = [a for a in anchor if a["q"] == q]
        row = {"q": q, "bpp": float(np.median([a["bpp"] for a in rs]))}
        for m in METRICS:
            row[m] = float(np.median([a[m] for a in rs]))
            if q in TIERS:
                targets[m][q] = row[m]
        anchor_tab.append(row)

    # ---- bits needed per image/config/tier/metric, and the q setting that gets there ----
    need = {m: {t: {c: {} for c in configs} for t in TIERS} for m in METRICS}
    qset = {m: {t: {} for t in TIERS} for m in METRICS}
    for m in METRICS:
        for t in TIERS:
            for c in configs:
                qs = []
                for img in images:
                    rows = curves.get((img, c))
                    if not rows:
                        continue
                    need[m][t][c][img] = value_at(rows, m, targets[m][t])
                    q = value_at(rows, m, targets[m][t], key="q", log=False)
                    if q is not None:
                        qs.append(q)
                qset[m][t][c] = {"median_q": float(np.median(qs)) if qs else None,
                                 "reached": len(qs), "of": len(images)}

    # ---- pairwise comparisons ----
    comparisons = []
    for label, cj, ca in PAIRS:
        if cj not in configs or ca not in configs:
            continue
        for m in METRICS:
            for t in TIERS:
                ratios, per_image = [], {}
                jxl_only = avif_only = neither = 0
                for img in images:
                    bj, ba = need[m][t][cj].get(img), need[m][t][ca].get(img)
                    per_image[img] = {"jxl_bpp": bj, "avif_bpp": ba}
                    if bj is not None and ba is not None:
                        ratios.append(ba / bj)
                    elif bj is not None:
                        jxl_only += 1
                    elif ba is not None:
                        avif_only += 1
                    else:
                        neither += 1
                both = [i for i in images if per_image[i]["jxl_bpp"] and per_image[i]["avif_bpp"]]
                extra = paired_stats(np.array(ratios), np.array([per_image[i]["jxl_bpp"] for i in both]), rng)
                extra["total_ci95"] = total_ci([per_image[i]["avif_bpp"] for i in both],
                                               [per_image[i]["jxl_bpp"] for i in both], rng)
                # Images where only JXL reaches the target are dropped from the ratio, so the AVIF
                # penalty is then a lower bound.
                extra["avif_penalty_is_lower_bound"] = jxl_only > 0
                comparisons.append({
                    "pair": label, "jxl": cj, "avif": ca, "metric": m, "tier": t,
                    "target": targets[m][t], "n": len(ratios),
                    "avif_over_jxl_geomean": geomean(ratios),
                    "ci95": bootstrap_ci(np.array(ratios), rng),
                    "jxl_smaller": int(sum(r > 1 for r in ratios)),
                    "avif_smaller": int(sum(r < 1 for r in ratios)),
                    "worst_for_jxl": float(min(ratios)) if ratios else None,
                    "worst_for_avif": float(max(ratios)) if ratios else None,
                    "only_jxl_reaches": jxl_only, "only_avif_reaches": avif_only, "neither_reaches": neither,
                    # Storage view: total bytes over the images both reach (big images dominate).
                    "avif_over_jxl_total": (sum(per_image[i]["avif_bpp"] for i in both)
                                            / sum(per_image[i]["jxl_bpp"] for i in both)) if both else None,
                    "jxl_geomean_bpp": geomean([per_image[i]["jxl_bpp"] for i in both]),
                    "avif_geomean_bpp": geomean([per_image[i]["avif_bpp"] for i in both]),
                    "per_image": per_image,
                    **extra,
                })
    # Multiplicity: Holm over every reported test, and over the primary family
    # (default speeds, both metrics, four tiers) declared in the report.
    ps = [c.get("t_p", 1.0) for c in comparisons]
    for c, a in zip(comparisons, holm(ps)):
        c["t_p_holm_all"] = a
    prim = [c for c in comparisons if (c["jxl"], c["avif"]) == ("jxl-e7", "avif-s6")]
    for c, a in zip(prim, holm([c.get("t_p", 1.0) for c in prim])):
        c["t_p_holm_primary"] = a

    return targets, anchor_tab, qset, comparisons


def main():
    rd = [json.loads(l) for l in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines()]
    anchor = [json.loads(l) for l in (ROOT / "results/jpeg_anchor.jsonl").read_text().splitlines()]
    curves = defaultdict(list)
    for r in rd:
        curves[(r["image"], r["config"])].append(r)
    images = sorted({r["image"] for r in rd})
    configs = sorted({r["config"] for r in rd})
    rng = Rng(SEED)

    targets, anchor_tab, qset, comparisons = tier_analysis(anchor, curves, images, configs, rng)

    # ---- anchor sensitivity: the same analysis with other "quality Q" definitions ----
    sensitivity = {}
    for k, (name, path) in enumerate(ALT_ANCHORS, start=1):
        f = ROOT / path
        if not f.exists():
            continue
        alt = [json.loads(l) for l in f.read_text().splitlines()]
        t2, tab2, q2, c2 = tier_analysis(alt, curves, images, configs, Rng(SEED + k))
        sensitivity[name] = {"targets": t2, "anchor": tab2, "q_settings": q2, "comparisons": c2}

    # ---- aggregate RD curves: geomean bpp over images to reach each metric level ----
    levels = {"ssim2": list(np.round(np.arange(70, 93.01, 0.5), 2)),
              "ba_p3": list(np.round(np.arange(0.30, 1.6001, 0.025), 3))}
    agg = {m: {} for m in METRICS}
    for m in METRICS:
        for c in configs:
            pts = []
            for lv in levels[m]:
                bs = [value_at(curves[(i, c)], m, lv) for i in images if (i, c) in curves]
                if bs and all(b is not None for b in bs):
                    pts.append([float(lv), geomean(bs)])
            agg[m][c] = pts

    # ---- nominal settings: what you get when you type -q Q ----
    nominal = []
    for c in configs:
        for q in TIERS:
            rs = [r for r in rd if r["config"] == c and r["q"] == q]
            if not rs:
                continue
            nominal.append({"config": c, "q": q, "n": len(rs),
                            "bpp": float(np.median([r["bpp"] for r in rs])),
                            "ssim2": float(np.median([r["ssim2"] for r in rs])),
                            "ba_p3": float(np.median([r["ba_p3"] for r in rs])),
                            "ssim2_p10": float(np.percentile([r["ssim2"] for r in rs], 10)),
                            "ba_p3_p90": float(np.percentile([r["ba_p3"] for r in rs], 90))})

    # ---- best quality each config can reach at all (ceiling) ----
    ceiling = {}
    for c in configs:
        best = [max(curves[(i, c)], key=lambda r: r["q"]) for i in images if (i, c) in curves]
        ceiling[c] = {"q": best[0]["q"],
                      "ba_p3_median": float(np.median([r["ba_p3"] for r in best])),
                      "ssim2_median": float(np.median([r["ssim2"] for r in best])),
                      "bpp_median": float(np.median([r["bpp"] for r in best]))}

    summary = {"tiers": TIERS, "targets": targets, "anchor": anchor_tab, "images": images,
               "configs": configs, "q_settings": qset, "comparisons": comparisons,
               "aggregate_rd": agg, "nominal": nominal, "ceiling": ceiling,
               "anchor_sensitivity": sensitivity,
               "bootstrap": {"resamples": BOOTSTRAP, "seed": SEED, "rng": "xoshiro256** / splitmix64"}}
    (ROOT / "results/summary.json").write_text(json.dumps(summary, indent=1))

    # ---- console digest ----
    print("tier targets:", {m: {t: round(v, 3) for t, v in targets[m].items()} for m in METRICS})
    for comp in comparisons:
        lo, hi = comp["ci95"]
        print(f"{comp['pair'][:34]:34s} {comp['metric']:5s} q{comp['tier']}: AVIF/JXL bpp "
              f"{comp['avif_over_jxl_geomean']:.3f} [{lo:.3f},{hi:.3f}] n={comp['n']} "
              f"jxl<{comp['jxl_smaller']} avif<{comp['avif_smaller']} "
              f"onlyJ={comp['only_jxl_reaches']} onlyA={comp['only_avif_reaches']} none={comp['neither_reaches']}")
    print("q settings (butteraugli):", json.dumps({t: {c: v["median_q"] for c, v in qset["ba_p3"][t].items()} for t in TIERS}))
    print("q settings (ssimulacra2):", json.dumps({t: {c: v["median_q"] for c, v in qset["ssim2"][t].items()} for t in TIERS}))


if __name__ == "__main__":
    main()
