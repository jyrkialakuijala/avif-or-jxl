#!/usr/bin/env python3
"""Analysis of results/seam_max (see run_seam_max.py): is the worst error near partition
boundaries larger than near other block edges?

For a period P (boundaries at multiples of P) and each 64-pixel piece of each boundary line,
the piece's maximum distortion is compared with the same piece of the nearby control lines:
the 64-aligned lines within 256 pixels that are not multiples of P.

  share worst: how often the boundary is the worst of its local group of lines. With no
               effect this is about 1/(1 + number of controls), about 11%.
  ratio p50/p99: the boundary piece's maximum over the median of its controls' maxima.
  visible hits: pieces where the boundary maximum is above 1.0 (visible) and more than
               twice the largest control maximum: a local defect at the boundary.

Prints tables, writes results/seam_max_summary.json and, with --crops, crops of the worst
boundary pieces to docs/img/seam-max/.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

STEP = 64
SEG = 64
PERIODS = [256, 512, 1024, 2048, 4096]
OFFS = 64 * np.array([-4, -3, -2, -1, 1, 2, 3, 4])
NAMES = {"jxl-e7": "JPEG XL e7", "avif-s6": "AVIF s6", "avif-s6-autotile": "AVIF s6, --autotiling",
         "avif-s6-grid": "AVIF s6, 4×2 grid"}
# Partition boundaries each configuration has (x periods, y periods), for reading the tables.
KNOWN = {"jxl-e7": "groups every 256, DC groups every 2048",
         "avif-s6": "AV1 tiles: column at x=4096, row at y=2048",
         "avif-s6-autotile": "AV1 tiles from the thread count (16 threads)",
         "avif-s6-grid": "independently coded 2048×2048 cells"}


def compare(v, n, p):
    """v[i, j]: piece maxima of line (i+1)*STEP. Returns per-piece arrays for boundary lines at
    multiples of p: boundary value, median and max of controls, number of controls."""
    lines = np.arange(p, n, p)
    b, med, mx, nc, where = [], [], [], [], []
    for L in lines:
        nb = L + OFFS
        nb = nb[(nb > 0) & (nb < n) & (nb % p != 0)]
        if not nb.size:
            continue
        ctrl = v[nb // STEP - 1]
        b.append(v[L // STEP - 1])
        med.append(np.median(ctrl, axis=0))
        mx.append(ctrl.max(axis=0))
        nc.append(np.full(v.shape[1], nb.size))
        where.append(np.stack([np.full(v.shape[1], L), np.arange(v.shape[1]) * SEG], axis=1))
    if not b:
        return None
    return [np.concatenate(a) for a in (b, med, mx, nc, where)]


def baseline_hits(v, n):
    """The local-defect rule applied to every 64-aligned line against its own neighbours: how often
    an ordinary block edge looks like a local defect. Returns (hits, pieces)."""
    hits = pieces = 0
    for L in range(STEP, n, STEP):
        nb = L + OFFS
        nb = nb[(nb > 0) & (nb < n)]
        b, mx = v[L // STEP - 1], v[nb // STEP - 1].max(axis=0)
        hits += int(np.sum((b > 1.0) & (b > 2 * mx)))
        pieces += b.size
    return hits, pieces


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crops", action="store_true")
    args = ap.parse_args()
    recs = [json.loads(l) for l in open(ROOT / "results/seam_max.jsonl")]
    acc = defaultdict(lambda: defaultdict(list))  # (config, tier) -> key -> list
    worst = defaultdict(list)
    base = defaultdict(lambda: [0, 0])
    for r in recs:
        z = np.load(ROOT / "results/seam_max" / f"{r['run']}.npz")
        for axis, v, n in (("x", z["vx"], 8192), ("y", z["vy"], 4096)):
            bh, bp = baseline_hits(v, n)
            for tier in (r["tier"], "all"):
                base[(r["config"], tier, axis)][0] += bh
                base[(r["config"], tier, axis)][1] += bp
            for p in PERIODS:
                c = compare(v, n, p)
                if c is None:
                    continue
                b, med, mx, nc, where = c
                for tier in (r["tier"], "all"):
                    a = acc[(r["config"], tier, axis, p)]
                    a["b"].append(b); a["med"].append(med); a["mx"].append(mx); a["nc"].append(nc)
                hit = (b > 1.0) & (b > 2 * mx)
                for k in np.flatnonzero(hit):
                    L, s = where[k]
                    worst[(r["config"], axis, p)].append(dict(run=r["run"], tier=r["tier"], axis=axis, line=int(L),
                                                              start=int(s), value=float(b[k]),
                                                              ctrl_max=float(mx[k]), ctrl_med=float(med[k])))
    summary = {}
    for key, a in sorted(acc.items(), key=lambda kv: tuple(map(str, kv[0]))):
        b, med, mx, nc = (np.concatenate(a[k]) for k in ("b", "med", "mx", "nc"))
        ok = med > 0
        ratio = b[ok] / med[ok]
        summary["|".join(map(str, key))] = dict(
            pieces=int(b.size),
            share_worst=float(np.mean(b > mx)), share_expected=float(np.mean(1.0 / (1 + nc))),
            ratio_p50=float(np.median(ratio)), ratio_p99=float(np.percentile(ratio, 99)),
            visible_hits=int(np.sum((b > 1.0) & (b > 2 * mx))),
            hits_per_1000=1000.0 * np.sum((b > 1.0) & (b > 2 * mx)) / b.size,
            baseline_hits_per_1000=1000.0 * base[key[:3]][0] / max(1, base[key[:3]][1]),
            boundary_max=float(b.max()), control_max=float(mx.max()))
    (ROOT / "results/seam_max_summary.json").write_text(json.dumps(
        {"summary": summary, "hits": {"|".join(map(str, k)): sorted(v, key=lambda h: -h["value"])[:20]
                                      for k, v in worst.items()}}, indent=1))

    for axis, plist in (("x", PERIODS), ("y", PERIODS[:-1])):
        print(f"\n### Boundaries across {'columns (vertical lines)' if axis == 'x' else 'rows (horizontal lines)'}, all tiers\n")
        print("| setting | period | boundary worst of its group (expected) | ratio p50 | ratio p99 | visible local defects per 1000 pieces (any block edge) | largest at boundary | largest at controls |")
        print("|---|---|---|---|---|---|---|---|")
        for c in NAMES:
            for p in plist:
                s = summary.get(f"{c}|all|{axis}|{p}")
                if not s:
                    continue
                print(f"| {NAMES[c]} | {p} | {100 * s['share_worst']:.1f}% ({100 * s['share_expected']:.1f}%) | "
                      f"{s['ratio_p50']:.2f} | {s['ratio_p99']:.2f} | {s['hits_per_1000']:.1f} ({s['baseline_hits_per_1000']:.1f}) | "
                      f"{s['boundary_max']:.2f} | {s['control_max']:.2f} |")

    fill_doc("boundaries", doc_table(summary))
    summary_shift = shift_table()
    if summary_shift:
        d = json.loads((ROOT / "results/seam_max_summary.json").read_text())
        d["shift"] = summary_shift
        (ROOT / "results/seam_max_summary.json").write_text(json.dumps(d, indent=1))
    if args.crops:
        make_crops(worst)


DOC = ROOT / "docs/large-image-seams.md"
DOC_ROWS = {"x": [256, 2048, 4096], "y": [256, 2048]}


def doc_table(summary):
    md = ["| setting | boundary lines | period | boundary is the worst of its group (chance) | "
          "boundary ÷ nearby edges, median (99th pct) | visible local defects per 1000 pieces: boundary (any edge) |",
          "|---|---|---|---|---|---|"]
    for c in NAMES:
        for axis, plist in DOC_ROWS.items():
            for p in plist:
                s = summary.get(f"{c}|all|{axis}|{p}")
                if s:
                    md.append(f"| {NAMES[c]} | {'columns' if axis == 'x' else 'rows'} | {p} | "
                              f"{100 * s['share_worst']:.1f}% ({100 * s['share_expected']:.1f}%) | "
                              f"{s['ratio_p50']:.2f} ({s['ratio_p99']:.2f}) | "
                              f"{s['hits_per_1000']:.2f} ({s['baseline_hits_per_1000']:.2f}) |")
    return "\n".join(md)


def fill_doc(key, text):
    if not DOC.exists():
        return
    d = DOC.read_text()
    a, b = f"<!-- BEGIN {key} -->", f"<!-- END {key} -->"
    if a in d:
        d = d[:d.index(a) + len(a)] + "\n" + text + "\n" + d[d.index(b):]
        DOC.write_text(d)


# Lines (original coordinates) whose partition status the 1024-pixel shift changes. Lines at
# multiples of 2048 are on a large-partition boundary in the original encode and off it in the
# shifted one; lines at 1024 + multiples of 2048 the other way round (image edges excluded).
SHIFT_LINES = {"x": ([2048, 4096, 6144], [1024, 3072, 5120]), "y": ([2048], [1024])}


def line_stats(v, L, n):
    nb = L + OFFS
    nb = nb[(nb > 0) & (nb < n)]
    b, ctrl = v[L // STEP - 1], v[nb // STEP - 1]
    return np.mean(b > ctrl.max(axis=0)), np.exp(np.mean(np.log(b / np.median(ctrl, axis=0)))), b.max()


def shift_table():
    """Same content line, on a boundary in one encode and off it in the other."""
    path = ROOT / "results/seam_shift.jsonl"
    if not path.exists():
        return None
    recs = [json.loads(l) for l in open(path)]
    rows = defaultdict(lambda: defaultdict(list))
    horizon = []
    for r in recs:
        z0 = np.load(ROOT / "results/seam_max" / f"{r['run']}.npz")
        z1 = np.load(ROOT / "results/seam_max" / f"shift__{r['run']}.npz")
        for axis, n in (("x", 8192), ("y", 4096)):
            a0, a1 = z0["v" + axis], z1["v" + axis]
            on_orig, on_shift = SHIFT_LINES[axis]
            for L in on_orig + on_shift:
                s0, s1 = line_stats(a0, L, n), line_stats(a1, L, n)
                on, off = (s0, s1) if L in on_orig else (s1, s0)
                rows[r["config"]]["on_share"].append(on[0]); rows[r["config"]]["off_share"].append(off[0])
                rows[r["config"]]["log_on_off"].append(np.log(on[1] / off[1]))
                rows[r["config"]]["max_on"].append(on[2]); rows[r["config"]]["max_off"].append(off[2])
                if axis == "y" and L == 2048:
                    horizon.append(dict(image=r["image"], config=r["config"], tier=r["tier"],
                                        ratio_on=float(on[1]), ratio_off=float(off[1]),
                                        share_on=float(on[0]), share_off=float(off[0])))
    print("\n### Same content on and off a large-partition boundary (1024-pixel shift)\n")
    print("| setting | lines × encodes | boundary worst of its group: on / off | local ratio on ÷ off (geometric mean, range) | largest on / off |")
    print("|---|---|---|---|---|")
    out = {}
    for c, d in rows.items():
        lr = np.array(d["log_on_off"])
        out[c] = dict(n=int(lr.size), share_on=float(np.mean(d["on_share"])), share_off=float(np.mean(d["off_share"])),
                      ratio_on_off=float(np.exp(lr.mean())), ratio_min=float(np.exp(lr.min())), ratio_max=float(np.exp(lr.max())),
                      max_on=float(max(d["max_on"])), max_off=float(max(d["max_off"])))
        o = out[c]
        print(f"| {NAMES[c]} | {o['n']} | {100 * o['share_on']:.1f}% / {100 * o['share_off']:.1f}% | "
              f"{o['ratio_on_off']:.2f} ({o['ratio_min']:.2f}–{o['ratio_max']:.2f}) | {o['max_on']:.2f} / {o['max_off']:.2f} |")
    md = ["| setting | content lines × encodes | line is the worst of its group: on boundary / off | "
          "local ratio, on ÷ off (geometric mean, range over encodes) | largest error on / off |", "|---|---|---|---|---|"]
    for c, o in out.items():
        md.append(f"| {NAMES[c]} | {o['n']} | {100 * o['share_on']:.1f}% / {100 * o['share_off']:.1f}% | "
                  f"{o['ratio_on_off']:.2f} ({o['ratio_min']:.2f}–{o['ratio_max']:.2f}) | {o['max_on']:.2f} / {o['max_off']:.2f} |")
    fill_doc("shift", "\n".join(md))
    print("\nMiddle row y=2048 (horizon), local ratio on boundary / off boundary:")
    for h in sorted(horizon, key=lambda h: (h["config"], h["image"], h["tier"])):
        print(f"  {h['config']:8s} {h['image'][:22]:22s} q{h['tier']}: {h['ratio_on']:.2f} / {h['ratio_off']:.2f}")
    return dict(table=out, horizon=horizon)


def make_crops(worst, half=96, n=6):
    from bench import pngio
    sys.path.insert(0, str(ROOT / "scripts"))
    from make_report import pq_to_sdr
    out = ROOT / "docs/img/seam-max"
    out.mkdir(parents=True, exist_ok=True)
    allhits = sorted((h for v in worst.values() for h in v), key=lambda h: -h["value"])
    seen, k = set(), 0
    for h in allhits:
        key = (h["run"], h["axis"], h["line"], h["start"])
        if key in seen:
            continue
        seen.add(key)
        image = h["run"].split("__")[0]
        cx, cy = (h["line"], h["start"] + SEG // 2) if h["axis"] == "x" else (h["start"] + SEG // 2, h["line"])
        cx = min(max(cx, half), 8192 - half)
        cy = min(max(cy, half), 4096 - half)
        o = pngio.read_png(ROOT / "corpus/hdr8k" / f"{image}.png")[cy - half:cy + half, cx - half:cx + half]
        d = pngio.read_png(ROOT / "work/large" / h["run"] / "full.png")[cy - half:cy + half, cx - half:cx + half]
        pair = np.concatenate([pq_to_sdr(o), np.full((2 * half, 8, 3), 255, np.uint8) if pq_to_sdr(o).dtype == np.uint8
                               else np.full((2 * half, 8, 3), 65535, np.uint16), pq_to_sdr(d)], axis=1)
        name = f"{h['run']}_{h['axis']}{h['line']}_{h['start']}.png"
        pngio.write_png(out / name, pair, cicp=pngio.CICP_SRGB, level=6)
        print(f"crop {name}: boundary max {h['value']:.2f}, controls max {h['ctrl_max']:.2f}")
        k += 1
        if k >= n:
            break


if __name__ == "__main__":
    main()
