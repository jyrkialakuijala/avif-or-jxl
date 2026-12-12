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


def residual_vis(orig, dec, gain=24.0):
    r = ((dec.astype(np.float32) - orig.astype(np.float32)) / 64.0) @ np.array([0.2627, 0.6780, 0.0593], np.float32)
    v = np.clip(128 + r * gain, 0, 255).astype(np.uint8)
    return np.repeat(v[:, :, None], 3, axis=2)


def make_crops(image, tier, configs, cx=4096, cy=2048, half=384):
    IMG.mkdir(parents=True, exist_ok=True)
    orig = pngio.read_png(ROOT / "corpus/hdr8k" / f"{image}.png")[cy - half:cy + half, cx - half:cx + half]
    out = [("original", f"img/{image}_orig.png")]
    pngio.write_png(IMG / f"{image}_orig.png", pq_to_sdr(orig), cicp=pngio.CICP_SRGB, level=6)
    for c in configs:
        p = ROOT / "work/large" / f"{image}__{c}__q{tier}" / "full.png"
        if not p.exists():
            continue
        dec = pngio.read_png(p)[cy - half:cy + half, cx - half:cx + half]
        pngio.write_png(IMG / f"{image}_{c}_q{tier}_res.png", residual_vis(orig, dec), cicp=pngio.CICP_SRGB, level=6)
        out.append((c, f"img/{image}_{c}_q{tier}_res.png"))
    return out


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

    ctx = dict(s=s, large=large, timing=timing, versions=versions, get=get)
    import report_text
    if hasattr(report_text, "prose"):
        ctx.update(report_text.prose(ctx, sys.modules[__name__]))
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
<style>
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666666;
--grid:#e6e6e6;--jxl:#257de0;--avif:#f47230;--avif12:#00b894;--good:#0b7a24;--bad:#b3261e}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;
--surface-2:#222222;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333333;--jxl:#338ced;--avif:#e76624;--avif12:#00a888;--good:#5fc26f;--bad:#f2867f}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#222222;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#333333;--jxl:#338ced;--avif:#e76624;--avif12:#00a888;--good:#5fc26f;--bad:#f2867f}
body{margin:0}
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
</style></head>
<body><div class="viz-root"><main>
%BODY%
</main></div></body></html>
"""

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
