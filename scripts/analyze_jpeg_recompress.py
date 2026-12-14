#!/usr/bin/env python3
"""Tables for docs/jpeg-recompression.md from results/jpeg_recompress.jsonl.

Two ways to move an existing JPEG to a new format:
- JPEG XL: lossless recompression (cjxl --lossless_jpeg=1). The pixels do not change, and
  djxl can give back the original JPEG file byte for byte.
- AVIF: decode the JPEG and encode the pixels again. This adds a second generation of
  loss, so the question is how many bytes AVIF needs to stay close to the decoded JPEG.

Per file, AVIF's bytes for a target (ssimulacra2 against the decoded JPEG at least T, or
butteraugli 3-norm at most T) are interpolated in log(bytes) on the monotone envelope of
its five encodes (-q 60, 70, 80, 90, 95); a file whose encodes never reach the target
counts as "not reached". Ratios are geometric means over files that reach it.

For the camera-style JPEGs, which have originals, AVIF's quality against the original is
also read at JPEG XL's file size: what a viewer gets from each format for the same bytes.

  scripts/analyze_jpeg_recompress.py
Writes results/jpeg_recompress_summary.json and fills the markers in
docs/jpeg-recompression.md if it exists.
"""
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [("ssim2", 85), ("ssim2", 90), ("ssim2", 95), ("ba_p3", 1.0), ("ba_p3", 0.6)]


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def bytes_for(avif, key, target, ref="vs_jpeg"):
    """Bytes AVIF needs to reach a metric target; None if never reached."""
    pts = sorted((a["bytes"], a[ref][key]) for a in avif if ref in a)
    good = (lambda v: v >= target) if key == "ssim2" else (lambda v: v <= target)
    # monotone envelope: best quality reachable at or below each size
    env, best = [], None
    for b, v in pts:
        if best is None or (v > best if key == "ssim2" else v < best):
            best = v
        env.append((b, best))
    if not env or not good(env[-1][1]):
        return None
    if good(env[0][1]):
        return env[0][0]  # already reached at the smallest encode: an upper bound
    for (b0, v0), (b1, v1) in zip(env, env[1:]):
        if good(v1) and not good(v0):
            f = (target - v0) / (v1 - v0) if v1 != v0 else 1.0
            return math.exp(math.log(b0) + f * (math.log(b1) - math.log(b0)))
    return None


def value_at_bytes(avif, nbytes, key, ref):
    pts = sorted((a["bytes"], a[ref][key]) for a in avif if ref in a)
    xs = [math.log(b) for b, _ in pts]
    if not pts or math.log(nbytes) < xs[0] or math.log(nbytes) > xs[-1]:
        return None
    return float(np.interp(math.log(nbytes), xs, [v for _, v in pts]))


def qband(q):
    return "unknown" if q is None else "below 80" if q < 80 else "80–89" if q < 90 else "90 and up"


def size_class(w, h):
    m = max(w, h)
    return "under 200 px" if m < 200 else "200–999 px" if m < 1000 else "1000 px and up"


def jxl_table(rows, group_of, order):
    groups = defaultdict(list)
    for r in rows:
        groups[group_of(r)].append(r)
    lines = ["| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |",
             "|---|---|---|---|---|---|---|"]
    for g in ["all"] + order:
        rs = rows if g == "all" else groups.get(g, [])
        rs = [r for r in rs if r.get("jxl_e7_bytes")]
        if not rs:
            continue
        sav = [1 - r["jxl_e7_bytes"] / r["jpeg_bytes"] for r in rs]
        tot7 = 1 - sum(r["jxl_e7_bytes"] for r in rs) / sum(r["jpeg_bytes"] for r in rs)
        rs9 = [r for r in rs if r.get("jxl_e9_bytes")]
        tot9 = 1 - sum(r["jxl_e9_bytes"] for r in rs9) / sum(r["jpeg_bytes"] for r in rs9)
        exact = sum(1 for r in rs if r.get("jxl_e7_exact"))
        lines.append(f"| {g} | {len(rs)} | {st.median(r['jpeg_bytes'] for r in rs):,.0f} | {100 * st.median(sav):.1f}% "
                     f"| {100 * tot7:.1f}% | {100 * tot9:.1f}% | {exact} of {len(rs)} |")
    return "\n".join(lines)


def avif_table(rows, group_of, order):
    groups = defaultdict(list)
    for r in rows:
        groups[group_of(r)].append(r)
    head = "| group | files | " + " | ".join(
        f"{'ssimulacra2 ≥' if k == 'ssim2' else 'butteraugli ≤'} {t:g}" for k, t in TARGETS) + " |"
    lines = [head, "|---|---|" + "---|" * len(TARGETS)]
    for g in ["all"] + order:
        rs = rows if g == "all" else groups.get(g, [])
        rs = [r for r in rs if r.get("avif") and r.get("jxl_e7_bytes")]
        if not rs:
            continue
        cells = []
        for k, t in TARGETS:
            got = [(bytes_for(r["avif"], k, t), r) for r in rs]
            ok = [(b, r) for b, r in got if b]
            if not ok:
                cells.append("not reached")
                continue
            vs_jxl = gmean([b / r["jxl_e7_bytes"] for b, r in ok])
            vs_jpeg = gmean([b / r["jpeg_bytes"] for b, r in ok])
            miss = len(rs) - len(ok)
            cells.append(f"{vs_jxl:.2f}× JXL, {vs_jpeg:.2f}× JPEG" + (f" ({miss} not reached)" if miss else ""))
        lines.append(f"| {g} | {len(rs)} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def camera_table(rows):
    lines = ["| camera JPEG | images | JPEG = JPEG XL vs original: ssimulacra2 | butteraugli 3-norm | AVIF at JPEG XL's size vs original: ssimulacra2 | butteraugli 3-norm | AVIF size for the JPEG's own quality (ssimulacra2 vs original) |",
             "|---|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in rows:
        by[r["file"].rsplit("_", 1)[-1].removesuffix(".jpg")].append(r)
    for setting, rs in sorted(by.items()):
        rs = [r for r in rs if r.get("jpeg_vs_orig") and r.get("avif")]
        if not rs:
            continue
        j_s2 = st.median(r["jpeg_vs_orig"]["ssim2"] for r in rs)
        j_ba = st.median(r["jpeg_vs_orig"]["ba_p3"] for r in rs)
        a_s2 = [value_at_bytes(r["avif"], r["jxl_e7_bytes"], "ssim2", "vs_orig") for r in rs]
        a_ba = [value_at_bytes(r["avif"], r["jxl_e7_bytes"], "ba_p3", "vs_orig") for r in rs]
        need = [bytes_for(r["avif"], "ssim2", r["jpeg_vs_orig"]["ssim2"], ref="vs_orig") for r in rs]
        ratio = [b / r["jxl_e7_bytes"] for b, r in zip(need, rs) if b]
        fmt = lambda v: f"{st.median(x for x in v if x is not None):.2f}" if any(x is not None for x in v) else "–"
        lines.append(f"| {setting} | {len(rs)} | {j_s2:.1f} | {j_ba:.3f} | {fmt(a_s2)} | {fmt(a_ba)} | "
                     + (f"{gmean(ratio):.2f}× JPEG XL ({len(rs) - len(ratio)} not reached)" if ratio else "not reached") + " |")
    return "\n".join(lines)


def fill(doc, key, text):
    if not doc.exists():
        return
    s = doc.read_text()
    a, b = f"<!-- BEGIN {key} -->", f"<!-- END {key} -->"
    if a in s:
        doc.write_text(s[:s.index(a) + len(a)] + "\n" + text + "\n" + s[s.index(b):])


def main():
    rows = [json.loads(line) for line in open(ROOT / "results/jpeg_recompress.jsonl")]
    web = [r for r in rows if r["set"] == "web"]
    cam = [r for r in rows if r["set"] != "web"]
    sub = lambda r: r.get("subsampling") or ("greyscale" if r.get("mode") == "L" else "other")
    sections = {
        "jxl-web": jxl_table(web, sub, ["4:2:0", "4:4:4", "4:2:2", "greyscale"]),
        "jxl-web-quality": jxl_table(web, lambda r: qband(r.get("jpeg_q")), ["below 80", "80–89", "90 and up"]),
        "jxl-web-size": jxl_table(web, lambda r: size_class(r["w"], r["h"]), ["under 200 px", "200–999 px", "1000 px and up"]),
        "jxl-web-progressive": jxl_table(web, lambda r: "progressive" if r.get("progressive") else "baseline",
                                         ["baseline", "progressive"]),
        "jxl-camera": jxl_table(cam, lambda r: r["file"].rsplit("_", 1)[-1].removesuffix(".jpg"), ["q92-420", "q97-422"]),
        "avif-web": avif_table(web, lambda r: qband(r.get("jpeg_q")), ["below 80", "80–89", "90 and up"]),
        "avif-camera": avif_table(cam, lambda r: r["file"].rsplit("_", 1)[-1].removesuffix(".jpg"), ["q92-420", "q97-422"]),
        "camera-original": camera_table(cam),
    }
    errors = [r for r in rows if any(k.endswith("_error") for k in r)]
    sections["errors"] = (f"{len(errors)} of {len(rows)} files had a JPEG XL error: "
                          + "; ".join(sorted({v for r in errors for k, v in r.items() if k.endswith('_error')}))[:600]
                          if errors else f"No JPEG XL errors in {len(rows)} files.")
    for k, v in sections.items():
        print(f"\n## {k}\n\n{v}")
        fill(ROOT / "docs/jpeg-recompression.md", k, v)
    (ROOT / "results/jpeg_recompress_summary.json").write_text(json.dumps(sections, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
