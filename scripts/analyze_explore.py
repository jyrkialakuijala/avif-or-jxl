#!/usr/bin/env python3
"""Analysis of the AVIF option exploration (scripts/explore_avif.py).

For every variant and image, the bits needed to reach the main study's q85..q98 targets are
interpolated exactly as in analyze.py. Each variant is compared with stock avifenc ("base")
image by image: geometric-mean bpp ratio with a bootstrap 95% CI, per metric and tier.
Also reported: the same ratio against cjxl -e 7 from the main sweep, and the median
encode-CPU ratio (rough: the sweep runs on a shared machine).

Writes results/avif_explore_summary.json and prints Markdown tables for the docs.

  scripts/analyze_explore.py [--split tune|holdout|all] [--family tune|flags|combo]
"""
import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import analyze  # noqa: E402
import explore_avif as ex  # noqa: E402
from bench.rng import Rng  # noqa: E402

TIERS = [85, 90, 95, 98]
METRICS = ["ba_p3", "ssim2"]
SEED = 20261213


def load(path):
    rows = defaultdict(list)
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        rows[(r["variant"], r["image"])].append(r)
    return rows


def summarize(variant, ref_curves, curves, images, targets, rng):
    out = {}
    for m in METRICS:
        for t in TIERS:
            tgt = targets[m][str(t)]
            ratios, miss_v, miss_r = [], 0, 0
            for im in images:
                rv = curves.get((variant, im))
                rr = ref_curves.get(im)
                if not rv or not rr:
                    continue
                bv = analyze.value_at(rv, m, tgt)
                br = analyze.value_at(rr, m, tgt)
                if bv is None:
                    miss_v += 1
                if br is None:
                    miss_r += 1
                if bv is not None and br is not None:
                    ratios.append(bv / br)
            out[f"{m}_{t}"] = {
                "ratio": analyze.geomean(ratios) if ratios else float("nan"),
                "ci95": analyze.bootstrap_ci(ratios, rng) if len(ratios) > 2 else [float("nan")] * 2,
                "n": len(ratios), "miss": miss_v, "ref_miss": miss_r,
                "better": sum(r < 1 for r in ratios),
            }
        logs = [math.log(out[f"{m}_{t}"]["ratio"]) for t in TIERS if out[f"{m}_{t}"]["n"]]
        out[f"{m}_mean"] = math.exp(sum(logs) / len(logs)) if logs else float("nan")
    return out


def cpu_ratio(variant, curves, images, ref="base"):
    """Median per-encode CPU ratio against `ref` at the same q. The screening runs' "base" was
    timed with other jobs running; "base-ctl" (stock avifenc again, run one job at a time
    alongside the combinations) is the cleaner reference when it exists."""
    rs = []
    for im in images:
        v = {r["q"]: r["enc_cpu"] for r in curves.get((variant, im), [])}
        b = {r["q"]: r["enc_cpu"] for r in curves.get((ref, im), [])}
        rs += [v[q] / b[q] for q in v if q in b and b[q] > 0]
    return statistics.median(rs) if rs else float("nan")


def fmt(c):
    if not c["n"]:
        return "not reached"
    s = f'{c["ratio"]:.3f}'
    if c["n"] > 2:
        s += f' [{c["ci95"][0]:.2f}–{c["ci95"][1]:.2f}]'
    if c["miss"]:
        s += f' ({c["miss"]} miss)'
    return s


def table(summ, names, labels):
    h = ["| variant | what | butteraugli: q85 | q90 | q95 | q98 | mean | ssimulacra2: q85 | q90 | q95 | q98 | mean | enc CPU |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        s = summ[n]
        cells = [fmt(s[f"ba_p3_{t}"]) for t in TIERS] + [f'**{s["ba_p3_mean"]:.3f}**'] + \
                [fmt(s[f"ssim2_{t}"]) for t in TIERS] + [f'**{s["ssim2_mean"]:.3f}**'] + [f'{s["cpu"]:.2f}×']
        h.append(f"| `{n}` | {labels[n]} | " + " | ".join(cells) + " |")
    return "\n".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["tune", "holdout", "all"], default="tune")
    ap.add_argument("--family", choices=["tune", "flags", "combo", "any"], default="any")
    ap.add_argument("--jxl", action="store_true", help="ratios against cjxl -e 7 instead of stock avifenc")
    args = ap.parse_args()

    targets = json.loads((ROOT / "results/summary.json").read_text())["targets"]
    curves = load(ROOT / "results/avif_explore.jsonl")
    all_imgs = sorted({im for _, im in curves})
    tune_set, hold_set = ex.split_images([p.stem for p in (ROOT / "corpus/hdr").glob("*.png")])
    images = {"tune": tune_set, "holdout": hold_set, "all": tune_set + hold_set}[args.split]
    images = [im for im in images if im in all_imgs]

    if args.jxl:
        ref = defaultdict(list)
        for line in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r["config"] == "jxl-e7":
                ref[r["image"]].append(r)
    else:
        ref = {im: curves[("base", im)] for im in images if ("base", im) in curves}

    labels = {k: v[1] for k, v in ex.all_variants().items()}
    names = [n for n in ex.all_variants() if any((n, im) in curves for im in images)]
    if args.family != "any":
        fam = set(ex.variants(args.family)) | {"base"}
        names = [n for n in names if n in fam]
    cpu_ref = "base-ctl" if all(("base-ctl", im) in curves for im in images) else "base"
    summ = {}
    for k, n in enumerate(names):
        rng = Rng(SEED + k)
        summ[n] = summarize(n, ref, curves, images, targets, rng)
        summ[n]["cpu"] = cpu_ratio(n, curves, images, cpu_ref)
        summ[n]["images"] = sum(1 for im in images if (n, im) in curves)

    key = f"{args.split}{'_vs_jxl' if args.jxl else ''}"
    out = ROOT / "results/avif_explore_summary.json"
    allsum = json.loads(out.read_text()) if out.exists() else {}
    allsum[key] = summ
    out.write_text(json.dumps(allsum, indent=1))
    ref_name = "cjxl -e 7" if args.jxl else "stock avifenc -s 6"
    print(f"Split: {args.split} ({len(images)} images). Bits relative to {ref_name}; below 1 = fewer bits.\n")
    print(table(summ, names, labels))


if __name__ == "__main__":
    main()
