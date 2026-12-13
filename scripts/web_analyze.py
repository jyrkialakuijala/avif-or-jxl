#!/usr/bin/env python3
"""Analysis of the web image survey (scripts/web_survey.py).

Writes results/web_summary.json, charts in docs/img/web-*.svg and the generated tables in
docs/web-image-quality.md (between BEGIN/END markers).
"""
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs/web-image-quality.md"
IMG = ROOT / "docs/img"

# Reference categorical palette, fixed order (dataviz palette.md).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT2, GRID = "#666666", "#e6e6e6"
CATEGORIES = ["e-commerce", "news", "social", "education", "culture", "government & travel"]
FORMATS = ["jpeg", "webp", "avif", "png", "gif"]
CONTINENTS = ["Africa", "Asia", "Europe", "North America", "Oceania", "South America"]
SIZE_BINS = [(32, 200, "32–199 px"), (200, 500, "200–499 px"), (500, 1000, "500–999 px"),
             (1000, 2000, "1000–1999 px"), (2000, 10 ** 6, "2000 px and up")]
RASTER = set(FORMATS) | {"jxl"}


def cat(r):
    return "government & travel" if r["category"] in ("government", "travel") else r["category"]


def size_bin(r):
    side = max(r["w"], r["h"])
    for lo, hi, name in SIZE_BINS:
        if lo <= side < hi:
            return name
    return None


def webp_q(qindex, cal):
    """cwebp -q that produces this VP8 base qindex (piecewise-linear inverse of the calibration)."""
    pts = sorted((v, int(q)) for q, v in cal.items())  # qindex ascending -> q descending
    for (i0, q0), (i1, q1) in zip(pts, pts[1:]):
        if i0 <= qindex <= i1:
            return q0 if i1 == i0 else q0 + (q1 - q0) * (qindex - i0) / (i1 - i0)
    return None


def load():
    rows = [json.loads(l) for l in (ROOT / "results/web_images.jsonl").read_text().splitlines() if l.strip()]
    pages = [json.loads(l) for l in (ROOT / "results/web_pages.jsonl").read_text().splitlines() if l.strip()]
    cal = json.loads((ROOT / "web/webp_q_calibration.json").read_text())["q_to_qindex"]
    imgs, seen = [], set()
    for r in rows:
        if r.get("status") != 200 or r.get("format") not in RASTER or not r.get("w") or not r.get("h"):
            continue
        if min(r["w"], r["h"]) < 32:  # tracking pixels, icons, spacers
            continue
        key = (r["site"], r["url"])
        if key in seen:
            continue
        seen.add(key)
        r["cat"] = cat(r)
        r["bin"] = size_bin(r)
        r["side"] = max(r["w"], r["h"])
        r["mp"] = r["w"] * r["h"] / 1e6
        if r.get("vp8_qindex") is not None:
            r["webp_q"] = webp_q(r["vp8_qindex"], cal)
        imgs.append(r)
    return rows, pages, imgs


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "–"


def f1(x, fmt="{:.0f}"):
    return fmt.format(x) if x is not None else "–"


def group_table(imgs, key, order, label):
    """Each site counts once: per-site medians and format shares, then the median (quality,
    bits/pixel) or mean (shares) over the sites in the group. A few sites with many images
    would otherwise decide a group on their own."""
    L = [f"| {label} | sites | images | JPEG | WebP | AVIF | PNG | GIF | JPEG quality | sites with median JPEG ≥ q85 | "
         "WebP quality | bits/pixel (JPEG / WebP / AVIF) | progressive JPEG |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in order:
        xs = [r for r in imgs if key(r) == g]
        if not xs:
            continue
        by = defaultdict(list)
        for r in xs:
            by[r["site"]].append(r)
        share = {f: statistics.mean(sum(r["format"] == f for r in v) / len(v) for v in by.values()) for f in FORMATS}
        jq = [med([r.get("jpeg_q") for r in v if r["format"] == "jpeg"]) for v in by.values()]
        jq = [q for q in jq if q is not None]
        wq = [med([r.get("webp_q") for r in v if r.get("webp") == "lossy"]) for v in by.values()]
        bpp = {}
        for f in ("jpeg", "webp", "avif"):
            per = [med([r["bpp"] for r in v if r["format"] == f and (f != "webp" or r.get("webp") == "lossy")])
                   for v in by.values()]
            bpp[f] = med(per)
        prog = [statistics.mean(bool(r.get("progressive")) for r in v if r["format"] == "jpeg")
                for v in by.values() if any(r["format"] == "jpeg" for r in v)]
        L.append(f"| {g} | {len(by)} | {len(xs)} | "
                 + " | ".join(f"{100 * share[f]:.0f}%" for f in FORMATS)
                 + f" | {f1(med(jq))} | {sum(q >= 85 for q in jq)} of {len(jq)} | {f1(med(wq))} | "
                 + " / ".join(f1(bpp[f], "{:.2f}") for f in ("jpeg", "webp", "avif"))
                 + f" | {f1(100 * statistics.mean(prog) if prog else None)}% |")
    return "\n".join(L) + "\n"


def site_table(imgs, sites):
    L = ["| site | category | country | images | formats | JPEG quality, median | bits/pixel, median | "
         "largest image (px) |", "|---|---|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in imgs:
        by[r["site"]].append(r)
    for s in sites:
        xs = by.get(s["url"], [])
        host = s["url"].split("/")[2].removeprefix("www.")
        if not xs:
            L.append(f"| {host} | {s['category']} | {s['country']} | 0 | – | – | – | – |")
            continue
        fc = Counter(r["format"] for r in xs)
        fmts = ", ".join(f"{f} {c}" for f, c in fc.most_common())
        jq = med([r.get("jpeg_q") for r in xs if r["format"] == "jpeg"])
        big = max(xs, key=lambda r: r["w"] * r["h"])
        L.append(f"| {host} | {s['category']} | {s['country']} | {len(xs)} | {fmts} | {f1(jq)} | "
                 f"{med([r['bpp'] for r in xs]):.2f} | {big['w']}×{big['h']} |")
    return "\n".join(L) + "\n"


def scan_table(imgs):
    jp = [r for r in imgs if r["format"] == "jpeg"]
    c = Counter(r.get("scans") for r in jp if r.get("progressive"))
    L = ["| scans in a progressive JPEG | images | share of progressive JPEGs |", "|---|---|---|"]
    tot = sum(c.values())
    for k, v in sorted(c.items(), key=lambda kv: (kv[0] is None, kv[0])):
        L.append(f"| {k} | {v} | {pct(v, tot)} |")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------- charts
def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def binned_median(xs, ys, edges):
    out = []
    for lo, hi in zip(edges, edges[1:]):
        v = [y for x, y in zip(xs, ys) if lo <= x < hi]
        if len(v) >= 5:
            out.append((math.sqrt(lo * hi), statistics.median(v)))
    return out


def chart_jpeg_q(imgs, path):
    from bench.rng import Rng
    rng = Rng(20261216)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    jp = [r for r in imgs if r["format"] == "jpeg" and r.get("jpeg_q")]
    # Small fixed jitter: qualities are whole numbers and many images share one.
    jit = {id(r): (r["side"] * math.exp(0.06 * (rng.uniform() - 0.5)), r["jpeg_q"] + 1.2 * (rng.uniform() - 0.5))
           for r in jp}
    for i, c in enumerate(CATEGORIES):
        xs = [r for r in jp if r["cat"] == c]
        ax.scatter([jit[id(r)][0] for r in xs], [jit[id(r)][1] for r in xs], s=10, color=SERIES[i], alpha=0.5,
                   edgecolors="none", label=c)
    # Each site counts once: median over the sites' own medians in each size band.
    edges = [32, 100, 200, 350, 500, 750, 1000, 1500, 2000, 3000, 8000]
    line = []
    for lo, hi in zip(edges, edges[1:]):
        per = defaultdict(list)
        for r in jp:
            if lo <= r["side"] < hi:
                per[r["site"]].append(r["jpeg_q"])
        if len(per) >= 4:
            line.append((math.sqrt(lo * hi), statistics.median(statistics.median(v) for v in per.values())))
    ax.plot([x for x, _ in line], [y for _, y in line], color="#191919", linewidth=2,
            label="median over sites")
    ax.axhline(85, color=TEXT2, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(20000, 82, "q85: lower end\nof the main study", color=TEXT2, fontsize=8, ha="right", va="top")
    ax.set_xscale("log")
    ax.set_xlabel("longest side of the image (pixels, log scale)", color=TEXT2)
    ax.set_ylabel("estimated JPEG quality (IJG scale)", color=TEXT2)
    ax.set_ylim(0, 101)
    style(ax)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_bpp(imgs, path):
    fig, ax = plt.subplots(figsize=(8, 4.6))
    edges = [1e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7, 1e8]
    for i, f in enumerate(["jpeg", "webp", "avif", "png"]):
        xs = [r for r in imgs if r["format"] == f and (f != "webp" or r.get("webp") == "lossy")]
        if not xs:
            continue
        px = [r["w"] * r["h"] for r in xs]
        ax.scatter(px, [r["bpp"] for r in xs], s=8, color=SERIES[i], alpha=0.3, edgecolors="none")
        m = binned_median(px, [r["bpp"] for r in xs], edges)
        label = {"jpeg": "JPEG", "webp": "WebP (lossy)", "avif": "AVIF", "png": "PNG"}[f]
        ax.plot([x for x, _ in m], [y for _, y in m], color=SERIES[i], linewidth=2, label=f"{label} median")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("pixels in the image (log scale)", color=TEXT2)
    ax.set_ylabel("bits per pixel (log scale)", color=TEXT2)
    style(ax)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_formats(imgs, path, key, order, title):
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(order) + 1.2))
    ys = list(range(len(order)))[::-1]
    for y, g in zip(ys, order):
        xs = [r for r in imgs if key(r) == g]
        by = defaultdict(list)
        for r in xs:
            by[r["site"]].append(r)
        n = len(by)
        left = 0.0
        for i, f in enumerate(FORMATS):
            share = statistics.mean(sum(r["format"] == f for r in v) / len(v) for v in by.values()) if n else 0
            if share:
                ax.barh(y, share, left=left, color=SERIES[i], edgecolor="white", linewidth=2, height=0.62,
                        label=f.upper() if y == ys[0] else None)
            left += share
        ax.text(1.01, y, f"{n} sites", va="center", fontsize=8, color=TEXT2)
    ax.set_yticks(ys)
    ax.set_yticklabels(order)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel(title, color=TEXT2)
    style(ax)
    ax.grid(False)
    handles = [matplotlib.patches.Patch(color=SERIES[i], label=f.upper()) for i, f in enumerate(FORMATS)]
    ax.legend(handles=handles, frameon=False, fontsize=8, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------------------- main
def fill(blocks):
    if not DOC.exists():
        return
    text = DOC.read_text()
    for k, body in blocks.items():
        a, b = f"<!-- BEGIN {k} -->", f"<!-- END {k} -->"
        if a in text:
            pre, rest = text.split(a)
            _, post = rest.split(b)
            text = pre + a + "\n" + body + b + post
    DOC.write_text(text)


def main():
    rows, pages, imgs = load()
    sites = json.loads((ROOT / "web/sites.json").read_text())
    IMG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "svg.fonttype": "none"})
    chart_jpeg_q(imgs, IMG / "web-jpeg-quality-vs-size.svg")
    chart_bpp(imgs, IMG / "web-bpp-vs-size.svg")
    chart_formats(imgs, IMG / "web-formats-by-category.svg", lambda r: r["cat"], CATEGORIES, "share of images by format (each site counts once)")
    chart_formats(imgs, IMG / "web-formats-by-size.svg", lambda r: r["bin"], [b[2] for b in SIZE_BINS],
                  "share of images by format, by longest side (each site counts once)")

    reached = {r["site"] for r in imgs}
    status = Counter(str(r.get("status")) for r in rows)
    cov = (f"- Sites: {len(sites)}; sites with at least one measured image: {len(reached)}.\n"
           f"- Image URLs requested: {len(rows)}; HTTP status: "
           + ", ".join(f"{k} {v}" for k, v in status.most_common(6)) + ".\n"
           f"- Measured raster images (at least 32 px on each side, one copy per URL and site): {len(imgs)}.\n")
    summary = {"sites": len(sites), "sites_with_images": len(reached), "images": len(imgs),
               "by_format": dict(Counter(r["format"] for r in imgs))}
    (ROOT / "results/web_summary.json").write_text(json.dumps(summary, indent=1))
    fill({
        "coverage": cov,
        "by-size": group_table(imgs, lambda r: r["bin"], [b[2] for b in SIZE_BINS], "longest side"),
        "by-category": group_table(imgs, lambda r: r["cat"], CATEGORIES, "category"),
        "by-continent": group_table(imgs, lambda r: r["continent"], CONTINENTS, "continent"),
        "scans": scan_table(imgs),
        "sites": site_table(imgs, sites),
    })
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
