#!/usr/bin/env python3
"""Archiving view: the worst error anywhere in the image (butteraugli max-norm).

The main report matches quality with butteraugli 3-norm and ssimulacra2, which average the
error over the image. For archiving, the question is rather whether any part of the image
is visibly changed, which is what butteraugli's max-norm measures (the largest local error).
Around 1.0 is conventionally taken as the threshold of a visible difference.

From the existing sweep (results/rd_hdr.jsonl), per encoder setting:
- the best (lowest) max-norm it reaches within the sweep, per image;
- the bits needed to reach fixed max-norm targets, per image, and the AVIF/JPEG XL ratio
  with a bootstrap CI over the images both reach.

Writes results/archive_summary.json and the tables in docs/archiving.md.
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

TARGETS = [1.5, 1.2, 1.0, 0.8, 0.6, 0.4, 0.3, 0.2]
CONFIGS = [("jxl-e5", "cjxl e5"), ("jxl-e7", "cjxl e7"), ("jxl-e9", "cjxl e9"),
           ("avif-s8", "avifenc s8"), ("avif-s6", "avifenc s6"), ("avif-s4", "avifenc s4"),
           ("avif-s6-12bit", "avifenc s6 12-bit"), ("avif-s6-tssim2", "avifenc s6 tune=ssimulacra2"),
           ("avif-s6-420", "avifenc s6 4:2:0"), ("avif-s6-8bit", "avifenc s6 8-bit")]
PAIRS = [("jxl-e7", "avif-s6", "default: cjxl e7 vs avifenc s6"), ("jxl-e5", "avif-s8", "fast: cjxl e5 vs avifenc s8"),
         ("jxl-e9", "avif-s4", "slow: cjxl e9 vs avifenc s4"), ("jxl-e7", "avif-s6-12bit", "cjxl e7 vs avifenc s6 12-bit")]
SEED = 20261215


def bits_at(rows, target):
    """Interpolated bpp at which the max-norm first falls to `target` (lower is better);
    None if never within the sweep."""
    pts = sorted((r["bpp"], -r["ba_max"]) for r in rows)
    env = []
    for x, g in pts:
        if not env or g > env[-1][1]:
            env.append((x, g))
    g_t = -target
    if g_t <= env[0][1]:
        return env[0][0]
    for (x0, g0), (x1, g1) in zip(env, env[1:]):
        if g1 >= g_t:
            f = (g_t - g0) / (g1 - g0)
            return math.exp(math.log(x0) + f * (math.log(x1) - math.log(x0)))
    return None


def main():
    rd = [json.loads(l) for l in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines()]
    extra_path = ROOT / "results/archive.jsonl"
    extra = [json.loads(l) for l in extra_path.read_text().splitlines()] if extra_path.exists() else []
    lossless = [r for r in extra if r.get("lossless")]
    curves = defaultdict(list)
    for r in rd + [r for r in extra if not r.get("lossless")]:
        curves[(r["image"], r["config"])].append(r)
    images = sorted({r["image"] for r in rd})
    rng = Rng(SEED)

    ceiling = {}
    for c, _ in CONFIGS:
        best = [min(curves[(i, c)], key=lambda r: r["ba_max"]) for i in images]
        v = [b["ba_max"] for b in best]
        ceiling[c] = {"median": float(np.median(v)), "worst": float(max(v)), "best": float(min(v)),
                      "bpp_median": float(np.median([b["bpp"] for b in best])),
                      "reach": {str(t): int(sum(x <= t for x in v)) for t in TARGETS}}

    need = {c: {t: {i: bits_at(curves[(i, c)], t) for i in images} for t in TARGETS} for c, _ in CONFIGS}
    comps = []
    for j, a, label in PAIRS:
        for t in TARGETS:
            both = [i for i in images if need[j][t][i] and need[a][t][i]]
            ratios = np.array([need[a][t][i] / need[j][t][i] for i in both])
            comps.append({"pair": label, "jxl": j, "avif": a, "target": t, "n": len(both),
                          "only_jxl": sum(1 for i in images if need[j][t][i] and not need[a][t][i]),
                          "only_avif": sum(1 for i in images if need[a][t][i] and not need[j][t][i]),
                          "ratio": analyze.geomean(ratios) if len(both) else None,
                          "ci95": analyze.bootstrap_ci(ratios, rng) if len(both) > 2 else None,
                          "jxl_bpp": analyze.geomean([need[j][t][i] for i in both]) if both else None})
    ll = {}
    for c in ("jxl-e7", "jxl-e7-lossless-12bit", "avif-s6-12bit-lossless", "jxl-e7-lossless-10bit", "avif-s6-lossless"):
        rs = {r["image"]: r for r in lossless if r["config"] == c}
        if len(rs) == len(images):
            ll[c] = {"bpp_median": float(np.median([r["bpp"] for r in rs.values()])),
                     "ba_max_median": float(np.median([r["ba_max"] for r in rs.values()])),
                     "ba_max_worst": float(max(r["ba_max"] for r in rs.values())),
                     "per_image_bpp": {i: rs[i]["bpp"] for i in images}}
    # each lossless mode against JPEG XL lossless of the same precision
    same = {"jxl-e7": "jxl-e7", "jxl-e7-lossless-12bit": "jxl-e7-lossless-12bit", "avif-s6-12bit-lossless": "jxl-e7-lossless-12bit",
            "jxl-e7-lossless-10bit": "jxl-e7-lossless-10bit", "avif-s6-lossless": "jxl-e7-lossless-10bit"}
    for c in ll:
        ref = same[c]
        if ref in ll:
            ll[c]["bpp_vs_jxl"] = analyze.geomean([ll[c]["per_image_bpp"][i] / ll[ref]["per_image_bpp"][i]
                                                   for i in images])
    out = {"targets": TARGETS, "ceiling": ceiling, "comparisons": comps, "lossless": ll}
    (ROOT / "results/archive_summary.json").write_text(json.dumps(out, indent=1))

    L = ["| encoder setting | best max-norm, median | worst image | bits/pixel there, median | "
         + " | ".join(f"images ≤ {t}" for t in TARGETS) + " |", "|---|---|---|---|" + "---|" * len(TARGETS)]
    for c, name in CONFIGS:
        x = ceiling[c]
        L.append(f"| {name} | {x['median']:.2f} | {x['worst']:.2f} | {x['bpp_median']:.2f} | "
                 + " | ".join(f"{x['reach'][str(t)]}/24" for t in TARGETS) + " |")
    ceil_tab = "\n".join(L) + "\n"
    L = ["| comparison | " + " | ".join(f"max-norm ≤ {t}" for t in TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
    for j, a, label in PAIRS:
        cells = []
        for t in TARGETS:
            c = next(x for x in comps if x["jxl"] == j and x["avif"] == a and x["target"] == t)
            if not c["n"]:
                cells.append(f"– (JPEG XL only: {c['only_jxl']})")
                continue
            s = f"{c['ratio']:.2f}"
            if c["ci95"]:
                s += f" [{c['ci95'][0]:.2f}–{c['ci95'][1]:.2f}]"
            notes = []
            if c["n"] < 24:
                notes.append(f"n={c['n']}")
            if c["only_jxl"]:
                notes.append(f"{c['only_jxl']} only JPEG XL reaches")
            if c["only_avif"]:
                notes.append(f"{c['only_avif']} only AVIF reaches")
            cells.append(s + (f" ({'; '.join(notes)})" if notes else ""))
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    ratio_tab = "\n".join(L) + "\n"

    names = {"jxl-e7": "cjxl -q 100 (lossless, exact 16-bit)",
             "jxl-e7-lossless-12bit": "cjxl -d 0 of the source rounded to 12 bits",
             "jxl-e7-lossless-10bit": "cjxl -d 0 of the source rounded to 10 bits",
             "avif-s6-lossless": "avifenc -l -d 10 (lossless at 10 bits)",
             "avif-s6-12bit-lossless": "avifenc -l -d 12 (lossless at 12 bits)"}
    L = ["| lossless setting | bits/pixel, median | size vs JPEG XL lossless at the same precision | max-norm vs 16-bit source, median | worst image |",
         "|---|---|---|---|---|"]
    for c, x in ll.items():
        L.append(f"| {names[c]} | {x['bpp_median']:.2f} | {x.get('bpp_vs_jxl', float('nan')):.2f} | "
                 f"{x['ba_max_median']:.3f} | {x['ba_max_worst']:.3f} |")
    lossless_tab = "\n".join(L) + "\n" if ll else "_(not run yet)_\n"

    doc = ROOT / "docs/archiving.md"
    if doc.exists():
        text = doc.read_text()
        for k, body in (("ceiling", ceil_tab), ("ratios", ratio_tab), ("lossless", lossless_tab)):
            a, b = f"<!-- BEGIN {k} -->", f"<!-- END {k} -->"
            pre, rest = text.split(a)
            _, post = rest.split(b)
            text = pre + a + "\n" + body + b + post
        doc.write_text(text)
    print(ceil_tab)
    print(ratio_tab)


if __name__ == "__main__":
    main()
