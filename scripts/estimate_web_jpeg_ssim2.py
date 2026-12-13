#!/usr/bin/env python3
"""Estimate the ssimulacra2 of the JPEGs that websites serve, in two independent ways.

There is no original for a served image, so its ssimulacra2 cannot be measured. Instead,
each served JPEG is matched with the libjpeg-turbo encodes of the 50-image SDR corpus
(results/rd_sdr.jsonl, configs jpeg-turbo-420 and jpeg-turbo-444, cjpeg -optimize):

1. By quality setting. The file's quantisation tables give an estimated libjpeg quality
   (web_survey.jpeg_info). For each corpus image, ssimulacra2 at that quality is
   interpolated on its curve with the same chroma subsampling; the estimate for the file
   is the median over the corpus images.
2. By bits per pixel. The file's entropy-coded payload (the file without APPn and COM
   segments, i.e. without EXIF, XMP, ICC profiles and comments) in bits per pixel is
   looked up on each corpus image's ssimulacra2-against-bpp curve with the same
   subsampling; again the median over the corpus images.

The two disagree where the content differs from the corpus (bpp depends on how detailed
the image is) or the encoder differs from libjpeg (mozjpeg, jpegli and camera encoders
give a different quality per bit). Their agreement is the check.

Medians are reported over all files and over sites (the median of each site's median),
overall and by image size. 4:2:2 files use the 4:2:0 curves (the nearest available);
files whose subsampling or quality could not be read are left out.

Output: results/web_jpeg_ssim2.json and a table on stdout.
Run with python -I: it reads downloaded files.
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import web_survey as ws  # noqa: E402

SIZES = [(0, 200, "32–199 px"), (200, 500, "200–499 px"), (500, 1000, "500–999 px"),
         (1000, 2000, "1000–1999 px"), (2000, 10 ** 9, "2000 px and up")]


def size_class(w, h):
    m = max(w, h)
    return next(name for lo, hi, name in SIZES if lo <= m < hi)


def payload_bytes(b):
    """File size without APPn (0xE0-0xEF) and COM (0xFE) segments."""
    drop, i = 0, 2
    while i + 4 <= len(b) and b[i] == 0xFF:
        marker = b[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(b[i + 2:i + 4], "big")
        if 0xE0 <= marker <= 0xEF or marker == 0xFE:
            drop += 2 + length
        if marker == 0xDA:  # start of scan: the rest is entropy-coded data and later scans
            break
        i += 2 + length
    return len(b) - drop


def corpus_curves():
    rows = [json.loads(line) for line in open(ROOT / "results/rd_sdr.jsonl")]
    curves = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["config"] in ("jpeg-turbo-420", "jpeg-turbo-444"):
            curves[r["config"][-3:]][r["image"]].append((float(r["q"]), r["bpp"], r["ssim2"]))
    out = {}
    for sub, per_image in curves.items():
        out[sub] = []
        for pts in per_image.values():
            pts.sort()
            q, bpp, s2 = (np.array(v) for v in zip(*pts))
            order = np.argsort(bpp)
            out[sub].append((q, s2, bpp[order], s2[order]))
    return out


def estimate(curves, value, by):
    vals = []
    for q, s2, bpp_sorted, s2_by_bpp in curves:
        if by == "q":
            vals.append(np.interp(value, q, s2))
        else:
            vals.append(np.interp(value, bpp_sorted, s2_by_bpp))
    return float(np.median(vals))


def main():
    curves = corpus_curves()
    local = {}
    for line in open(ROOT / "work/jpeg-web/manifest.jsonl"):
        m = json.loads(line)
        if m.get("format") == "jpeg" and m.get("bytes") == m.get("survey_bytes"):
            local[m["url"]] = ROOT / "work/jpeg-web" / m["file"]
    files = []
    for line in open(ROOT / "results/web_images.jsonl"):
        r = json.loads(line)
        if r.get("format") != "jpeg" or r.get("status") != 200:
            continue
        sub = {"4:2:0": "420", "4:2:2": "420", "4:4:4": "444"}.get(r.get("subsampling"))
        if sub is None or not r.get("jpeg_q") or not r.get("w"):
            continue
        path = local.get(r["url"])
        nbytes = payload_bytes(path.read_bytes()) if path else r["bytes"]
        bpp = 8 * nbytes / (r["w"] * r["h"])
        c = curves[sub]
        files.append(dict(site=r["site"], size=size_class(r["w"], r["h"]), sub=r["subsampling"],
                          q=r["jpeg_q"], bpp=bpp, payload_measured=path is not None,
                          by_q=estimate(c, r["jpeg_q"], "q"), by_bpp=estimate(c, bpp, "bpp")))

    def summary(group):
        if not group:
            return None
        sites = defaultdict(list)
        for f in group:
            sites[f["site"]].append(f)
        site_med = lambda key: st.median(st.median(f[key] for f in v) for v in sites.values())
        return dict(files=len(group), sites=len(sites),
                    q=st.median(f["q"] for f in group), bpp=st.median(f["bpp"] for f in group),
                    by_q=st.median(f["by_q"] for f in group), by_bpp=st.median(f["by_bpp"] for f in group),
                    site_by_q=site_med("by_q"), site_by_bpp=site_med("by_bpp"))

    table = {"all": summary(files)}
    for sub in ("4:2:0", "4:4:4"):
        table[sub] = summary([f for f in files if f["sub"] == sub])
    for _, _, name in SIZES:
        table[name] = summary([f for f in files if f["size"] == name])
    print(f"{len(files)} JPEGs; payload measured on {sum(f['payload_measured'] for f in files)}, "
          "survey file size used for the rest")
    print(f"{'group':16s} {'files':>5s} {'sites':>5s} {'q':>4s} {'bpp':>5s} | "
          f"{'ssim2 by q':>10s} {'by bpp':>7s} | {'site-median by q':>16s} {'by bpp':>7s}")
    for k, s in table.items():
        if s:
            print(f"{k:16s} {s['files']:5d} {s['sites']:5d} {s['q']:4.0f} {s['bpp']:5.2f} | "
                  f"{s['by_q']:10.1f} {s['by_bpp']:7.1f} | {s['site_by_q']:16.1f} {s['site_by_bpp']:7.1f}")
    diff = [f["by_bpp"] - f["by_q"] for f in files]
    print(f"per-file difference (by bpp - by q): median {st.median(diff):+.1f}, "
          f"p10 {np.percentile(diff, 10):+.1f}, p90 {np.percentile(diff, 90):+.1f}")
    out = dict(percentiles={k: {p: float(np.percentile([f[k] for f in files], p)) for p in (10, 25, 50, 75, 90)}
                            for k in ("by_q", "by_bpp", "q", "bpp")},
               summary=table, difference=dict(median=st.median(diff), p10=float(np.percentile(diff, 10)),
                                               p90=float(np.percentile(diff, 90))))
    print("percentiles over files:", json.dumps(out["percentiles"]))
    (ROOT / "results/web_jpeg_ssim2.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
