#!/usr/bin/env python3
"""Builds report/index.html (self-contained, inline SVG charts) and report/REPORT.md from
results/summary.json, results/large_*.jsonl and results/timing.jsonl."""
import html
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import hdr, pngio  # noqa: E402

REPORT = ROOT / "report"
IMG = REPORT / "img"

# Series styling: identity = format (blue JPEG XL, orange AVIF, aqua AVIF 12-bit);
# speed preset = dash pattern.
STYLE = {
    "jxl-e5": ("--jxl", "6 4", "cjxl e5 (fast)"),
    "jxl-e7": ("--jxl", "", "cjxl e7 (default)"),
    "jxl-e9": ("--jxl", "1.5 3", "cjxl e9 (slow)"),
    "avif-s8": ("--avif", "6 4", "avifenc s8 (fast)"),
    "avif-s6": ("--avif", "", "avifenc s6 (default)"),
    "avif-s4": ("--avif", "1.5 3", "avifenc s4 (slow)"),
    "avif-s6-12bit": ("--avif12", "", "avifenc s6, 12-bit"),
}
METRIC_LABEL = {"ba_p3": "butteraugli 3-norm (lower is better)", "ssim2": "ssimulacra2 (higher is better)"}


def esc(s):
    return html.escape(str(s))


# ------------------------------------------------------------------------------------------
# SVG charts
# ------------------------------------------------------------------------------------------
def rd_chart(agg, metric, targets, configs, w=560, h=380):
    """Aggregate rate-distortion: x = geomean bpp (log), y = metric level (better = up)."""
    ml, mr, mt, mb = 56, 16, 14, 44
    pts = [p for c in configs for p in agg[metric].get(c, [])]
    xs = [p[1] for p in pts]
    x0, x1 = math.log10(min(xs) * 0.9), math.log10(max(xs) * 1.1)
    ys = [p[0] for p in pts]
    if metric == "ba_p3":
        y_lo, y_hi = max(ys) + 0.02, min(ys) - 0.02  # inverted so that up = better
    else:
        y_lo, y_hi = min(ys) - 0.5, max(ys) + 0.5
    X = lambda v: ml + (math.log10(v) - x0) / (x1 - x0) * (w - ml - mr)  # noqa: E731
    Y = lambda v: mt + (1 - (v - y_lo) / (y_hi - y_lo)) * (h - mt - mb)  # noqa: E731
    o = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Rate-distortion, {esc(METRIC_LABEL[metric])}">']
    # grid + x ticks
    for v in [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10]:
        if x0 <= math.log10(v) <= x1:
            o.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{mt}" y2="{h-mb}" class="grid"/>'
                     f'<text x="{X(v):.1f}" y="{h-mb+16}" class="tick" text-anchor="middle">{v:g}</text>')
    step = 0.1 if metric == "ba_p3" else 2
    v = math.ceil(min(y_lo, y_hi) / step) * step
    while v <= max(y_lo, y_hi):
        o.append(f'<line x1="{ml}" x2="{w-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                 f'<text x="{ml-6}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v:.{1 if metric=="ba_p3" else 0}f}</text>')
        v += step
    # tier reference lines
    for t, tv in targets.items():
        if min(y_lo, y_hi) <= tv <= max(y_lo, y_hi):
            o.append(f'<line x1="{ml}" x2="{w-mr}" y1="{Y(tv):.1f}" y2="{Y(tv):.1f}" class="ref"/>'
                     f'<text x="{w-mr-4}" y="{Y(tv)-4:.1f}" class="reflabel" text-anchor="end">q{t}</text>')
    o.append(f'<text x="{(ml+w-mr)/2}" y="{h-8}" class="axis" text-anchor="middle">bits per pixel (geometric mean over 24 images, log scale)</text>')
    o.append(f'<text transform="translate(14,{(mt+h-mb)/2}) rotate(-90)" class="axis" text-anchor="middle">{esc(METRIC_LABEL[metric])}</text>')
    for c in configs:
        color, dash, label = STYLE[c]
        p = agg[metric].get(c, [])
        if not p:
            continue
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(b):.1f},{Y(lv):.1f}" for i, (lv, b) in enumerate(p))
        o.append(f'<path d="{d}" fill="none" stroke="var({color})" stroke-width="2" stroke-dasharray="{dash}"/>')
        for lv, b in p[:: max(1, len(p) // 12)]:
            o.append(f'<circle cx="{X(b):.1f}" cy="{Y(lv):.1f}" r="7" class="hit"><title>{esc(label)}: '
                     f'{metric_name(metric)} {lv:g} at {b:.3f} bpp</title></circle>')
    o.append("</svg>")
    return "".join(o)


def metric_name(m):
    return {"ba_p3": "butteraugli 3-norm", "ssim2": "ssimulacra2"}[m]


def ratio_chart(comps, metric, pairs, w=560, h=300):
    """Dot + 95% CI: AVIF bytes / JPEG XL bytes at equal quality, per tier, per speed pair."""
    ml, mr, mt, mb = 56, 16, 16, 44
    rows = [c for c in comps if c["metric"] == metric and (c["jxl"], c["avif"]) in pairs]
    lo = min(min(c["ci95"][0] for c in rows), 0.9)
    hi = max(max(c["ci95"][1] for c in rows), 1.1)
    tiers = sorted({c["tier"] for c in rows})
    X = lambda i, k: ml + (i + 0.5) / len(tiers) * (w - ml - mr) + (k - (len(pairs) - 1) / 2) * 16  # noqa: E731
    Y = lambda v: mt + (1 - (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo))) * (h - mt - mb)  # noqa: E731
    o = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="AVIF/JPEG XL size ratio, {esc(metric_name(metric))}">']
    for v in [0.8, 0.9, 1.0, 1.25, 1.5, 2.0, 2.5]:
        if lo <= v <= hi:
            o.append(f'<line x1="{ml}" x2="{w-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="{"ref" if v == 1 else "grid"}"/>'
                     f'<text x="{ml-6}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v:g}×</text>')
    for i, t in enumerate(tiers):
        o.append(f'<text x="{X(i, (len(pairs)-1)/2):.1f}" y="{h-mb+18}" class="tick" text-anchor="middle">quality {t}</text>')
    o.append(f'<text transform="translate(14,{(mt+h-mb)/2}) rotate(-90)" class="axis" text-anchor="middle">AVIF size ÷ JPEG XL size</text>')
    o.append(f'<text x="{ml+4}" y="{Y(hi)+12:.1f}" class="reflabel">above 1×: JPEG XL smaller</text>')
    for k, pair in enumerate(pairs):
        color, dash, shape = PAIR_STYLE.get(pair, ("--text-secondary", "", "circle"))
        for i, t in enumerate(tiers):
            c = next((c for c in rows if (c["jxl"], c["avif"]) == pair and c["tier"] == t), None)
            if not c:
                continue
            x, y = X(i, k), Y(c["avif_over_jxl_geomean"])
            o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(c["ci95"][0]):.1f}" y2="{Y(c["ci95"][1]):.1f}" '
                     f'stroke="var({color})" stroke-width="2" stroke-dasharray="{dash}"/>' + marker(shape, x, y, color))
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" class="hit"><title>'
                     f'{esc(c["pair"])}, quality {t}: AVIF needs {c["avif_over_jxl_geomean"]:.2f}× the bytes '
                     f'[95% CI {c["ci95"][0]:.2f}–{c["ci95"][1]:.2f}]; JXL smaller on {c["jxl_smaller"]}/{c["n"]} images</title></circle>')
    o.append("</svg>")
    return "".join(o)


# Ratio chart: the marks are comparisons, not formats, so they use ink colours (default pair
# emphasised) and marker shapes instead of the format hues.
PAIR_STYLE = {
    ("jxl-e5", "avif-s8"): ("--text-secondary", "5 3", "triangle"),
    ("jxl-e7", "avif-s6"): ("--text-primary", "", "circle"),
    ("jxl-e9", "avif-s4"): ("--text-secondary", "1.5 2.5", "square"),
}


def marker(shape, x, y, color, r=5):
    if shape == "triangle":
        return (f'<path d="M{x:.1f},{y-r-1:.1f} L{x+r+0.5:.1f},{y+r-1:.1f} L{x-r-0.5:.1f},{y+r-1:.1f} Z" '
                f'fill="var({color})" class="mark"/>')
    if shape == "square":
        return f'<rect x="{x-r+0.5:.1f}" y="{y-r+0.5:.1f}" width="{2*r-1}" height="{2*r-1}" fill="var({color})" class="mark"/>'
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="var({color})" class="mark"/>'


def pair_legend():
    items = []
    for pair, label in [(("jxl-e5", "avif-s8"), "fast pair: cjxl e5 vs avifenc s8"),
                        (("jxl-e7", "avif-s6"), "default pair: cjxl e7 vs avifenc s6"),
                        (("jxl-e9", "avif-s4"), "slow pair: cjxl e9 vs avifenc s4")]:
        color, dash, shape = PAIR_STYLE[pair]
        items.append(f'<span class="lg"><svg width="16" height="16">{marker(shape, 8, 8, color)}</svg>{esc(label)}</span>')
    return '<div class="legend">' + "".join(items) + "</div>"


def legend(configs):
    items = []
    for c in configs:
        color, dash, label = STYLE[c]
        items.append(f'<span class="lg"><svg width="28" height="10"><line x1="0" x2="28" y1="5" y2="5" stroke="var({color})" '
                     f'stroke-width="2" stroke-dasharray="{dash}"/></svg>{esc(label)}</span>')
    return '<div class="legend">' + "".join(items) + "</div>"


# ------------------------------------------------------------------------------------------
# Visual crops for the large-image section
# ------------------------------------------------------------------------------------------
def pq_to_sdr(pq16):
    nits2020 = hdr.pq_decode(pq16.astype(np.float64) / 65535.0)
    lin709 = nits2020 @ np.linalg.inv(hdr.REC709_TO_REC2020).T
    return hdr.render_sdr(np.maximum(lin709, 0), 1.0)


def residual_vis(orig, dec, gain=24.0, vavg=1):
    """Luma error in 10-bit PQ code values, amplified around grey. vavg > 1 averages each pixel's error over
    vavg rows (a vertical box filter): random coding noise averages out, a vertical seam does not."""
    r = ((dec.astype(np.float32) - orig.astype(np.float32)) / 64.0) @ np.array([0.2627, 0.6780, 0.0593], np.float32)
    if vavg > 1:
        k = np.ones(vavg, np.float32) / vavg
        r = np.apply_along_axis(lambda col: np.convolve(col, k, mode="same"), 0, r)
    v = np.clip(128 + r * gain, 0, 255).astype(np.uint8)
    return np.repeat(v[:, :, None], 3, axis=2)


def make_crops(image, tier, configs, cx=4096, cy=2048, half=384, gain=24.0, vavg=1):
    IMG.mkdir(parents=True, exist_ok=True)
    orig = pngio.read_png(ROOT / "corpus/hdr8k" / f"{image}.png")[cy - half:cy + half, cx - half:cx + half]
    out = [("original", f"img/{image}_orig.png")]
    pngio.write_png(IMG / f"{image}_orig.png", pq_to_sdr(orig), cicp=pngio.CICP_SRGB, level=6)
    for c in configs:
        p = ROOT / "work/large" / f"{image}__{c}__q{tier}" / "full.png"
        if not p.exists():
            continue
        dec = pngio.read_png(p)[cy - half:cy + half, cx - half:cx + half]
        pngio.write_png(IMG / f"{image}_{c}_q{tier}_res.png", residual_vis(orig, dec, gain, vavg), cicp=pngio.CICP_SRGB, level=6)
        out.append((c, f"img/{image}_{c}_q{tier}_res.png"))
    return out


SEAM_PROFILE = ROOT / "results/seam_profile.json"
SEAM_CFGS = [("jxl-e7", "--jxl", "", "JPEG XL"), ("avif-s6", "--avif", "", "AVIF"),
             ("avif-s6-grid", "--avif", "5 3", "AVIF 4×2 grid")]


def seam_profile(x0=4096, span=96, tier=90):
    """Per-column error step |e[x]-e[x-1]| (luma, 10-bit PQ units) averaged over all rows, around column x0,
    normalised by the median over the window; median over the 8k images. Cached in results/."""
    if SEAM_PROFILE.exists():
        return json.loads(SEAM_PROFILE.read_text())
    imgs = sorted({p.name.split("__")[0] for p in (ROOT / "work/large").glob("*__jxl-e7__q90")})
    if not imgs:
        return None
    w = np.array([0.2627, 0.6780, 0.0593], np.float32)
    prof = {}
    for c, *_ in SEAM_CFGS:
        per = []
        for im in imgs:
            o = pngio.read_png(ROOT / "corpus/hdr8k" / f"{im}.png")[:, x0 - span - 1:x0 + span].astype(np.float32)
            d = pngio.read_png(ROOT / "work/large" / f"{im}__{c}__q{tier}" / "full.png")[:, x0 - span - 1:x0 + span]
            e = ((d.astype(np.float32) - o) / 64.0) @ w
            st = np.abs(np.diff(e, axis=1)).mean(axis=0)
            per.append(st / np.median(st))
        prof[c] = np.median(np.array(per), axis=0).round(4).tolist()
    out = {"x0": x0, "span": span, "tier": tier, "images": imgs, "profile": prof}
    SEAM_PROFILE.write_text(json.dumps(out))
    return out


def seam_chart(sp, w=760, h=260):
    ml, mr, mt, mb = 48, 16, 14, 40
    span, x0 = sp["span"], sp["x0"]
    allv = [v for p in sp["profile"].values() for v in p]
    y0, y1 = 0.8, max(allv) * 1.05
    X = lambda i: ml + i / (2 * span - 1) * (w - ml - mr)  # noqa: E731  i=0 -> column x0-span
    Y = lambda v: mt + (1 - (v - y0) / (y1 - y0)) * (h - mt - mb)  # noqa: E731
    o = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Error step per column around column {x0}">']
    v = y0
    while v <= y1:
        o.append(f'<line x1="{ml}" x2="{w-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                 f'<text x="{ml-6}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v:.1f}×</text>')
        v = round(v + 0.2, 1)
    for off in range(-span + span % 32, span + 1, 32):
        i = off + span
        o.append(f'<text x="{X(i):.1f}" y="{h-mb+16}" class="tick" text-anchor="middle">{x0 + off}</text>')
    o.append(f'<text x="{(ml+w-mr)/2}" y="{h-6}" class="axis" text-anchor="middle">image column</text>')
    for c, color, dash, label in SEAM_CFGS:
        p = sp["profile"][c]
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(p))
        o.append(f'<path d="{d}" fill="none" stroke="var({color})" stroke-width="{2 if dash else 1.5}" '
                 f'stroke-dasharray="{dash}" stroke-linejoin="round"/>')
        for i, v in enumerate(p):
            if v > 1.3:
                o.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="6" class="hit"><title>{esc(label)}, column '
                         f'{x0 - span + i}: {v:.2f}× the typical column</title></circle>')
    o.append("</svg>")
    leg = "".join(f'<span class="lg"><svg width="26" height="10"><line x1="0" x2="26" y1="5" y2="5" stroke="var({color})" '
                  f'stroke-width="2" stroke-dasharray="{dash}"/></svg>{esc(label)}</span>' for _, color, dash, label in SEAM_CFGS)
    return "".join(o) + f'<div class="legend">{leg}</div>'


def seam_figure():
    sp = seam_profile()
    if not sp:
        return ""
    return ("<h3>What a seam looks like</h3>"
            f"<p>Coding error step between neighbouring columns, averaged over all 4096 rows, for the columns around "
            f"{sp['x0']} (median over the {len(sp['images'])} images, quality {sp['tier']}; 1.0 = a typical column). "
            "The small bumps are ordinary block edges, about equally tall in all three; for JPEG XL, column 4096 is also a "
            "2048-pixel DC-group boundary and looks like any other block edge. Only the grid "
            f"version has a large spike at column {sp['x0']}, where two independently coded cells meet. "
            "In single images the seam is hard to see at these qualities; it shows clearly only when averaged along its length.</p>"
            + seam_chart(sp))


# ------------------------------------------------------------------------------------------
def load_jsonl(pattern):
    rows = []
    for p in sorted(ROOT.glob(pattern)):
        rows += [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    return rows


def fmt_ratio(c):
    return f'{c["avif_over_jxl_geomean"]:.2f}× <span class="ci">[{c["ci95"][0]:.2f}–{c["ci95"][1]:.2f}]</span>'


def main():
    s = json.loads((ROOT / "results/summary.json").read_text())
    large = load_jsonl("results/large_*.jsonl")
    timing = load_jsonl("results/timing.jsonl")
    versions = (ROOT / "third_party/VERSIONS.txt").read_text().splitlines()[:5]
    comps = s["comparisons"]
    get = lambda j, a, m, t: next(c for c in comps if c["jxl"] == j and c["avif"] == a and c["metric"] == m and c["tier"] == t)  # noqa: E731

    memory = load_jsonl("results/memory.jsonl")
    ctx = dict(s=s, large=large, timing=timing, memory=memory, versions=versions, get=get)
    for key, path in (("explore", "results/avif_explore_summary.json"), ("lowq", "results/lowq_summary.json")):
        f = ROOT / path
        if f.exists():
            ctx[key] = json.loads(f.read_text())
    import report_text
    if hasattr(report_text, "prose"):
        ctx.update(report_text.prose(ctx, sys.modules[__name__]))
    if large:
        ctx["large_figs"] = seam_figure()
    REPORT.mkdir(exist_ok=True)
    body = build_body(ctx)
    (REPORT / "index.html").write_text(PAGE.replace("%BODY%", body))
    print(f"wrote {REPORT/'index.html'}")


def build_body(ctx):
    """Assembled in report_text.py so that prose and numbers stay together."""
    import report_text
    return report_text.body(ctx, sys.modules[__name__])


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>JPEG XL or AVIF for high-quality HDR images?</title>
<meta name="claude:search" content="A benchmark report comparing JPEG XL and AVIF for high-quality HDR still images at quality 85 to 98. It gives a recommendation per quality level, compression ratio charts with confidence intervals, rate-distortion curves, encode and decode timings, and a tiling-seam study on 8192x4096 images. Similar to a codec shootout or image format comparison.">
<style>
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666666;
--grid:#e6e6e6;--jxl:#257de0;--avif:#f47230;--avif12:#00b894;--good:#0b7a24;--bad:#b3261e}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;
--surface-2:#222222;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333333;--jxl:#338ced;--avif:#e76624;--avif12:#00a888;--good:#5fc26f;--bad:#f2867f}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#222222;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#333333;--jxl:#338ced;--avif:#e76624;--avif12:#00a888;--good:#5fc26f;--bad:#f2867f}
body{margin:0}
.figs{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;margin:10px 0 18px}
.figs figure{margin:0}.figs img{width:100%;height:auto;display:block;image-rendering:pixelated;border:1px solid var(--grid)}
.figs figcaption{font-size:13px;color:var(--text-secondary);margin-top:4px}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;
padding:32px 20px 64px}
main{max-width:980px;margin:0 auto}
h1{font-size:28px;line-height:1.2;margin:0 0 6px}
h2{font-size:21px;margin:44px 0 10px;padding-top:8px;border-top:1px solid var(--grid)}
h3{font-size:16px;margin:26px 0 8px}
p,li{max-width:76ch}
.sub{color:var(--text-secondary);margin:0 0 22px}
table{border-collapse:collapse;margin:10px 0 18px;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:6px 10px;border-bottom:1px solid var(--grid);text-align:right;vertical-align:top}
th:first-child,td:first-child{text-align:left}
th{color:var(--text-secondary);font-weight:600}
.ci{color:var(--text-secondary);font-size:12px}
.verdict td{font-size:15px}
.win{font-weight:650}
.tag{display:inline-block;padding:1px 8px;border-radius:10px;font-size:13px;font-weight:600;border:1px solid currentColor}
.tag.jxl{color:var(--jxl)}.tag.avif{color:var(--avif)}.tag.tie{color:var(--text-secondary)}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px;margin:10px 0}
.chart{width:100%;height:auto;background:var(--surface-1)}
.chart .grid{stroke:var(--grid);stroke-width:1}
.chart .ref{stroke:var(--text-secondary);stroke-width:1;stroke-dasharray:3 3}
.chart .tick{fill:var(--text-secondary);font-size:11px}
.chart .axis{fill:var(--text-secondary);font-size:12px}
.chart .reflabel{fill:var(--text-secondary);font-size:11px}
.chart .hit{fill:transparent;cursor:crosshair}
.chart .hit:hover{fill:var(--text-primary);fill-opacity:.12}
.chart .mark{stroke:var(--surface-1);stroke-width:2}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;color:var(--text-secondary);margin:6px 0}
.lg{display:inline-flex;align-items:center;gap:6px}
.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
figure{margin:0}figure img{width:100%;image-rendering:pixelated;border:1px solid var(--grid)}
figcaption{font-size:12px;color:var(--text-secondary)}
.callout{background:var(--surface-2);border-radius:8px;padding:12px 16px;margin:14px 0}
code{font-size:13px;background:var(--surface-2);padding:1px 4px;border-radius:4px}
details{margin:8px 0}
@media print{
@page{size:A4;margin:14mm 12mm}
.viz-root{padding:0;font-size:10.5pt}
main{max-width:none}
h2{margin-top:28px}
h2,h3,h4{break-after:avoid}
p,li{orphans:3;widows:3}
tr,svg.chart,.legend,figure,.callout{break-inside:avoid}
svg.chart{break-after:avoid;max-height:105mm}
.charts{display:block}.charts>*{break-inside:avoid;margin-bottom:10px}
details>summary{list-style:none;font-weight:600}
}
</style></head>
<body><div class="viz-root"><main>
%BODY%
</main></div></body></html>
"""

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
