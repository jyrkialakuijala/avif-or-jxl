#!/usr/bin/env python3
"""Downloads the CC0 Poly Haven EXRs listed in corpus/polyhaven_manifest.json (md5-verified)
and renders the benchmark inputs:

  corpus/hdr/<id>.png      2048x1024 BT.2100 PQ 16-bit (main rate-distortion corpus)
  corpus/hdr8k/<id>.png    8192x4096 BT.2100 PQ 16-bit (tiling / large-image study)
  corpus/sdr/<id>.png      2048x1024 sRGB 8-bit (only for the libjpeg quality anchor)

The 8k rendition uses the exposure computed on the 2k file so both depict the same grading.
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

import numpy as np
import OpenEXR

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import hdr, pngio  # noqa: E402

UA = {"User-Agent": "avif-or-jxl-benchmark/0.1"}


def download(entry, dest: Path):
    if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest() == entry["md5"]:
        return
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(urllib.request.Request(entry["url"], headers=UA)) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    if hashlib.md5(tmp.read_bytes()).hexdigest() != entry["md5"]:
        raise IOError(f"md5 mismatch for {entry['url']}")
    os.replace(tmp, dest)


def read_exr(path: Path) -> np.ndarray:
    with OpenEXR.File(str(path)) as f:
        ch = f.channels()
        if "RGB" in ch:
            rgb = ch["RGB"].pixels
        elif "RGBA" in ch:
            rgb = ch["RGBA"].pixels[:, :, :3]
        else:
            rgb = np.stack([ch[c].pixels for c in ("R", "G", "B")], axis=2)
    return np.asarray(rgb, np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-8k", action="store_true", help="skip the 8192x4096 downloads")
    args = ap.parse_args()

    manifest = json.loads((ROOT / "corpus/polyhaven_manifest.json").read_text())
    dl = ROOT / "corpus/download"
    for d in ("download", "hdr", "hdr8k", "sdr"):
        (ROOT / "corpus" / d).mkdir(parents=True, exist_ok=True)

    scales = {}
    for e in manifest:
        aid = e["id"]
        exr2k = dl / f"{aid}_2k.exr"
        download(e["exr_2k"], exr2k)
        lin = read_exr(exr2k)
        scale = hdr.exposure_scale(lin)
        scales[aid] = scale
        out = ROOT / "corpus/hdr" / f"{aid}.png"
        if not out.exists():
            pngio.write_png(out, hdr.render_pq(lin, scale), cicp=pngio.CICP_BT2100_PQ)
        sdr = ROOT / "corpus/sdr" / f"{aid}.png"
        if not sdr.exists():
            pngio.write_png(sdr, hdr.render_sdr(lin, scale), cicp=pngio.CICP_SRGB)
        print(f"{aid}: {lin.shape[1]}x{lin.shape[0]} scale={scale:.4g}", flush=True)

        if e["large"] and not args.no_8k:
            out8 = ROOT / "corpus/hdr8k" / f"{aid}.png"
            if not out8.exists():
                exr8k = dl / f"{aid}_8k.exr"
                download(e["exr_8k"], exr8k)
                lin8 = read_exr(exr8k)
                assert lin8.shape[:2] == (4096, 8192), lin8.shape
                pngio.write_png(out8, hdr.render_pq(lin8, scale), cicp=pngio.CICP_BT2100_PQ)
                print(f"  8k: {out8}", flush=True)
    (ROOT / "corpus/exposure_scales.json").write_text(json.dumps(scales, indent=1))


if __name__ == "__main__":
    main()
