#!/usr/bin/env python3
"""Two extra analyses for the paper (paper/paper.tex), from existing results, no new encodes.

1. Per-image quality targets. The main analysis pushes every image to one score per level, the
   corpus median of libjpeg-turbo's scores. Here each image is matched to its own libjpeg-turbo
   score at that quality setting, which is what "replace my JPEG at quality Q" means per image.
2. A site-clustered bootstrap interval for JPEG XL's total saving on the web JPEGs: files from
   one site are not independent, so whole sites are resampled.

Writes results/paper_extras.json.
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

PAIR = ("jxl-e7", "avif-s6")


def per_image_targets(rng):
    rd = [json.loads(l) for l in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines()]
    anchor = [json.loads(l) for l in (ROOT / "results/jpeg_anchor.jsonl").read_text().splitlines()]
    curves = defaultdict(list)
    for r in rd:
        if r["config"] in PAIR:
            curves[(r["image"], r["config"])].append(r)
    own = {(a["image"], a["q"]): a for a in anchor}
    images = sorted({a["image"] for a in anchor})
    out = []
    for metric in analyze.METRICS:
        for tier in analyze.TIERS:
            ratios, missing = [], 0
            for img in images:
                target = own[(img, tier)][metric]
                need = [analyze.value_at(curves[(img, c)], metric, target) for c in PAIR]
                if None in need:
                    missing += 1
                    continue
                ratios.append(need[1] / need[0])
            out.append({"metric": metric, "tier": tier, "n": len(ratios), "not_reached": missing,
                        "avif_over_jxl_geomean": analyze.geomean(ratios),
                        "ci95": analyze.bootstrap_ci(np.array(ratios), rng)})
    return out


def site_clustered_saving(rng):
    rows = [json.loads(l) for l in (ROOT / "results/jpeg_recompress.jsonl").read_text().splitlines()]
    web = [r for r in rows if r["set"] == "web" and r.get("jxl_e7_bytes")]
    by_site = defaultdict(lambda: [0, 0])
    for r in web:
        by_site[r["site"]][0] += r["jpeg_bytes"]
        by_site[r["site"]][1] += r["jxl_e7_bytes"]
    sites = sorted(by_site)
    jpeg = np.array([by_site[s][0] for s in sites], dtype=float)
    jxl = np.array([by_site[s][1] for s in sites], dtype=float)
    n = len(sites)
    savings = np.empty(analyze.BOOTSTRAP)
    for b in range(analyze.BOOTSTRAP):
        idx = [rng.below(n) for _ in range(n)]
        savings[b] = 1 - jxl[idx].sum() / jpeg[idx].sum()
    lo, hi = np.percentile(savings, [2.5, 97.5])
    per_site = 1 - jxl / jpeg
    largest = sorted(jpeg / jpeg.sum(), reverse=True)
    return {"files": len(web), "sites": n, "total_saving": float(1 - jxl.sum() / jpeg.sum()),
            "ci95_site_clustered": [float(lo), float(hi)],
            "per_site_saving_median": float(np.median(per_site)),
            "per_site_saving_min": float(per_site.min()), "per_site_saving_max": float(per_site.max()),
            "byte_share_of_largest_3_sites": float(sum(largest[:3]))}


def main():
    rng = Rng(analyze.SEED)
    result = {"per_image_targets": per_image_targets(rng), "web_jpeg_saving": site_clustered_saving(rng),
              "bootstrap": {"resamples": analyze.BOOTSTRAP, "seed": analyze.SEED,
                            "rng": "xoshiro256** / splitmix64"}}
    (ROOT / "results/paper_extras.json").write_text(json.dumps(result, indent=1))
    for r in result["per_image_targets"]:
        lo, hi = r["ci95"]
        print(f"per-image target {r['metric']:5s} q{r['tier']}: AVIF/JXL {r['avif_over_jxl_geomean']:.3f} "
              f"[{lo:.3f},{hi:.3f}] n={r['n']} not reached={r['not_reached']}")
    print(json.dumps(result["web_jpeg_saving"], indent=1))


if __name__ == "__main__":
    main()
