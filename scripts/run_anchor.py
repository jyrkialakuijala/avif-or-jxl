#!/usr/bin/env python3
"""Measures what "quality Q" means, using the format that defined the convention:
libjpeg-turbo with 4:4:4 sampling at -quality Q, on the 8-bit SDR renditions of the corpus.
With --encoder jpegli the same is done with cjpegli -q Q (4:4:4), a modern JPEG encoder whose
-q is mapped to a butteraugli distance; it serves as a second anchor. Both are decoded
with libjpeg-turbo's djpeg (8-bit), as typical viewers would. With --encoder webp, cwebp -q Q
(default settings: lossy, 4:2:0, method 4) gives a third anchor, decoded with dwebp. WebP is
8-bit only, so it is an anchor here, not a contender for HDR storage.

The per-image butteraugli 3-norm and ssimulacra2 of those JPEGs give metric targets for each
quality tier; analyze.py then asks how many bits each HDR codec needs to reach them.

Butteraugli is run with --intensity_target 203 so that SDR white is displayed at the same
203 nits as HDR diffuse white in the PQ renditions (same viewing condition for both).
"""
import argparse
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


ENCODER = "libjpeg-turbo"


def encode_cmd(q, src, dst):
    if ENCODER == "jpegli":
        return [tools.tool("cjpegli"), str(src), str(dst), "-q", str(q), "--chroma_subsampling=444", "--quiet"]
    if ENCODER == "webp":
        return [tools.tool("cwebp"), "-quiet", "-q", str(q), str(src), "-o", str(dst)]
    return ["cjpeg", "-quality", str(q), "-sample", "1x1", "-optimize", "-outfile", str(dst), str(src)]


def decode_cmd(src, dst):
    if ENCODER == "webp":
        return [tools.tool("dwebp"), "-quiet", str(src), "-ppm", "-o", str(dst)]
    return ["djpeg", "-outfile", str(dst), str(src)]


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
            tools.run(encode_cmd(q, ppm, jpg))
            tools.run(decode_cmd(jpg, dec))
            out = tools.run([tools.tool("butteraugli_main"), str(ppm), str(dec), "--pnorm", "3",
                             "--intensity_target", str(SDR_WHITE_NITS)]).stdout
            ba_max = float(out.split()[0])
            ba_p3 = float(out.split("3-norm:")[1].split()[0])
            rows.append(dict(image=src.stem, encoder=ENCODER, q=q, bpp=8 * jpg.stat().st_size / (w * h),
                             ba_max=ba_max, ba_p3=ba_p3, ssim2=tools.ssimulacra2(ppm, dec)))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return rows


def _set_encoder(e):
    global ENCODER
    ENCODER = e


def main():
    global ENCODER
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", choices=["libjpeg-turbo", "jpegli", "webp"], default="libjpeg-turbo")
    ap.add_argument("-j", "--jobs", type=int, default=8)
    args = ap.parse_args()
    ENCODER = args.encoder
    (ROOT / "work").mkdir(exist_ok=True)
    imgs = sorted(str(p) for p in (ROOT / "corpus/sdr").glob("*.png"))
    with ProcessPoolExecutor(args.jobs, initializer=_set_encoder, initargs=(ENCODER,)) as ex:
        rows = [r for rs in ex.map(one, imgs) for r in rs]
    out = ROOT / {"libjpeg-turbo": "results/jpeg_anchor.jsonl", "jpegli": "results/jpegli_anchor.jsonl",
                  "webp": "results/webp_anchor.jsonl"}[ENCODER]
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    for q in QUALITIES:
        rs = [r for r in rows if r["q"] == q]
        print(f"{ENCODER} q{q}: median bpp {np.median([r['bpp'] for r in rs]):.2f}  "
              f"ssimulacra2 {np.median([r['ssim2'] for r in rs]):.2f}  "
              f"butteraugli 3-norm {np.median([r['ba_p3'] for r in rs]):.3f}")


if __name__ == "__main__":
    main()
