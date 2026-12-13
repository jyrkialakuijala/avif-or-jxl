#!/usr/bin/env python3
"""Fills the generated tables in docs/avif-tune-iq.md and docs/avif-flags.md from
results/avif_explore_summary.json (written by scripts/analyze_explore.py).

Run analyze_explore.py first for the splits used here:
  scripts/analyze_explore.py --family any --split tune
  scripts/analyze_explore.py --family any --split holdout
  scripts/analyze_explore.py --family any --split all --jxl
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import explore_avif as ex  # noqa: E402

TIERS = [85, 90, 95, 98]
# Encoded with 16 jobs in parallel before the sweep was moved to one core: their encode CPU
# times are inflated, so the table shows the held-out run's numbers for them (or nothing).
LOADED = {"base", "tune-ssimulacra2", "tune-ssim"}

TUNE_MODES = ["base", "tune-ssimulacra2", "tune-ssim", "tune-psnr"]
ABLATION = ["iq-no-qm", "iq-qm-4-10", "iq-sharp0", "iq-dist-psnr", "iq-cdef1", "iq-no-chroma-dq",
            "iq-dq-objective", "iq-screen1", "iq-no-adapt-sharp"]
SCREEN = list(ex.FLAGS)
COMBOS = ["dq-perceptual-ai", "qm-0-8", "sharp4", "tune-ssimulacra2", "c-pai-qm08",
          "c-pai-qm08-sharp4", "c-qm08-sharp4", "c-ts2-pai", "c-ts2-qm08", "c-ts2-pai-qm08"]
HOLDOUT = ["tune-ssimulacra2", "dq-perceptual-ai", "qm-0-8", "c-pai-qm08", "c-pai-qm08-sharp4",
           "c-ts2-pai-qm08"]
VS_JXL = ["base", "tune-ssimulacra2", "c-pai-qm08-sharp4", "c-ts2-pai-qm08"]


def flags_of(name):
    extra = list(ex.all_variants()[name][0])
    vals = []
    while extra:
        x = extra.pop(0)
        if x == "-a":
            vals.append(extra.pop(0))
        elif x.startswith("--") and extra:
            vals.append(f"{x} {extra.pop(0)}")
        else:
            vals.append(x)
    return " ".join(f"`{v}`" for v in vals) if vals else "(none)"


def cell(c):
    if not c["n"]:
        return "–"
    s = f'{c["ratio"]:.3f}'
    lo, hi = c["ci95"]
    if lo == lo and (hi < 1 or lo > 1) and abs(c["ratio"] - 1) > 0.0005:
        s += "*"
    if c["miss"]:
        s += f' ({c["miss"]}✗)'
    return s


def cpu(name, split, summ):
    if split == "tune" and name in LOADED:
        h = summ.get("holdout", {}).get(name)
        return f'{h["cpu"]:.2f}×¹' if h else "–¹"
    v = summ[split][name]["cpu"]
    return f"{v:.2f}×" if v == v else "–"


def table(summ, split, names, show_flags=True, ref_note=None):
    s = summ.get(split)
    if not s:
        return "_(not run yet)_\n"
    names = [n for n in names if n in s]
    vs_jxl = split.endswith("_vs_jxl")
    head = "| variant | options |" if show_flags else "| variant |"
    L = [head + " butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** |"
         + ("" if vs_jxl else " encode CPU |"),
         "|---|" + ("---|" if show_flags else "") + "---|" * 10 + ("" if vs_jxl else "---|")]
    for n in names:
        v = s[n]
        row = [f"`{n}`"] + ([flags_of(n)] if show_flags else [])
        for m in ("ba_p3", "ssim2"):
            row += [cell(v[f"{m}_{t}"]) for t in TIERS] + [f'**{v[f"{m}_mean"]:.3f}**']
        if not vs_jxl:
            row.append(cpu(n, split, summ))
        L.append("| " + " | ".join(row) + " |")
    return "\n".join(L) + "\n"


def fill(doc, blocks):
    text = doc.read_text()
    for key, body in blocks.items():
        a, b = f"<!-- BEGIN {key} -->", f"<!-- END {key} -->"
        if a not in text:
            continue
        pre, rest = text.split(a)
        _, post = rest.split(b)
        text = pre + a + "\n" + body + b + post
    doc.write_text(text)


def main():
    summ = json.loads((ROOT / "results/avif_explore_summary.json").read_text())
    fill(ROOT / "docs/avif-tune-iq.md", {
        "tune-modes": table(summ, "tune", TUNE_MODES),
        "ablation": table(summ, "tune", ABLATION),
        "tune-holdout": table(summ, "holdout", ["base", "tune-ssimulacra2"]),
    })
    fill(ROOT / "docs/avif-flags.md", {
        "screening": table(summ, "tune", SCREEN),
        "combos": table(summ, "tune", COMBOS),
        "holdout": table(summ, "holdout", HOLDOUT),
        "vs-jxl": table(summ, "all_vs_jxl", VS_JXL, show_flags=False),
    })


if __name__ == "__main__":
    main()
