#!/usr/bin/env python3
"""Lower-quality tiers (libjpeg-turbo q70/75/80) for docs/low-quality.md.

Same method as analyze.py (per-image interpolation, bootstrap CIs, Holm), just with the
tiers below the main report's 85..98 range. Writes results/lowq_summary.json.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import analyze  # noqa: E402
from bench.rng import Rng  # noqa: E402

LOW_TIERS = [70, 75, 80]


def main():
    rd = [json.loads(l) for l in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines()]
    anchor = [json.loads(l) for l in (ROOT / "results/jpeg_anchor.jsonl").read_text().splitlines()]
    curves = defaultdict(list)
    for r in rd:
        curves[(r["image"], r["config"])].append(r)
    images = sorted({r["image"] for r in rd})
    configs = sorted({r["config"] for r in rd})
    analyze.TIERS = LOW_TIERS
    targets, anchor_tab, qset, comps = analyze.tier_analysis(anchor, curves, images, configs,
                                                             Rng(analyze.SEED + 100))
    for c in comps:
        c.pop("per_image")
    out = {"tiers": LOW_TIERS, "targets": targets, "anchor": anchor_tab, "q_settings": qset,
           "comparisons": comps}
    (ROOT / "results/lowq_summary.json").write_text(json.dumps(out, indent=1))
    print("targets", {m: {t: round(v, 3) for t, v in targets[m].items()} for m in targets})
    for c in comps:
        lo, hi = c["ci95"]
        print(f"{c['avif']:18s} {c['metric']:5s} q{c['tier']}: {c['avif_over_jxl_geomean']:.2f} "
              f"[{lo:.2f},{hi:.2f}] n={c['n']} onlyJ={c['only_jxl_reaches']} "
              f"onlyA={c['only_avif_reaches']} none={c['neither_reaches']} "
              f"jxl<{c['jxl_smaller']} avif<{c['avif_smaller']} pHolm={c.get('t_p_holm_primary', '')}")
    for m in targets:
        print(m, json.dumps({t: {c: v["median_q"] for c, v in qset[m][t].items()} for t in LOW_TIERS}))
    cost = cost_table(curves, images, targets)
    out["cost"] = cost
    (ROOT / "results/lowq_summary.json").write_text(json.dumps(out, indent=1))
    write_doc_tables(out)


COST_CONFIGS = ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4"]
LABEL = {"jxl-e5": "cjxl e5", "jxl-e7": "cjxl e7", "jxl-e9": "cjxl e9", "avif-s8": "avifenc s8",
         "avif-s6": "avifenc s6", "avif-s4": "avifenc s4", "avif-s6-420": "avifenc s6 4:2:0",
         "avif-s6-12bit": "avifenc s6 12-bit", "avif-s6-12bit-420": "avifenc s6 12-bit 4:2:0",
         "avif-s6-8bit": "avifenc s6 8-bit", "avif-s6-8bit-420": "avifenc s6 8-bit 4:2:0",
         "avif-s6-tssim2": "avifenc s6 tune=ssimulacra2"}
REF = "jxl-e7"


def cost_table(curves, images, targets):
    """Per config and tier: size relative to cjxl e7 (paired geomean over images both reach),
    and median single-thread encode CPU at the setting that reaches the tier. The CPU numbers
    come from the RD sweep, which ran under full machine load: compare them with each other,
    not with the dedicated timing study."""
    import numpy as np
    out = {m: {} for m in targets}
    for m in targets:
        for t in LOW_TIERS:
            tgt = targets[m][t]
            ref = {i: analyze.value_at(curves[(i, REF)], m, tgt) for i in images}
            row = {}
            for c in COST_CONFIGS:
                ratios, cpu = [], []
                for i in images:
                    b = analyze.value_at(curves[(i, c)], m, tgt)
                    q = analyze.value_at(curves[(i, c)], m, tgt, key="q", log=False)
                    if b is None or ref[i] is None:
                        continue
                    ratios.append(b / ref[i])
                    near = min(curves[(i, c)], key=lambda r: abs(r["q"] - q))
                    cpu.append(near["enc_cpu"])
                row[c] = {"size_vs_e7": analyze.geomean(ratios), "n": len(ratios),
                          "enc_cpu_median": float(np.median(cpu)) if cpu else None}
            out[m][t] = row
    return out


def _cell(c):
    lo, hi = c["ci95"]
    s = f"{c['avif_over_jxl_geomean']:.2f} [{lo:.2f}–{hi:.2f}]"
    if c["n"] < 24:
        s += f" (n={c['n']})"
    return s


def write_doc_tables(out):
    doc = ROOT / "docs/low-quality.md"
    if not doc.exists():
        return
    names = {"ba_p3": "butteraugli 3-norm", "ssim2": "ssimulacra2"}
    L = []
    for m in ("ba_p3", "ssim2"):
        L.append(f"**{names[m]}**: AVIF bytes ÷ JPEG XL bytes for the same quality "
                 "(geometric mean over images, 95% bootstrap CI; < 1 means AVIF is smaller)\n")
        L.append("| comparison | q70 | q75 | q80 |")
        L.append("|---|---|---|---|")
        seen = []
        for c in out["comparisons"]:
            if c["metric"] == m and (c["jxl"], c["avif"]) not in seen:
                seen.append((c["jxl"], c["avif"]))
        for cj, ca in seen:
            cells = {c["tier"]: c for c in out["comparisons"]
                     if c["metric"] == m and c["jxl"] == cj and c["avif"] == ca}
            L.append(f"| {LABEL.get(ca, ca)} vs {LABEL.get(cj, cj)} | "
                     + " | ".join(_cell(cells[t]) for t in LOW_TIERS) + " |")
        L.append("")
    L.append("**Cost view** (butteraugli tiers): size relative to cjxl e7 on the same images, and "
             "median single-thread encode CPU time per 2048×1024 image\n")
    L.append("| encoder | q70 size | q75 size | q80 size | encode CPU (q75) |")
    L.append("|---|---|---|---|---|")
    for c in COST_CONFIGS:
        r = [out["cost"]["ba_p3"][t][c] for t in LOW_TIERS]
        L.append(f"| {LABEL[c]} | " + " | ".join(f"{x['size_vs_e7']:.2f}" for x in r)
                 + f" | {r[1]['enc_cpu_median']:.2f} s |")
    L.append("")
    text = doc.read_text()
    a, b = "<!-- BEGIN generated tables -->", "<!-- END generated tables -->"
    pre, rest = text.split(a)
    _, post = rest.split(b)
    doc.write_text(pre + a + "\n" + "\n".join(L) + "\n" + b + post)


if __name__ == "__main__":
    main()
