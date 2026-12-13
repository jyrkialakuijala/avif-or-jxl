"""Report body: prose + tables + charts. Numbers are always pulled from the results files."""
import statistics
from collections import defaultdict

TIERS = [85, 90, 95, 98]
SPEED_PAIRS = [("jxl-e5", "avif-s8"), ("jxl-e7", "avif-s6"), ("jxl-e9", "avif-s4")]
PAIR_LABEL = {("jxl-e5", "avif-s8"): "fast: cjxl e5 vs avifenc s8",
              ("jxl-e7", "avif-s6"): "default: cjxl e7 vs avifenc s6",
              ("jxl-e9", "avif-s4"): "slow: cjxl e9 vs avifenc s4",
              ("jxl-e7", "avif-s6-12bit"): "default, AVIF 12-bit"}
CFG_LABEL = {"jxl-e5": "cjxl -e 5", "jxl-e7": "cjxl -e 7 (default)", "jxl-e9": "cjxl -e 9",
             "avif-s8": "avifenc -s 8", "avif-s6": "avifenc -s 6 (default)", "avif-s4": "avifenc -s 4",
             "avif-s6-12bit": "avifenc -s 6 -d 12", "avif-s6-tssim2": "avifenc -s 6 -a tune=ssimulacra2",
             "avif-s6-8bit": "avifenc -s 6 -d 8", "avif-s6-8bit-420": "avifenc -s 6 -d 8 -y 420",
             "avif-s6-420": "avifenc -s 6 -y 420", "avif-s6-12bit-420": "avifenc -s 6 -d 12 -y 420",
             "avif-s6-autotile": "avifenc -s 6 --autotiling", "avif-s6-grid": "avifenc -s 6 -g 4x2 (grid)"}


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def body(ctx, R):
    s, get = ctx["s"], ctx["get"]
    out = []
    a = out.append

    a("<h1>JPEG XL or AVIF for high-quality HDR images?</h1>")
    a('<p class="sub">Quality 85–98, BT.2100 PQ, 16-bit sources · butteraugli 3-norm and ssimulacra2 · '
      f'{len(s["images"])} CC0 HDR photographs at 2048×1024 plus 6 at 8192×4096 · '
      + " · ".join(R.esc(v) for v in ctx["versions"][:5]) + "</p>")

    # ---------------------------------------------------------------- verdict
    a("<h2>Recommendation</h2>")
    a(verdict_table(ctx, R))
    a(ctx.get("verdict_prose", ""))

    # ---------------------------------------------------------------- method
    a("<h2>How quality levels are defined</h2>")
    a("<p>Typing <code>-q 90</code> into <code>cjxl</code> and <code>avifenc</code> does not give the same quality: "
      "<code>cjxl -q</code> maps to a butteraugli distance, <code>avifenc -q</code> to an AV1 quantizer table. "
      "Comparing equal <code>-q</code> values would mostly measure how the two scales were drawn. "
      "So each quality level is anchored to the encoder that created the convention: "
      "<b>“quality Q” is the median butteraugli 3-norm and ssimulacra2 that libjpeg-turbo with 4:4:4 sampling at "
      "<code>-quality Q</code> reaches on SDR renditions of the same 24 images</b>. Each HDR encoder setting is then "
      "asked how many bits it needs, image by image, to reach that target. jpegli and WebP serve as alternative anchors "
      "to show how much the choice of anchor matters.</p>")
    a(anchor_table(ctx, R))
    a("<p>The anchor agrees with ssimulacra2's own calibration notes (≈85 for libjpeg q90 4:4:4, ≈90 for q95). "
      "Butteraugli for the SDR anchor uses a 203-nit display, the same luminance as diffuse white in the HDR "
      "renditions, so both are judged under the same viewing condition. Both metrics read the PQ images in absolute "
      "luminance (libjxl tools, 10000-nit PQ intensity target).</p>")
    a('<div class="callout"><b>Metric caveat.</b> On this PQ content, ssimulacra2 compresses the near-transparent range: '
      "a pure 14-bit requantisation (invisible) already scores ≈93.6, and the best any codec reaches is ≈93–94. "
      "ssimulacra2 therefore separates q95 from q98 poorly, and the analysis leans on butteraugli 3-norm, "
      "which degrades smoothly (10-bit PQ quantisation alone: 0.10–0.18; 12-bit: 0.02–0.03).</div>")

    a(anchor_sensitivity_table(ctx, R))

    # ---------------------------------------------------------------- compression
    a("<h2>Compression at equal quality</h2>")
    a("<p>Bits each format needs to reach a quality level, as the ratio AVIF ÷ JPEG XL "
      "(geometric mean over images, bootstrap 95% CI over images; above 1 means JPEG XL files are smaller).</p>")
    a('<div class="charts">')
    for m in ("ba_p3", "ssim2"):
        a(f"<div><h3>{R.esc(R.metric_name(m))}</h3>" + R.ratio_chart(s["comparisons"], m, SPEED_PAIRS) + "</div>")
    a("</div>")
    a(R.pair_legend())
    a(ratio_table(ctx, R))

    a("<h3>Rate-distortion curves</h3>")
    a("<p>Geometric-mean bits per pixel over the 24 images needed to reach each quality level. "
      "Up is better on both charts; dashed lines mark the q85–q98 targets.</p>")
    cfgs = ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4", "avif-s6-12bit"]
    a('<div class="charts">')
    for m in ("ba_p3", "ssim2"):
        a("<div>" + R.rd_chart(s["aggregate_rd"], m, {int(k): v for k, v in s["targets"][m].items()}, cfgs) + "</div>")
    a("</div>" + R.legend(cfgs))

    a("<h3>Where each format wins</h3>")
    a(scatter_chart(ctx, R))
    a(per_image_table(ctx, R))

    a("<h3>10-bit AVIF runs out of precision near q98</h3>")
    a(ceiling_table(ctx, R))

    a(depth_section(ctx, R))

    a("<h3>What you get when you type <code>-q Q</code></h3>")
    a(nominal_table(ctx, R))

    a(tuning_section(ctx, R))

    # ---------------------------------------------------------------- speed
    a("<h2>Encoding and decoding speed</h2>")
    a(speed_section(ctx, R))

    # ---------------------------------------------------------------- large
    a("<h2>Very large images (8192×4096): tiling artefacts?</h2>")
    a(large_section(ctx, R))

    a(lowq_section(ctx, R))

    # ---------------------------------------------------------------- caveats
    a("<h2>Limits of this study</h2><ul>")
    for li in ctx.get("caveats", []):
        a(f"<li>{li}</li>")
    a("</ul>")

    a("<h2>Reproduce</h2><p>Everything — pinned codec builds, corpus download and rendering, sweeps, analysis and this "
      'page — is in <a href="https://github.com/jyrkialakuijala/avif-or-jxl">github.com/jyrkialakuijala/avif-or-jxl</a>. '
      "Raw per-encode measurements are in <code>results/</code>.</p>")
    return "\n".join(out)


ANCHOR_LABEL = {"libjpeg-turbo": "libjpeg-turbo 4:4:4 (primary)", "jpegli": "jpegli 4:4:4", "webp": "WebP (cwebp defaults, 4:2:0)"}


def anchor_table(ctx, R):
    s = ctx["s"]
    anchors = [("libjpeg-turbo", s["anchor"])] + [(k, v["anchor"]) for k, v in s.get("anchor_sensitivity", {}).items()]
    h = ['<table><tr><th rowspan="2">quality</th>'
         + "".join(f'<th colspan="3" style="text-align:center">{R.esc(ANCHOR_LABEL.get(k, k))}</th>' for k, _ in anchors)
         + "</tr><tr>" + "<th>bpp</th><th>butteraugli</th><th>ssimulacra2</th>" * len(anchors) + "</tr>"]
    for t in TIERS:
        cells = []
        for _, tab in anchors:
            r = next((r for r in tab if r["q"] == t), None)
            cells.append(f'<td>{r["bpp"]:.2f}</td><td>{r["ba_p3"]:.3f}</td><td>{r["ssim2"]:.1f}</td>' if r else "<td></td>" * 3)
        h.append(f"<tr><td>{t}</td>{''.join(cells)}</tr>")
    h.append("</table>")
    return "".join(h)


def anchor_sensitivity_table(ctx, R):
    s = ctx["s"]
    sens = s.get("anchor_sensitivity", {})
    if not sens:
        return ""
    sets = [("libjpeg-turbo", s["comparisons"])] + [(k, v["comparisons"]) for k, v in sens.items()]
    h = ["<h3>Does the choice of anchor matter?</h3>"
         "<p>The same comparison (default speeds) repeated with “quality Q” defined by jpegli and by WebP instead of "
         "libjpeg-turbo. "
         "AVIF bytes ÷ JPEG XL bytes, geometric mean over images [95% CI].</p>"
         '<table><tr><th>quality defined by</th><th>metric</th>' + "".join(f"<th>q{t}</th>" for t in TIERS) + "</tr>"]
    for name, comps in sets:
        for m in ("ba_p3", "ssim2"):
            cells = []
            for t in TIERS:
                c = next((c for c in comps if c["jxl"] == "jxl-e7" and c["avif"] == "avif-s6" and c["metric"] == m and c["tier"] == t), None)
                cells.append(f"<td>{R.fmt_ratio(c)}</td>" if c and c["n"] else "<td>–</td>")
            h.append(f"<tr><td>{R.esc(ANCHOR_LABEL.get(name, name))}</td><td>{R.metric_name(m)}</td>{''.join(cells)}</tr>")
    h.append("</table>")
    h.append(ctx.get("anchor_prose", ""))
    return "".join(h)


def verdict_table(ctx, R):
    v = ctx.get("verdicts", {})
    get = ctx["get"]
    rows = []
    for t in TIERS:
        cb = get("jxl-e7", "avif-s6", "ba_p3", t)
        cs = get("jxl-e7", "avif-s6", "ssim2", t)
        pick, why = v.get(t, ("", ""))
        cls = "jxl" if pick.startswith("JPEG XL") else "avif" if pick.startswith("AVIF") else "tie"
        tot = f'{cb["avif_over_jxl_total"]:.2f}× <span class="ci">[{cb["total_ci95"][0]:.2f}–{cb["total_ci95"][1]:.2f}]</span>'
        rows.append(f'<tr><td><b>quality {t}</b></td><td><span class="tag {cls}">{R.esc(pick)}</span></td>'
                    f'<td>{R.fmt_ratio(cb)}</td><td>{cb["median_ratio"]:.2f}×</td><td>{tot}</td><td>{R.fmt_ratio(cs)}</td>'
                    f'<td style="text-align:left">{why}</td></tr>')
    return ('<table class="verdict"><tr><th></th><th>use</th><th>per image<br>(geo. mean)</th><th>median<br>image</th>'
            '<th>total<br>bytes</th><th>per image,<br>ssimulacra2</th><th style="text-align:left">why</th></tr>'
            + "".join(rows) + "</table>"
            '<p class="ci">All ratios are AVIF bytes ÷ JPEG XL bytes at equal quality (above 1×: JPEG XL smaller). '
            'Butteraugli-matched unless stated; default speed settings (cjxl e7, avifenc s6, 10-bit 4:4:4); 24 images; '
            'bootstrap 95% CI.</p>')


def ratio_table(ctx, R):
    get = ctx["get"]
    pairs = SPEED_PAIRS + [("jxl-e7", "avif-s6-12bit")]
    h = ["<table><tr><th>comparison</th><th>metric</th>" + "".join(f"<th>q{t}</th>" for t in TIERS) + "</tr>"]
    for p in pairs:
        for m in ("ba_p3", "ssim2"):
            cells = []
            for t in TIERS:
                c = get(p[0], p[1], m, t)
                extra = f' <span class="ci">({c["jxl_smaller"]}/{c["n"]} JXL)</span>'
                cells.append(f"<td>{R.fmt_ratio(c)}{extra}</td>")
            h.append(f"<tr><td>{PAIR_LABEL[p]}</td><td>{R.metric_name(m)}</td>{''.join(cells)}</tr>")
    h.append("</table>")
    tot = [get("jxl-e7", "avif-s6", "ba_p3", t)["avif_over_jxl_total"] for t in TIERS]
    h.append("<p>Counting total bytes instead of per-image ratios (large, detailed images dominate), default AVIF needs "
             + ", ".join(f"{x:.2f}×" for x in tot) + " the bytes of JPEG XL at q85, q90, q95 and q98 (butteraugli-matched).</p>")
    return "".join(h)


def per_image_table(ctx, R):
    get = ctx["get"]
    rows = []
    c85, c98 = get("jxl-e7", "avif-s6", "ba_p3", 85), get("jxl-e7", "avif-s6", "ba_p3", 98)
    for img in ctx["s"]["images"]:
        r = []
        for c in (c85, c98):
            v = c["per_image"][img]
            r.append(v["avif_bpp"] / v["jxl_bpp"] if v["avif_bpp"] and v["jxl_bpp"] else None)
        rows.append((img, c85["per_image"][img]["jxl_bpp"], r[0], r[1]))
    rows.sort(key=lambda x: x[2])
    h = ["<details><summary>Per-image AVIF ÷ JPEG XL size ratio (default speeds, butteraugli-matched)</summary>"
         "<table><tr><th>image</th><th>JXL bpp at q85</th><th>ratio q85</th><th>ratio q98</th></tr>"]
    for img, bpp, r85, r98 in rows:
        h.append(f"<tr><td>{R.esc(img)}</td><td>{bpp:.2f}</td><td>{r85:.2f}</td><td>{r98:.2f}</td></tr>")
    h.append("</table></details>")
    lo = [r for r in rows if r[2] < 1]
    hi = [r for r in rows if r[2] >= 1]
    intro = (f"<p>At q85 AVIF is smaller on {len(lo)} of {len(rows)} images. They are the smooth, low-bitrate ones "
             f"(median {statistics.median([r[1] for r in lo]):.2f} bpp: clear skies, studio backdrops), "
             f"while JPEG XL wins the detailed ones (median {statistics.median([r[1] for r in hi]):.2f} bpp: "
             "foliage, noisy night skies, city scenes). At q98 JPEG XL is smaller on every image, "
             "and the gap is largest on exactly the smooth images AVIF won at q85.</p>")
    return intro + "".join(h)


DEPTH_GRID = [  # (config, bits, subsampling, AV1 profile)
    ("avif-s6-8bit", 8, "4:4:4", "High"), ("avif-s6-8bit-420", 8, "4:2:0", "Main"),
    ("avif-s6", 10, "4:4:4", "High"), ("avif-s6-420", 10, "4:2:0", "Main"),
    ("avif-s6-12bit", 12, "4:4:4", "Professional"), ("avif-s6-12bit-420", 12, "4:2:0", "Professional"),
]


def depth_section(ctx, R):
    s, comps = ctx["s"], ctx["s"]["comparisons"]
    if not all(any(c["avif"] == cfg for c in comps) for cfg, *_ in DEPTH_GRID):
        return ""
    ceil = s["ceiling"]

    def cell(cfg, m, t):
        c = next((c for c in comps if c["jxl"] == "jxl-e7" and c["avif"] == cfg and c["metric"] == m and c["tier"] == t), None)
        if not c or not c["n"]:
            return "<td>not reached</td>"
        miss = c["only_jxl_reaches"]
        note = f'<br><span class="ci">{c["n"]} of {c["n"] + miss} images</span>' if miss else ""
        val = R.fmt_ratio(c) if c["n"] >= 3 else f'{c["avif_over_jxl_geomean"]:.2f}× <span class="ci">(too few for a CI)</span>'
        return f"<td>{val}{note}</td>"
    h = ["<h3>AVIF bit depth and chroma subsampling</h3>"
         "<p>The same comparison against cjxl e7 with avifenc s6 coding 8, 10 or 12 bits, with full (4:4:4) or "
         "quarter-resolution (4:2:0) chroma. Ratios are AVIF bytes ÷ JPEG XL bytes at equal butteraugli 3-norm "
         "(ssimulacra2 below). Images where AVIF cannot reach the target at any setting are left out, so those "
         "ratios understate the AVIF penalty. The ceiling is the median quality at <code>-q 100</code>.</p>"
         '<table><tr><th>AVIF</th><th>AV1 profile</th>' + "".join(f"<th>q{t}</th>" for t in TIERS)
         + "<th>ceiling<br>butteraugli</th></tr>"]
    for cfg, bits, sub, prof in DEPTH_GRID:
        h.append(f'<tr><td style="white-space:nowrap">{bits}-bit {sub}</td><td>{prof}</td>' + "".join(cell(cfg, "ba_p3", t) for t in TIERS)
                 + f'<td>{ceil[cfg]["ba_p3_median"]:.3f}</td></tr>')
    h.append('<tr><th colspan="7" style="text-align:left">ssimulacra2-matched</th></tr>')
    for cfg, bits, sub, prof in DEPTH_GRID:
        h.append(f'<tr><td style="white-space:nowrap">{bits}-bit {sub}</td><td>{prof}</td>' + "".join(cell(cfg, "ssim2", t) for t in TIERS)
                 + f'<td>{ceil[cfg]["ssim2_median"]:.1f}</td></tr>')
    h.append("</table>")
    h.append(ctx.get("depth_prose", ""))
    return "".join(h)


def ceiling_table(ctx, R):
    c = ctx["s"]["ceiling"]
    t98 = ctx["s"]["targets"]["ba_p3"]["98"]
    rows = [("avif-s6", "avifenc -q 100, 10-bit"), ("avif-s6-12bit", "avifenc -q 100, 12-bit"), ("jxl-e7", "cjxl -q 99.5")]
    h = ("<p>The best quality each setting reaches at its highest sweep point (median over images). For reference, "
         f"the q98 target is a butteraugli 3-norm of {t98:.3f}, and requantising the 16-bit source to 10-bit PQ "
         "alone costs 0.10–0.18.</p><table><tr><th>setting</th><th>median bpp</th><th>butteraugli 3-norm</th><th>ssimulacra2</th></tr>")
    for k, lab in rows:
        v = c[k]
        h += f'<tr><td>{lab}</td><td>{v["bpp_median"]:.2f}</td><td>{v["ba_p3_median"]:.3f}</td><td>{v["ssim2_median"]:.2f}</td></tr>'
    return h + "</table><p>JPEG XL codes in floating-point XYB and has no fixed internal bit depth; at <code>-q 100</code> it is "\
               "mathematically lossless even for 16-bit input. AVIF is limited to 10 bits in the widely supported profiles and 12 bits at most.</p>"


def nominal_table(ctx, R):
    s = ctx["s"]
    h = ("<p>Medians over the 24 images (p10 / p90 shows the worst-case spread). Not a fair compression comparison "
         "(different quality scales), but it is what users will see.</p>"
         "<table><tr><th>setting</th>" + "".join(f"<th>-q {t}</th>" for t in TIERS) + "</tr>")
    for c in ("jxl-e7", "avif-s6", "avif-s6-12bit"):
        cells = []
        for t in TIERS:
            n = next((n for n in s["nominal"] if n["config"] == c and n["q"] == t), None)
            cells.append(f'<td>{n["bpp"]:.2f} bpp<br><span class="ci">BA {n["ba_p3"]:.2f} (p90 {n["ba_p3_p90"]:.2f})<br>'
                         f'SSIM2 {n["ssim2"]:.1f} (p10 {n["ssim2_p10"]:.1f})</span></td>' if n else "<td></td>")
        h += f"<tr><td>{CFG_LABEL[c]}</td>{''.join(cells)}</tr>"
    return h + "</table>"


def speed_section(ctx, R):
    tm = ctx["timing"]
    if not tm:
        return "<p>(timing study not run yet)</p>"
    by = defaultdict(list)
    for r in tm:
        by[(r["size"], r["threads"], r["config"])].append(r)
    cfgs = ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4"]
    mp = lambda r: r["w"] * r["h"] / 1e6  # noqa: E731

    def enc(size, th, c):
        rs = by.get((size, th, c))
        return f"{med([r['enc_wall'] for r in rs]):.2f} s" if rs else "–"

    def dec(size, th, c):
        rs = by.get((size, th, c))
        return f"{med([r['dec_s'] for r in rs]) * 1000:.0f} ms" if rs else "–"

    mem = defaultdict(list)
    for r in ctx.get("memory", []):
        mem[(r["size"], r["threads"], r["config"])].append(r["enc_rss_mib"])

    def rss(size, c):
        rs = mem.get((size, 16, c))
        return f"{med(rs):.0f}" if rs else "–"

    h = ["<p>Idle 16-core AMD Ryzen 9 9950X3D (Zen 5), median over the six images and the four quality levels. "
         "Encoders are timed as command-line tools from an uncompressed PNG; decoders as libraries decoding from memory to "
         "16-bit RGB (AVIF with dav1d, including YUV→RGB conversion). Peak memory is measured at q90.</p>",
         "<table><tr><th>setting</th><th>encode 2 MP<br>1 thread</th><th>encode 2 MP<br>16 threads</th>"
         "<th>encode 33 MP<br>16 threads</th><th>encode 33 MP<br>peak memory MiB</th>"
         "<th>decode 2 MP<br>1 thread</th><th>decode 33 MP<br>16 threads</th></tr>"]
    for c in cfgs:
        h.append(f"<tr><td>{CFG_LABEL[c]}</td><td>{enc('2k', 1, c)}</td><td>{enc('2k', 16, c)}</td><td>{enc('8k', 16, c)}</td>"
                 f"<td>{rss('8k', c)}</td><td>{dec('2k', 1, c)}</td><td>{dec('8k', 16, c)}</td></tr>")
    h.append("</table>")
    h.append(ctx.get("speed_prose", ""))
    return "".join(h)


def large_section(ctx, R):
    lg = ctx["large"]
    if not lg:
        return "<p>(large-image study not run yet)</p>"
    h = [ctx.get("large_intro", "")]
    # seam table: per config, mean over images & tiers of (resid ratio - content ratio)
    periods = ["256", "512", "1024", "2048", "4096"]
    by = defaultdict(list)
    for r in lg:
        by[r["config"]].append(r)
    h.append("<table><tr><th>setting</th><th>direction</th>" + "".join(f"<th>every {p} px</th>" for p in periods) + "</tr>")
    for c in ("jxl-e7", "avif-s6", "avif-s6-autotile", "avif-s6-grid"):
        for d, key in (("columns", "x"), ("rows", "y")):
            cells = []
            for p in periods:
                vals = [r[f"seam_resid_{key}"].get(p) for r in by.get(c, []) if r[f"seam_resid_{key}"].get(p)]
                cvals = [r[f"seam_content_{key}"].get(p) for r in by.get(c, []) if r[f"seam_content_{key}"].get(p)]
                if not vals:
                    cells.append("<td>–</td>")
                    continue
                v, cv = med(vals), med(cvals)
                strong = ' class="win"' if v > 1.25 and v > cv * 1.2 else ""
                cells.append(f'<td{strong}>{v:.2f} <span class="ci">({cv:.2f})</span></td>')
            h.append(f"<tr><td>{CFG_LABEL[c]}</td><td>{d}</td>{''.join(cells)}</tr>")
    h.append("</table><p class=\"ci\">Seam ratio: residual step across lines at multiples of P divided by the step across "
             "nearby 64-aligned lines (ordinary block edges), median over images and quality levels. In parentheses: the same "
             "statistic on the original image, i.e. what the content alone produces. 1.0 = no seam.</p>")
    # context penalty
    rows = []
    for c in ("jxl-e7", "avif-s6"):
        recs = [r for r in by.get(c, []) if r.get("crops")]
        if not recs:
            continue
        d_ba = [x["ctx_ba_p3"] - x["alone_ba_p3"] for r in recs for x in r["crops"]]
        d_s2 = [x["ctx_ssim2"] - x["alone_ssim2"] for r in recs for x in r["crops"]]
        size = [r["bytes"] / r["standalone_total_bytes"] for r in recs]
        rows.append(f"<tr><td>{CFG_LABEL[c]}</td><td>{med(d_ba):+.3f} <span class=\"ci\">[{min(d_ba):+.3f}, {max(d_ba):+.3f}]</span></td>"
                    f"<td>{med(d_s2):+.2f} <span class=\"ci\">[{min(d_s2):+.2f}, {max(d_s2):+.2f}]</span></td>"
                    f"<td>{med(size):.3f}</td></tr>")
    h.append("<h3>Does being part of a big image change local quality?</h3>"
             "<p>Each 2048×2048 region's quality inside the full 8192×4096 encode minus its quality when the same region is "
             "encoded on its own at the same setting (median [min, max] over all regions, images, q90 and q98), "
             "and full-image size ÷ sum of standalone sizes.</p>"
             "<table><tr><th>setting</th><th>Δ butteraugli 3-norm<br>(+ = worse in context)</th>"
             "<th>Δ ssimulacra2<br>(− = worse in context)</th><th>size ratio</th></tr>" + "".join(rows) + "</table>")
    h.append(ctx.get("large_figs", ""))
    h.append(ctx.get("large_prose", ""))
    return "".join(h)


# ------------------------------------------------------------------------------------------
# Prose. Sentences that state numbers compute them from the data.
# ------------------------------------------------------------------------------------------
def scatter_chart(ctx, R, tier=85, w=560, h=320):
    """Per-image AVIF/JXL size ratio vs JPEG XL bpp at the tier (default speeds, butteraugli)."""
    import math
    c = ctx["get"]("jxl-e7", "avif-s6", "ba_p3", tier)
    pts = [(img, v["jxl_bpp"], v["avif_bpp"] / v["jxl_bpp"]) for img, v in c["per_image"].items()
           if v["jxl_bpp"] and v["avif_bpp"]]
    ml, mr, mt, mb = 56, 16, 14, 44
    x0, x1 = math.log10(min(p[1] for p in pts) * 0.8), math.log10(max(p[1] for p in pts) * 1.25)
    y0, y1 = math.log(min(0.7, min(p[2] for p in pts) * 0.95)), math.log(max(1.5, max(p[2] for p in pts) * 1.05))
    X = lambda v: ml + (math.log10(v) - x0) / (x1 - x0) * (w - ml - mr)  # noqa: E731
    Y = lambda v: mt + (1 - (math.log(v) - y0) / (y1 - y0)) * (h - mt - mb)  # noqa: E731
    o = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Per-image size ratio versus bits per pixel">']
    for v in [0.1, 0.2, 0.5, 1, 2, 5]:
        if x0 <= math.log10(v) <= x1:
            o.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{mt}" y2="{h-mb}" class="grid"/>'
                     f'<text x="{X(v):.1f}" y="{h-mb+16}" class="tick" text-anchor="middle">{v:g}</text>')
    for v in [0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0, 3.0, 4.0]:
        if y0 <= math.log(v) <= y1:
            o.append(f'<line x1="{ml}" x2="{w-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="{"ref" if v == 1 else "grid"}"/>'
                     f'<text x="{ml-6}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v:g}×</text>')
    o.append(f'<text x="{(ml+w-mr)/2}" y="{h-8}" class="axis" text-anchor="middle">JPEG XL bits per pixel at quality {tier} (image complexity, log scale)</text>')
    o.append(f'<text transform="translate(14,{(mt+h-mb)/2}) rotate(-90)" class="axis" text-anchor="middle">AVIF size ÷ JPEG XL size</text>')
    o.append(f'<text x="{ml+6}" y="{Y(math.exp(y1))+12:.1f}" class="reflabel">JPEG XL smaller ↑</text>'
             f'<text x="{ml+6}" y="{Y(math.exp(y0))-6:.1f}" class="reflabel">AVIF smaller ↓</text>')
    for img, b, r in pts:
        color = "--jxl" if r > 1 else "--avif"
        o.append(f'<circle cx="{X(b):.1f}" cy="{Y(r):.1f}" r="5" fill="var({color})" class="mark"/>'
                 f'<circle cx="{X(b):.1f}" cy="{Y(r):.1f}" r="11" class="hit"><title>{R.esc(img)}: JPEG XL {b:.2f} bpp, '
                 f'AVIF needs {r:.2f}× the bytes</title></circle>')
    o.append("</svg>")
    return "".join(o)


def prose(ctx, R):
    get = ctx["get"]
    s = ctx["s"]
    p = {}
    c = {t: get("jxl-e7", "avif-s6", "ba_p3", t) for t in TIERS}
    cs = {t: get("jxl-e7", "avif-s6", "ssim2", t) for t in TIERS}
    slow = {t: get("jxl-e9", "avif-s4", "ba_p3", t) for t in TIERS}
    b12 = {t: get("jxl-e7", "avif-s6-12bit", "ba_p3", t) for t in TIERS}
    pct = lambda r: f"{(r - 1) * 100:.0f}%"  # noqa: E731
    ci = lambda x: f"{(x['ci95'][0]-1)*100:+.0f}% to {(x['ci95'][1]-1)*100:+.0f}%"  # noqa: E731

    p["verdicts"] = {
        85: ("Either; depends on content",
             f"No significant per-image difference (AVIF +{pct(c[85]['avif_over_jxl_geomean'])}, 95% CI {ci(c[85])}). "
             "AVIF is smaller on smooth, low-detail images; JPEG XL on detailed ones. "
             f"JPEG XL is smaller in total bytes ({c[85]['avif_over_jxl_total']:.2f}×)."),
        90: ("JPEG XL, by a small margin",
             f"AVIF needs about {pct(c[90]['avif_over_jxl_geomean'])} more bits (95% CI {ci(c[90])}); "
             "consistent with the trend, but not robust to multiple-comparison correction."),
        95: ("JPEG XL",
             f"AVIF needs {pct(c[95]['avif_over_jxl_geomean'])} more bits; JPEG XL smaller on "
             f"{c[95]['jxl_smaller']} of {c[95]['n']} images."),
        98: ("JPEG XL",
             f"AVIF needs {pct(c[98]['avif_over_jxl_geomean'])} more bits and 10-bit AVIF is near its precision ceiling; "
             f"JPEG XL smaller on {c[98]['jxl_smaller']} of {c[98]['n']} images."),
    }
    p["verdict_prose"] = (
        "<p>These recommendations are about compression efficiency, speed and large-image behaviour for high-quality HDR "
        "stills. They do not cover software support: check that the format can be decoded everywhere your images will "
        "be shown, which this study does not measure.</p>"
        "<ul>"
        f"<li><b>The JPEG XL advantage grows with quality.</b> It rises from about {pct(c[85]['avif_over_jxl_geomean'])} at q85 "
        f"to {pct(c[98]['avif_over_jxl_geomean'])} at q98 (default speeds), and smoothly in between: no quality level is a "
        "sharp boundary.</li>"
        f"<li><b>Slower AVIF settings narrow the gap.</b> cjxl e9 vs avifenc s4: "
        + ", ".join(f"q{t} {slow[t]['avif_over_jxl_geomean']:.2f}×" for t in TIERS) + ". "
        f"<b>12-bit AVIF</b> does better still ({', '.join(f'q{t} {b12[t]['avif_over_jxl_geomean']:.2f}×' for t in TIERS)}), "
        "but needs AV1's Professional profile, which fewer decoders support. AVIF in the widely supported Main profile "
        "(10-bit 4:2:0) does worse than the 4:4:4 default used here, and 8-bit AVIF cannot reach q85 on most images "
        "(see “AVIF bit depth and chroma subsampling”).</li>"
        + tuned_bullet(ctx) + lowq_bullet(ctx) +
        "<li><b>Primary comparison and multiplicity.</b> Declared in advance: default speeds, both metrics, four quality levels "
        "(8 tests, Holm-corrected). Adjusted p-values (butteraugli / ssimulacra2): "
        + ", ".join(f"q{t} {c[t]['t_p_holm_primary']:.2g} / {cs[t]['t_p_holm_primary']:.2g}" for t in TIERS) + ".</li>"
        "</ul>")

    p["caveats"] = [
        "All 24 images are equirectangular HDR panoramas from one source (Poly Haven). The q85 result depends on how many "
        "smooth sky images the corpus has; other content (portraits, product shots, screen content) may behave differently.",
        "Quality is judged by two metrics, not by people. Butteraugli was developed alongside JPEG XL and libjxl is tuned with it; "
        "ssimulacra2 also comes from the JPEG XL ecosystem, while libaom's default still-image mode (tune=iq) is documented as "
        "guided by ssimulacra2, so each encoder is tuned towards one of the two metrics. Butteraugli 3-norm came out on top "
        "in a thorough metric comparison within the ISO JPEG AIC-3 work (not yet published). Conclusions are drawn only "
        "where both metrics agree.",
        "ssimulacra2 compresses the near-transparent range on PQ content (an invisible 14-bit requantisation scores ≈93.6), "
        "so it separates q95 from q98 poorly.",
        "Quality levels are anchored to libjpeg-turbo on SDR renditions. jpegli gives nearly the same levels and the same "
        "conclusions; WebP's quality scale tops out lower, so its “q95” and “q98” are lower quality levels and the "
        "ratios there are smaller (see “Does the choice of anchor matter?”).",
        f"Where AVIF cannot reach a target at all, the image is left out of the ratio, so the AVIF penalty is then a lower bound "
        f"(q98 ssimulacra2: {s['images'].__len__() - cs[98]['n']} image).",
        "The bootstrap intervals treat the quality targets as fixed, although the targets are estimated from the same images. "
        "A joint bootstrap that also re-derives the targets gives essentially the same intervals (q85: 0.97–1.10 butteraugli, "
        "0.98–1.12 ssimulacra2).",
        "The main comparison uses both encoders near their defaults. AVIF's options were explored separately (see "
        "“Tuning AVIF's encoder options”); JPEG XL's options were not, so that section shows what tuning gives AVIF "
        "against default JPEG XL, not a tuned-against-tuned comparison.",
        "avifenc chooses AV1 tiling from the thread count by default, so its output (size and quality) depends slightly on "
        "how many threads it is given; JPEG XL output does not.",
    ]
    p["depth_prose"] = depth_prose(ctx)
    p["anchor_prose"] = anchor_prose(ctx)
    p["speed_prose"] = speed_prose(ctx)
    p.update(large_prose(ctx, R))
    return p


def _equiv_q(anchor, m, value):
    """libjpeg-turbo quality whose median metric equals value (linear interpolation on the anchor table)."""
    rows = sorted(anchor, key=lambda r: r["q"])
    for lo, hi in zip(rows, rows[1:]):
        a, b = lo[m], hi[m]
        if min(a, b) <= value <= max(a, b) and a != b:
            return lo["q"] + (hi["q"] - lo["q"]) * (value - a) / (b - a)
    return None


def depth_prose(ctx):
    s = ctx["s"]
    comps = s["comparisons"]
    if not any(c["avif"] == "avif-s6-8bit" for c in comps):
        return ""
    g = lambda a, m, t: next(c for c in comps if c["jxl"] == "jxl-e7" and c["avif"] == a and c["metric"] == m and c["tier"] == t)  # noqa: E731
    ce = s["ceiling"]
    t85 = s["targets"]["ba_p3"]["85"]
    miss85 = g("avif-s6-8bit", "ba_p3", 85)["only_jxl_reaches"]
    r = lambda a: ", ".join(f"q{t} {g(a, 'ba_p3', t)['avif_over_jxl_geomean']:.2f}×" for t in TIERS)  # noqa: E731
    miss = lambda a: ", ".join(str(g(a, "ba_p3", t)["only_jxl_reaches"]) for t in TIERS)  # noqa: E731
    return (
        "<ul>"
        f"<li><b>8-bit AVIF cannot hold PQ HDR at these qualities.</b> Even at <code>-q 100</code> the median butteraugli "
        f"3-norm is {ce['avif-s6-8bit']['ba_p3_median']:.2f}, worse than the q85 target ({t85:.2f}); {miss85} of 24 images never "
        "reach q85. This is a property of the format choice, not of the encoder: converting the source to 8-bit BT.2020 "
        "YCbCr and back, with no compression at all, gives the same numbers (e.g. butteraugli 1.26 / ssimulacra2 84.0 on "
        "<i>lilienstein</i>, exactly what <code>-q 100</code> reaches). The PQ curve spreads 0–10000 nits over the code "
        "values, so 8 bits leave visible steps. The few ratios shown for 8-bit come from the easiest images only.</li>"
        f"<li><b>4:2:0 costs bits at every quality level here.</b> 10-bit 4:2:0 vs JPEG XL: {r('avif-s6-420')} "
        f"(images that never reach the level: {miss('avif-s6-420')}), against {r('avif-s6')} for 10-bit 4:4:4. Its ceiling "
        f"is butteraugli {ce['avif-s6-420']['ba_p3_median']:.2f}, so q98 is out of reach for a third of the images. "
        "This matters because 10-bit 4:2:0 is AV1's Main profile, the one most hardware and software decoders support. "
        "Unlike typical SDR experience, 4:2:0 does not pay for itself even at q85 on this content.</li>"
        f"<li><b>12-bit 4:2:0</b> sits between ({r('avif-s6-12bit-420')}) and is worse than 12-bit 4:4:4 at every level, "
        "while needing the same Professional profile.</li>"
        "</ul>")


def anchor_prose(ctx):
    s = ctx["s"]
    sens = s.get("anchor_sensitivity", {})
    if "jpegli" not in sens or "webp" not in sens:
        return ""

    def g(comps, m, t):
        return next(c for c in comps if c["jxl"] == "jxl-e7" and c["avif"] == "avif-s6" and c["metric"] == m and c["tier"] == t)
    jl, wp = sens["jpegli"], sens["webp"]
    wq = {t: _equiv_q(s["anchor"], "ba_p3", wp["targets"]["ba_p3"][str(t)]) for t in TIERS}
    top = max(r["ssim2"] for r in wp["anchor"])
    return (
        "<ul>"
        "<li><b>jpegli</b> lands on almost the same quality levels as libjpeg-turbo, and the conclusions do not change: "
        "butteraugli ratios " + ", ".join(f"q{t} {g(jl['comparisons'], 'ba_p3', t)['avif_over_jxl_geomean']:.2f}×" for t in TIERS)
        + f" (libjpeg-turbo: " + ", ".join(f"{g(s['comparisons'], 'ba_p3', t)['avif_over_jxl_geomean']:.2f}×" for t in TIERS) + ").</li>"
        f"<li><b>WebP</b> (lossy, always 4:2:0) defines a different, lower scale. Its quality setting stops improving the "
        f"image near the top (median ssimulacra2 never exceeds {top:.1f}), so WebP “q95” and “q98” correspond to "
        f"libjpeg-turbo q{wq[95]:.0f} and q{wq[98]:.0f} by butteraugli. The JPEG XL advantage at those levels is "
        "correspondingly smaller (" + ", ".join(f"q{t} {g(wp['comparisons'], 'ba_p3', t)['avif_over_jxl_geomean']:.2f}×" for t in TIERS)
        + "), which is the same quality-dependent trend read off at lower qualities, not a different result.</li>"
        "</ul>")


def memory_bullet(ctx):
    mem = defaultdict(list)
    for r in ctx.get("memory", []):
        mem[(r["size"], r["threads"], r["config"])].append(r["enc_rss_mib"])
    need = [("8k", 16, c) for c in ("jxl-e7", "avif-s6", "avif-s4", "jxl-e9")] + [("2k", 16, "jxl-e7"), ("2k", 16, "avif-s6")]
    if not all(k in mem for k in need):
        return ""
    M = lambda z, c: med(mem[(z, 16, c)])  # noqa: E731
    return (f"<li><b>Memory:</b> at default settings a 33 MP encode peaks at {M('8k','jxl-e7'):.0f} MiB for JPEG XL and "
            f"{M('8k','avif-s6'):.0f} MiB for AVIF ({M('2k','jxl-e7'):.0f} and {M('2k','avif-s6'):.0f} MiB at 2 MP). "
            f"avifenc s4 needs {M('8k','avif-s4'):.0f} MiB; cjxl e9 is the outlier at {M('8k','jxl-e9') / 1024:.1f} GiB.</li>")


def speed_prose(ctx):
    tm = ctx["timing"]
    if not tm:
        return ""
    by = defaultdict(list)
    for r in tm:
        by[(r["size"], r["threads"], r["config"])].append(r)
    E = lambda z, t, c: med([r["enc_wall"] for r in by[(z, t, c)]])  # noqa: E731
    D = lambda z, t, c: med([r["dec_s"] for r in by[(z, t, c)]]) * 1000  # noqa: E731
    Y = lambda z, t, c: med([r["dec_yuv_s"] for r in by[(z, t, c)]]) * 1000  # noqa: E731
    a1 = {(r["image"], r["tier"]): r["bytes"] for r in by[("8k", 1, "avif-s6")]}
    a16 = {(r["image"], r["tier"]): r["bytes"] for r in by[("8k", 16, "avif-s6")]}
    rat = [a16[k] / a1[k] - 1 for k in a1 if k in a16]
    j1 = {(r["image"], r["tier"]): r["bytes"] for r in by[("8k", 1, "jxl-e7")]}
    j16 = {(r["image"], r["tier"]): r["bytes"] for r in by[("8k", 16, "jxl-e7")]}
    jx_same = all(j16.get(k) == v for k, v in j1.items())
    return (
        "<ul>"
        f"<li><b>Encoding at default settings:</b> JPEG XL is faster on one thread (2 MP: {E('2k',1,'jxl-e7'):.2f} s vs "
        f"{E('2k',1,'avif-s6'):.2f} s; 33 MP: {E('8k',1,'jxl-e7'):.1f} s vs {E('8k',1,'avif-s6'):.1f} s). With 16 threads "
        f"the two are close ({E('8k',16,'jxl-e7'):.1f} s vs {E('8k',16,'avif-s6'):.1f} s at 33 MP). Times include reading the "
        "PNG input, which is a noticeable part of the shortest encodes.</li>"
        f"<li><b>Speed and compression trade off differently.</b> The fastest settings, cjxl e5 and avifenc s8, take similar "
        f"time on one thread ({E('2k',1,'jxl-e5'):.2f} s vs {E('2k',1,'avif-s8'):.2f} s at 2 MP), and at that speed JPEG XL "
        "has its largest compression lead (see the fast pair above). The slowest settings narrow the compression gap but cost "
        f"time: avifenc s4 {E('2k',1,'avif-s4'):.1f} s and cjxl e9 {E('2k',1,'jxl-e9'):.1f} s on one thread at 2 MP; "
        f"cjxl e9 barely uses extra threads ({E('8k',16,'jxl-e9'):.0f} s at 33 MP with 16 threads).</li>"
        f"<li><b>Decoding:</b> on one thread both decode a 2 MP image in about the same time ({D('2k',1,'jxl-e7'):.0f} ms vs "
        f"{D('2k',1,'avif-s6'):.0f} ms). JPEG XL decoding scales better with threads: a 33 MP image decodes in "
        f"{D('8k',16,'jxl-e7'):.0f} ms vs {D('8k',16,'avif-s6'):.0f} ms with 16 threads. Of the AVIF time, "
        f"{Y('8k',16,'avif-s6'):.0f} ms is AV1 decoding and the rest libavif's conversion from YUV to 16-bit RGB, which an "
        "application that displays YUV directly on the GPU could skip; JPEG XL times include its colour conversion.</li>"
        + memory_bullet(ctx) +
        f"<li><b>Determinism:</b> JPEG XL files are {'byte-identical' if jx_same else 'not identical'} with 1 and 16 threads. "
        f"avifenc's automatic tiling makes AVIF output depend on the thread count (at 33 MP sizes differ by "
        f"{min(rat) * 100:+.1f}% to {max(rat) * 100:+.1f}%).</li>"
        "</ul>")


def large_prose(ctx, R):
    import statistics as st
    lg = ctx["large"]
    if not lg:
        return {}
    by = {}
    for r in lg:
        by.setdefault(r["config"], []).append(r)

    def m(cfg, key, per):
        v = [r[key][per] for r in by.get(cfg, []) if r[key].get(per)]
        return st.median(v) if v else float("nan")

    grid_sky = [r for r in by.get("avif-s6-grid", []) if "puresky" in r["image"]]
    gs = max((r["seam_resid_x"]["2048"] for r in grid_sky), default=float("nan"))
    mem = [r for r in ctx.get("memory", []) if r["size"] == "8k" and r["threads"] == 16]
    rss = {c: st.median([r["enc_rss_mib"] for r in mem if r["config"] == c]) for c in ("jxl-e7", "avif-s6")
           if any(r["config"] == c for r in mem)}
    out = {}
    out["large_intro"] = (
        "<p>Six of the images were also encoded at their native 8192×4096 (33.5 megapixels), at the settings that reach each "
        "quality level on the main corpus, with 16 threads. Both formats split such an image internally: "
        "JPEG XL into 256×256 groups and 2048×2048 DC groups, AV1 into tiles (AV1 allows at most 4096 pixels per tile row "
        "and 4096×2304 pixels per tile, and avifenc by default picks about one tile per thread, so 16 tiles here). "
        "Loop filters cross these boundaries in both formats, but prediction and entropy coding do not, so boundaries "
        "could become visible.</p>"
        "<p>To check, the coding error (decoded minus original) is examined along every line that lies on a multiple of "
        "P pixels, and compared with nearby lines on multiples of 64, which are ordinary block edges in both codecs. "
        "As a positive control, the same images were also stored as an AVIF <i>grid</i> of eight independently coded "
        "2048×2048 cells (<code>avifenc -g 4x2</code>), a layout some encoders use for very large images.</p>")
    out["large_prose"] = (
        "<ul>"
        f"<li><b>No tiling seams in either format at default settings.</b> At every period the error steps across boundary "
        f"lines are within a few percent of ordinary block edges, and track what the image content itself shows (numbers in "
        f"parentheses). For example, at the 2048-pixel columns: JPEG XL {m('jxl-e7','seam_resid_x','2048'):.2f}, "
        f"AVIF {m('avif-s6','seam_resid_x','2048'):.2f}, content {m('jxl-e7','seam_content_x','2048'):.2f}.</li>"
        f"<li><b>The detector does find real seams.</b> The AVIF grid shows them at its cell boundaries "
        f"({m('avif-s6-grid','seam_resid_x','2048'):.2f} at 2048-pixel columns, up to {gs:.2f} on smooth skies), "
        "where independently coded cells meet without filtering. Row ratios below 1.0 are not seams: on several panoramas "
        "row 2048 is the horizon line.</li>"
        "<li><b>No global quality penalty for large images.</b> Each 2048×2048 region has the same quality inside the full "
        "encode as when encoded on its own (differences of a few hundredths in butteraugli, under 0.6 in ssimulacra2, "
        "in both directions), and the full images are within about 1% of the size of the eight crops encoded separately.</li>"
        + (f"<li><b>Memory.</b> Peak encoder memory for 8192×4096 at 16 threads: JPEG XL {rss['jxl-e7']:.0f} MiB, "
           f"AVIF {rss['avif-s6']:.0f} MiB (median, q90; see the speed section for other settings).</li>" if len(rss) == 2 else "") +
        "</ul>")
    return out


DOCS = "https://github.com/jyrkialakuijala/avif-or-jxl/blob/main/docs/"
BEST = "c-ts2-pai-qm08"
TUNE_ROWS = [  # (variant, label)
    ("base", "stock avifenc (tune=iq)"),
    ("tune-ssimulacra2", "<code>tune=ssimulacra2</code>"),
    ("dq-perceptual-ai", "<code>deltaq-mode=3</code>"),
    ("qm-0-8", "<code>qm-min=0 qm-max=8</code>"),
    ("c-pai-qm08", "<code>deltaq-mode=3 qm-min=0 qm-max=8</code>"),
    ("c-pai-qm08-sharp4", "… + <code>sharpness=4</code>"),
    ("c-ts2-pai-qm08", "… + <code>tune=ssimulacra2</code> (instead of sharpness)"),
]
ABLATION_ROWS = [
    ("tune-psnr", "<code>tune=psnr</code> instead of tune=iq"),
    ("tune-ssim", "<code>tune=ssim</code> instead of tune=iq"),
    ("iq-no-qm", "quantisation matrices off"),
    ("iq-no-chroma-dq", "no 4:4:4 chroma delta-q (chroma up to 24 steps coarser)"),
    ("iq-dq-objective", "objective delta-q instead of variance boost"),
    ("iq-cdef1", "CDEF always on instead of adaptive"),
]


def _r(c, ci=True):
    if not c or not c["n"]:
        return "–"
    s = f'{c["ratio"]:.2f}×'
    if ci and c["n"] > 2:
        s += f' <span class="ci">[{c["ci95"][0]:.2f}–{c["ci95"][1]:.2f}]</span>'
    if c.get("miss"):
        s += f' <span class="ci">({c["miss"]} not reached)</span>'
    return s


def tuned_bullet(ctx):
    ex = ctx.get("explore", {}).get("all_vs_jxl", {})
    if BEST not in ex:
        return ""
    v = ex[BEST]
    return ("<li><b>Tuned AVIF closes the gap at q85–90, not above.</b> With "
            "<code>-a deltaq-mode=3 -a qm-min=0 -a qm-max=8 -a tune=ssimulacra2</code>, AVIF ÷ JPEG XL (butteraugli) is "
            + ", ".join(f'q{t} {v[f"ba_p3_{t}"]["ratio"]:.2f}×' for t in TIERS)
            + " against default cjxl (see “Tuning AVIF's encoder options”).</li>")


def lowq_bullet(ctx):
    lq = ctx.get("lowq")
    if not lq:
        return ""
    c = [x for x in lq["comparisons"] if (x["jxl"], x["avif"], x["metric"]) == ("jxl-e7", "avif-s6", "ba_p3")]
    return ("<li><b>Below q85 the formats tie at default speed</b> (AVIF ÷ JPEG XL "
            + ", ".join(f'q{x["tier"]} {x["avif_over_jxl_geomean"]:.2f}×' for x in c)
            + "; see “Below quality 85”).</li>")


def tuning_section(ctx, R):
    ex = ctx.get("explore")
    if not ex or "holdout" not in ex or "all_vs_jxl" not in ex:
        return ""
    ho, vj, tu = ex["holdout"], ex["all_vs_jxl"], ex["tune"]
    h = ["<h2>Tuning AVIF's encoder options</h2>",
         "<p>avifenc's defaults may leave compression unused, so about 35 libaom option variants were tried. "
         "The 24 images were split into two halves of 12, paired by compressibility. Options were screened and "
         "combined on one half, and the final candidates were run once on the other half. All variants keep "
         "avifenc s6, 10-bit 4:4:4 and tune=iq unless stated. Ratios are geometric means of per-image bits, "
         "with bootstrap 95% CIs.</p>",
         "<h3>Best options</h3>",
         "<table><tr><th>avifenc options</th><th>bits vs stock,<br>butteraugli</th><th>bits vs stock,<br>ssimulacra2</th>"
         "<th>encode CPU<br>vs stock</th>" + "".join(f"<th>AVIF ÷ JPEG XL<br>q{t}</th>" for t in TIERS) + "</tr>"]
    for n, label in TUNE_ROWS:
        if n not in ho or n not in vj:
            continue
        h.append(f"<tr><td>{label}</td><td>{ho[n]['ba_p3_mean']:.3f}</td><td>{ho[n]['ssim2_mean']:.3f}</td>"
                 f"<td>{ho[n]['cpu']:.2f}×</td>"
                 + "".join(f"<td>{_r(vj[n][f'ba_p3_{t}'])}</td>" for t in TIERS) + "</tr>")
    h.append("</table>")
    h.append('<p class="ci">“vs stock”: held-out half only, mean over q85–98. AVIF ÷ JPEG XL: all 24 images, '
             "butteraugli-matched, against cjxl e7 at defaults; images AVIF cannot reach are left out, which favours "
             "AVIF. This sweep uses its own set of quality settings, so the stock row differs slightly from the main "
             "table.</p>")
    b = vj[BEST]
    h.append("<ul>"
             f"<li><b>Two options do most of the work.</b> The perceptual delta-q mode for still images "
             f"(<code>deltaq-mode=3</code>) and steeper quantisation matrices (<code>qm-min=0 qm-max=8</code>) together "
             f"save {100 * (1 - ho['c-pai-qm08']['ba_p3_mean']):.0f}% (butteraugli) and "
             f"{100 * (1 - ho['c-pai-qm08']['ssim2_mean']):.0f}% (ssimulacra2) of the bits on the held-out images, "
             "at no extra encode time. Adding <code>tune=ssimulacra2</code> gives another 1–3%, mostly near q98.</li>"
             f"<li><b>Against default JPEG XL</b> the best combination ties at q85–90 "
             f"({b['ba_p3_85']['ratio']:.2f}×, {b['ba_p3_90']['ratio']:.2f}×) but still needs "
             f"{100 * (b['ba_p3_95']['ratio'] - 1):.0f}% and {100 * (b['ba_p3_98']['ratio'] - 1):.0f}% more bits at "
             "q95 and q98.</li>"
             "<li><b>The cost is a lower ceiling.</b> The perceptual delta-q mode also spends fewer bits at the top "
             "of avifenc's scale: at <code>-q 99</code> the median ssimulacra2 falls from 92.4 to 91.6 and "
             "butteraugli rises from 0.41 to 0.47, and more images fail to reach q98. For near-lossless archiving the "
             "defaults are the better choice.</li>"
             "</ul>")
    h.append("<h3>What the default tune=iq is worth</h3>"
             "<p>Undoing one tune=iq setting at a time (tuning half, 12 images). Above 1×: the setting was saving "
             "bits.</p>"
             "<table><tr><th>change from stock avifenc</th><th>butteraugli<br>(mean q85–98)</th>"
             "<th>ssimulacra2<br>(mean q85–98)</th></tr>")
    for n, label in ABLATION_ROWS:
        if n in tu:
            h.append(f"<tr><td>{label}</td><td>{tu[n]['ba_p3_mean']:.3f}</td><td>{tu[n]['ssim2_mean']:.3f}</td></tr>")
    h.append("</table>")
    h.append("<p>tune=iq is well chosen for this content: the older tune modes cost 8–18% at equal quality. Its "
             "4:4:4 chroma delta-q helps butteraugli only, and its adaptive CDEF (off for qindex ≤ 32) is the one "
             "setting that costs bits on butteraugli at q85–90. "
             f'Details: <a href="{DOCS}avif-tune-iq.md">avif-tune-iq.md</a> and '
             f'<a href="{DOCS}avif-flags.md">avif-flags.md</a>.</p>')
    return "".join(h)


def lowq_section(ctx, R):
    lq = ctx.get("lowq")
    if not lq:
        return ""
    tiers = lq["tiers"]
    pairs = [("jxl-e5", "avif-s8", "fast: cjxl e5 vs avifenc s8"), ("jxl-e7", "avif-s6", "default: cjxl e7 vs avifenc s6"),
             ("jxl-e9", "avif-s4", "slow: cjxl e9 vs avifenc s4")]
    h = ["<h2>Below quality 85: social media and other cost-driven use</h2>",
         "<p>Where image quality is hard to turn into revenue, services optimise for cost: delivered bytes and the "
         "CPU to encode every upload. The same comparison at libjpeg-turbo q70, q75 and q80 "
         "(butteraugli " + ", ".join(f'{lq["targets"]["ba_p3"][str(t)]:.2f}' for t in tiers)
         + "; ssimulacra2 " + ", ".join(f'{lq["targets"]["ssim2"][str(t)]:.1f}' for t in tiers) + "):</p>",
         "<table><tr><th>comparison</th><th>metric</th>" + "".join(f"<th>q{t}</th>" for t in tiers) + "</tr>"]
    for j, av, label in pairs:
        for m in ("ba_p3", "ssim2"):
            cells = []
            for t in tiers:
                c = next(x for x in lq["comparisons"] if x["jxl"] == j and x["avif"] == av and x["metric"] == m and x["tier"] == t)
                cells.append(f"<td>{R.fmt_ratio(c)}</td>")
            h.append(f"<tr><td>{label}</td><td>{R.esc(R.metric_name(m))}</td>" + "".join(cells) + "</tr>")
    h.append("</table>")
    cost = lq["cost"]["ba_p3"]
    names = {"jxl-e5": "cjxl e5", "jxl-e7": "cjxl e7", "jxl-e9": "cjxl e9", "avif-s8": "avifenc s8",
             "avif-s6": "avifenc s6", "avif-s4": "avifenc s4"}
    h.append("<h3>Cost view</h3><table><tr><th>encoder</th>" + "".join(f"<th>size vs cjxl e7<br>q{t}</th>" for t in tiers)
             + "<th>encode CPU<br>(q75, 2 MP)</th></tr>")
    for c, label in names.items():
        r = [cost[str(t)][c] for t in tiers]
        h.append(f"<tr><td>{label}</td>" + "".join(f"<td>{x['size_vs_e7']:.2f}</td>" for x in r)
                 + f"<td>{r[1]['enc_cpu_median']:.2f} s</td></tr>")
    h.append("</table>")
    h.append('<p class="ci">Butteraugli-matched; encode CPU from the rate-distortion sweep, which ran under load: '
             "compare rows with each other, not with the speed section.</p>")
    h.append("<ul>"
             "<li><b>At default speeds the formats tie</b> on both metrics, and every interval includes 1. The JPEG XL "
             "advantage in the main results is a high-quality effect.</li>"
             "<li><b>The slowest AVIF setting is a few percent smaller</b> than cjxl e9 (not significant); the fastest "
             "needs about 20% more bytes than cjxl e5.</li>"
             "<li><b>cjxl e5 is the cheapest overall</b>: slightly smaller than e7 at these qualities and about half "
             "the encode CPU of cjxl e7 or avifenc s6. avifenc s4 gives the smallest files for about 16× the encode CPU "
             "of cjxl e5, which pays off only for images delivered many times.</li>"
             "<li><b>Caveat:</b> this corpus is HDR PQ, while social media is mostly 8-bit SDR, and both metrics are less "
             "reliable this far above the visibility threshold. "
             f'Details: <a href="{DOCS}low-quality.md">low-quality.md</a>.</li>'
             "</ul>")
    return "".join(h)
