#!/usr/bin/env python3
"""Checklist items 3, 17 and 18 (docs/codec-benchmark-checklist.md) from the existing sweeps:

- 3, variability at a fixed setting: the spread of quality over images when every image is
  encoded with the same -q (the median of the per-image settings that reach the tier).
- 17, predictability of the quality setting: the per-image -q needed for a tier varies; an
  operator who wants 90% of images to reach the tier must use the 90th percentile of those
  settings for all images. "Margin cost" = the bits that setting spends, over the bits each
  image needed (geometric mean). 1.00 would be a perfectly predictable setting.
- 18, hitting a target file size: neither cjxl nor avifenc has a target-size mode, so a byte
  budget means searching -q. The number of encodes a bisection needs to land within 3% of a
  budget (the image's own bits for the tier), on the measured q->size curve; and how much
  the size varies between images at one setting (90th / 10th percentile of bpp).

  scripts/analyze_checklist.py [--set hdr|sdr]
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from analyze import METRICS, goodness, value_at  # noqa: E402

SETS = {
    "hdr": dict(rd="results/rd_hdr.jsonl", anchor="results/jpeg_anchor.jsonl", anchor_cfg=None,
                configs=["jxl-e7", "avif-s6", "jxl-e5", "avif-s8", "jxl-e9", "avif-s4"],
                q_range={"jxl": (20, 99.5), "avif": (50, 100)}),
    "sdr": dict(rd="results/rd_sdr.jsonl", anchor="results/rd_sdr.jsonl", anchor_cfg="jpeg-turbo-444",
                configs=["jxl-e7", "avif-s6", "avif-s6-420", "jxl-e5", "avif-s8", "jxl-e9", "avif-s4"],
                q_range={"jxl": (40, 99), "avif": (40, 100)}),
}
TIERS = [85, 90, 95, 98]
NAMES = {"jxl-e7": "cjxl e7", "avif-s6": "avifenc s6", "jxl-e5": "cjxl e5", "avif-s8": "avifenc s8",
         "jxl-e9": "cjxl e9", "avif-s4": "avifenc s4", "avif-s6-420": "avifenc s6 4:2:0"}


def interp(rows, q, key):
    """Value of `key` at setting q on one image's sweep (log-linear for bpp, linear otherwise)."""
    pts = sorted((r["q"], r[key]) for r in rows)
    qs = [p[0] for p in pts]
    if q <= qs[0]:
        return pts[0][1]
    if q >= qs[-1]:
        return pts[-1][1]
    i = int(np.searchsorted(qs, q))
    (q0, v0), (q1, v1) = pts[i - 1], pts[i]
    f = (q - q0) / (q1 - q0)
    if key == "bpp":
        return math.exp(math.log(v0) + f * (math.log(v1) - math.log(v0)))
    return v0 + f * (v1 - v0)


def bisect_encodes(rows, target, lo, hi, integer, tol=0.03, cap=20):
    """Encodes a bisection over -q needs to land within tol of target bpp (None if it cannot)."""
    n = 0
    while n < cap:
        q = (lo + hi) / 2
        if integer:
            q = math.floor(q + 0.5)
        n += 1
        b = interp(rows, q, "bpp")
        if abs(b / target - 1) <= tol:
            return n
        if b > target:
            hi = q
        else:
            lo = q
        if integer and hi - lo <= 1:
            return None
        if not integer and hi - lo < 1e-3:
            return None
    return None


def gm(x):
    return float(math.exp(np.mean(np.log(x)))) if len(x) else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="hdr", choices=SETS)
    a = ap.parse_args()
    S = SETS[a.set]
    rd = [json.loads(l) for l in open(ROOT / S["rd"])]
    anchor = [json.loads(l) for l in open(ROOT / S["anchor"])]
    if S["anchor_cfg"]:
        anchor = [r for r in anchor if r["config"] == S["anchor_cfg"]]
    targets = {m: {t: float(np.median([r[m] for r in anchor if r["q"] == t])) for t in TIERS} for m in METRICS}
    curves = defaultdict(list)
    for r in rd:
        curves[(r["image"], r["config"])].append(r)
    images = sorted({r["image"] for r in rd})
    configs = [c for c in S["configs"] if any((i, c) in curves for i in images)]

    out = {"targets": targets, "rows": []}
    for m in METRICS:
        for t in TIERS:
            for c in configs:
                codec = "jxl" if c.startswith("jxl") else "avif"
                integer = codec == "avif"
                need_q, need_b, imgs = [], [], []
                for i in images:
                    rows = curves.get((i, c))
                    if not rows:
                        continue
                    q = value_at(rows, m, targets[m][t], key="q", log=False)
                    b = value_at(rows, m, targets[m][t])
                    if q is not None and b is not None:
                        need_q.append(q); need_b.append(b); imgs.append(i)
                if len(imgs) < len(images) * 0.8:
                    continue
                qmed = float(np.median(need_q))
                q90 = float(np.percentile(need_q, 90))
                if integer:
                    qmed, q90 = round(qmed), math.ceil(q90)
                at_med = [interp(curves[(i, c)], qmed, m) for i in imgs]
                bpp_med = [interp(curves[(i, c)], qmed, "bpp") for i in imgs]
                cost = [interp(curves[(i, c)], q90, "bpp") / b for i, b in zip(imgs, need_b)]
                reach90 = np.mean([goodness(m, interp(curves[(i, c)], q90, m)) >= goodness(m, targets[m][t]) - 1e-9
                                   for i in imgs])
                lo, hi = S["q_range"][codec]
                enc = [bisect_encodes(curves[(i, c)], b, lo, hi, integer) for i, b in zip(imgs, need_b)]
                ok = [e for e in enc if e is not None]
                out["rows"].append(dict(
                    metric=m, tier=t, config=c, n=len(imgs),
                    q_needed_p10=float(np.percentile(need_q, 10)), q_needed_median=float(np.median(need_q)),
                    q_needed_p90=float(np.percentile(need_q, 90)),
                    fixed_q=qmed, metric_at_fixed_p10=float(np.percentile(at_med, 10)),
                    metric_at_fixed_p90=float(np.percentile(at_med, 90)),
                    bpp_spread_p90_over_p10=float(np.percentile(bpp_med, 90) / np.percentile(bpp_med, 10)),
                    margin_q=q90, margin_cost=gm(cost), margin_reached=float(reach90),
                    bisect_median=float(np.median(ok)) if ok else None, bisect_p90=float(np.percentile(ok, 90)) if ok else None,
                    bisect_fail=int(len(enc) - len(ok))))
    (ROOT / f"results/checklist_{a.set}.json").write_text(json.dumps(out, indent=1))

    for m in METRICS:
        print(f"\n### {METRICS[m]}, {a.set.upper()} corpus\n")
        print("| setting | tier | -q needed, 10th–90th pct | quality at one -q, 10th–90th pct | "
              "margin cost (90% reach) | size spread at one -q (p90/p10) | encodes to hit a size ±3%: median (fail) |")
        print("|---|---|---|---|---|---|---|")
        for r in out["rows"]:
            if r["metric"] != m:
                continue
            fmt = (lambda v: f"{v:.3f}") if m == "ba_p3" else (lambda v: f"{v:.1f}")
            print(f"| {NAMES.get(r['config'], r['config'])} | {r['tier']} | {r['q_needed_p10']:.1f}–{r['q_needed_p90']:.1f} | "
                  f"{fmt(r['metric_at_fixed_p10'])}–{fmt(r['metric_at_fixed_p90'])} | {r['margin_cost']:.2f} | "
                  f"{r['bpp_spread_p90_over_p10']:.1f} | {r['bisect_median']} ({r['bisect_fail']}) |")


if __name__ == "__main__":
    main()
