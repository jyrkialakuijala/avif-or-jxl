#!/usr/bin/env python3
"""Analysis of the SDR sweep (results/rd_sdr.jsonl) for docs/sdr.md.

Same method as analyze.py: quality tiers from libjpeg-turbo 4:4:4 (median metric over the
corpus at -quality Q), per-image bits to reach each tier on the curve's monotone envelope,
geometric mean of per-image ratios with a bootstrap 95% interval. Also by kind of content
(photographs against text and graphics) and against the JPEG encoders.

  scripts/analyze_sdr.py [--set sdr|small]
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import analyze  # noqa: E402
from bench.rng import Rng  # noqa: E402

TIERS = [70, 75, 80, 85, 90, 95, 98]
PAIRS = [
    ("default speed (cjxl e7 vs avifenc s6)", "jxl-e7", "avif-s6"),
    ("fast (cjxl e5 vs avifenc s8)", "jxl-e5", "avif-s8"),
    ("slow (cjxl e9 vs avifenc s4)", "jxl-e9", "avif-s4"),
    ("AVIF 4:2:0, as most sites serve it (cjxl e7 vs avifenc s6 -y 420)", "jxl-e7", "avif-s6-420"),
    ("AVIF 10-bit (cjxl e7 vs avifenc s6 -d 10)", "jxl-e7", "avif-s6-10bit"),
    ("JPEG, libjpeg-turbo 4:2:0 (cjxl e7 vs cjpeg)", "jxl-e7", "jpeg-turbo-420"),
    ("JPEG, jpegli 4:4:4 (cjxl e7 vs cjpegli)", "jxl-e7", "jpegli-444"),
]
SETS = {"sdr": ("results/rd_sdr.jsonl", "results/sdr_summary.json", "docs/sdr.md"),
        "small": ("results/rd_small.jsonl", "results/small_summary.json", None)}
SEED = 20261214


def category_of(images):
    man = json.loads((ROOT / "corpus/sdr-photo/manifest.json").read_text())
    out = {}
    for i in images:
        base = i.rsplit("_", 1)[0] if i not in man else i
        c = man.get(base, {}).get("category", "photo")
        out[i] = "photo" if c.startswith("photo") or c.startswith("noise") else "text and graphics"
    return out


def table(comps, metric, pairs, tiers):
    lines = ["| comparison | " + " | ".join(f"q{t}" for t in tiers) + " |",
             "|---|" + "---|" * len(tiers)]
    for label, cj, co in pairs:
        cells = []
        for t in tiers:
            c = next((c for c in comps if c["jxl"] == cj and c["avif"] == co and c["metric"] == metric
                      and c["tier"] == t), None)
            if not c or not c["n"]:
                cells.append("–")
                continue
            lo, hi = c["ci95"]
            note = ""
            if c["only_jxl_reaches"] or c["only_avif_reaches"]:
                note = f" (n={c['n']})"
            cells.append(f"{c['avif_over_jxl_geomean']:.2f} [{lo:.2f}–{hi:.2f}]{note}")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def fill(doc, key, text):
    p = ROOT / doc
    if not p.exists():
        return
    s = p.read_text()
    a, b = f"<!-- BEGIN {key} -->", f"<!-- END {key} -->"
    if a in s:
        s = s[:s.index(a) + len(a)] + "\n" + text + "\n" + s[s.index(b):]
        p.write_text(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="sdr", choices=SETS)
    a = ap.parse_args()
    rd_path, out_path, doc = SETS[a.set]
    rd = [json.loads(l) for l in open(ROOT / rd_path)]
    analyze.TIERS = TIERS
    analyze.PAIRS = PAIRS
    groups = {"all": None}
    if a.set == "small":
        groups = {f"{s} px": s for s in sorted({r["side"] for r in rd})}
    summary = {}
    for gname, side in groups.items():
        rows = rd if side is None else [r for r in rd if r["side"] == side]
        anchor = [r for r in rows if r["config"] == "jpeg-turbo-444"]
        curves = defaultdict(list)
        for r in rows:
            if r["config"] != "jpeg-turbo-444":
                curves[(r["image"], r["config"])].append(r)
        images = sorted({r["image"] for r in rows})
        configs = sorted({c for _, c in curves})
        targets, anchor_tab, qset, comps = analyze.tier_analysis(anchor, curves, images, configs, Rng(SEED))
        summary[gname] = dict(targets=targets, anchor=anchor_tab, q_settings=qset,
                              comparisons=[{k: v for k, v in c.items() if k != "per_image"} for c in comps])
        print(f"\n## {gname}: {len(images)} images; targets {json.dumps({m: {t: round(v, 3) for t, v in targets[m].items()} for m in targets})}")
        for m in analyze.METRICS:
            print(f"\n### {analyze.METRICS[m]}: bits of the other format ÷ bits of cjxl e7 (or the stated JPEG XL setting)\n")
            print(table(comps, m, PAIRS, TIERS))
            if doc and gname == "all":
                fill(doc, f"ratios-{m}", table(comps, m, PAIRS, TIERS))
        if a.set == "sdr":
            cat = category_of(images)
            by = {}
            for kind in ("photo", "text and graphics"):
                sub = [i for i in images if cat[i] == kind]
                sc = {k: v for k, v in curves.items() if k[0] in sub}
                _, _, _, c2 = analyze.tier_analysis(anchor, sc, sub, configs, Rng(SEED + 1))
                by[kind] = c2
                summary[f"{gname}|{kind}"] = dict(n=len(sub), comparisons=[{k: v for k, v in c.items() if k != "per_image"} for c in c2])
            md = []
            for m in analyze.METRICS:
                md.append(f"**{analyze.METRICS[m]}**\n")
                md.append("| content | images | " + " | ".join(f"q{t}" for t in TIERS) + " |")
                md.append("|---|---|" + "---|" * len(TIERS))
                for kind, c2 in by.items():
                    cells = []
                    for t in TIERS:
                        c = next((c for c in c2 if (c["jxl"], c["avif"], c["metric"], c["tier"]) == ("jxl-e7", "avif-s6", m, t)), None)
                        cells.append(f"{c['avif_over_jxl_geomean']:.2f} [{c['ci95'][0]:.2f}–{c['ci95'][1]:.2f}]" if c and c["n"] else "–")
                    md.append(f"| {kind} | {sum(1 for i in images if cat[i] == kind)} | " + " | ".join(cells) + " |")
                md.append("")
            print("\n" + "\n".join(md))
            if doc:
                fill(doc, "by-content", "\n".join(md))
                # the anchor itself: what libjpeg-turbo -quality Q means on this corpus
                at = ["| libjpeg-turbo 4:4:4 -quality | bits/pixel (median) | butteraugli 3-norm | ssimulacra2 |",
                      "|---|---|---|---|"]
                for r in anchor_tab:
                    if r["q"] in TIERS:
                        at.append(f"| {r['q']:g} | {r['bpp']:.2f} | {r['ba_p3']:.3f} | {r['ssim2']:.1f} |")
                fill(doc, "anchor", "\n".join(at))
                qs = ["| setting | " + " | ".join(f"q{t}" for t in TIERS) + " |", "|---|" + "---|" * len(TIERS)]
                for c in ("jxl-e7", "avif-s6", "avif-s6-420"):
                    qs.append(f"| {c} | " + " | ".join(
                        (f"{qset['ba_p3'][t][c]['median_q']:.0f}" if qset['ba_p3'][t][c]['median_q'] is not None else "–")
                        for t in TIERS) + " |")
                fill(doc, "qsettings", "\n".join(qs))
    (ROOT / out_path).write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
