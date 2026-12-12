#!/usr/bin/env python3
"""Measures what "quality Q" means, using the format that defined the convention:
libjpeg-turbo with 4:4:4 sampling at -quality Q, on the 8-bit SDR renditions of the corpus.

The per-image butteraugli 3-norm and ssimulacra2 of those JPEGs give metric targets for each
quality tier; analyze.py then asks how many bits each HDR codec needs to reach them.

Butteraugli is run with --intensity_target 203 so that SDR white is displayed at the same
203 nits as HDR diffuse white in the PQ renditions (same viewing condition for both).
"""
import json
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import pngio, tools  # noqa: E402

QUALITIES = [70, 75, 80, 85, 88, 90, 92, 94, 95, 96, 97, 98, 99, 100]
SDR_WHITE_NITS = 203


def write_ppm(path, img):
    h, w, _ = img.shape
    with open(path, "wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode())
        f.write(img.tobytes())


def one(png: str):
    src = Path(png)
    d = Path(tempfile.mkdtemp(dir=ROOT / "work"))
    rows = []
    try:
        img = pngio.read_png(src)
        h, w = img.shape[:2]
        ppm = d / "o.ppm"
        write_ppm(ppm, img)
        for q in QUALITIES:
            jpg, dec = d / "x.jpg", d / "x.ppm"
            tools.run(["cjpeg", "-quality", str(q), "-sample", "1x1", "-optimize", "-outfile", str(jpg), str(ppm)])
            tools.run(["djpeg", "-outfile", str(dec), str(jpg)])
            out = tools.run([tools.tool("butteraugli_main"), str(ppm), str(dec), "--pnorm", "3",
                             "--intensity_target", str(SDR_WHITE_NITS)]).stdout
            ba_max = float(out.split()[0])
            ba_p3 = float(out.split("3-norm:")[1].split()[0])
            rows.append(dict(image=src.stem, q=q, bpp=8 * jpg.stat().st_size / (w * h),
                             ba_max=ba_max, ba_p3=ba_p3, ssim2=tools.ssimulacra2(ppm, dec)))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return rows


def main():
    (ROOT / "work").mkdir(exist_ok=True)
    imgs = sorted(str(p) for p in (ROOT / "corpus/sdr").glob("*.png"))
    with ProcessPoolExecutor(8) as ex:
        rows = [r for rs in ex.map(one, imgs) for r in rs]
    out = ROOT / "results/jpeg_anchor.jsonl"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    for q in QUALITIES:
        rs = [r for r in rows if r["q"] == q]
        print(f"libjpeg-turbo q{q} 4:4:4: median bpp {np.median([r['bpp'] for r in rs]):.2f}  "
              f"ssimulacra2 {np.median([r['ssim2'] for r in rs]):.2f}  "
              f"butteraugli 3-norm {np.median([r['ba_p3'] for r in rs]):.3f}")


if __name__ == "__main__":
    main()
