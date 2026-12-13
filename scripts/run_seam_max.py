#!/usr/bin/env python3
"""Worst-case (max-norm) butteraugli along partition boundaries in the 8192x4096 study.

run_large.py compares the *average* error across partition boundaries with the average across
other block edges. An encoder that smooths a tile or group boundary can keep that average low
while destroying detail in a few places along the boundary. This script looks for that: it
uses the largest butteraugli distortion near each boundary, piece by piece.

For every decoded 8k image kept by run_large.py (work/large/*/full.png):
  1. Butteraugli's per-pixel distortion map against the original (absolute luminance, as in
     the main study).
  2. For every 64-aligned vertical line x (and horizontal line y), the line is cut into
     64-pixel pieces; for each piece, the maximum distortion within BAND pixels of the line.
     Lines at multiples of 64 are block edges for both codecs, so they are the controls for
     the lines that are also partition boundaries (AV1 tiles, AVIF grid cells, JPEG XL
     groups and DC groups).
  3. The full map's maximum and its location, and the map's 99.9th percentile.
Writes results/seam_max/<run>.npz (piece maxima) and results/seam_max.jsonl (one line per
run). Analysis: scripts/analyze_seam_max.py. Single-threaded; resumable.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import tools  # noqa: E402
from run_large import read_pfm  # noqa: E402

BAND = 4      # pixels on each side of the line
SEG = 64      # piece length along the line
STEP = 64     # line spacing


def piece_maxima(dm):
    """Returns (vx, vy): vx[i, j] = max distortion within BAND px of vertical line x=(i+1)*STEP, rows
    j*SEG..(j+1)*SEG; vy likewise for horizontal lines."""
    h, w = dm.shape
    xs = np.arange(STEP, w, STEP)
    ys = np.arange(STEP, h, STEP)
    vx = np.stack([dm[:, x - BAND:x + BAND].max(axis=1).reshape(h // SEG, SEG).max(axis=1) for x in xs])
    vy = np.stack([dm[y - BAND:y + BAND, :].max(axis=0).reshape(w // SEG, SEG).max(axis=1) for y in ys])
    return vx.astype(np.float32), vy.astype(np.float32)


def main():
    outdir = ROOT / "results/seam_max"
    outdir.mkdir(parents=True, exist_ok=True)
    out = ROOT / "results/seam_max.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["run"] for l in out.read_text().splitlines()}
    runs = sorted(p for p in (ROOT / "work/large").iterdir() if (p / "full.png").exists())
    with open(out, "a") as f:
        for k, wd in enumerate(runs):
            if wd.name in done:
                continue
            image, config, tier = wd.name.split("__")
            src = ROOT / "corpus/hdr8k" / f"{image}.png"
            t0 = time.monotonic()
            with tempfile.TemporaryDirectory(dir=ROOT / "work") as td:
                pfm = Path(td) / "d.pfm"
                ba_max, ba_p3 = tools.butteraugli(src, wd / "full.png", rawdistmap=pfm)
                dm = np.ascontiguousarray(read_pfm(pfm), dtype=np.float32)
            vx, vy = piece_maxima(dm)
            np.savez_compressed(outdir / f"{wd.name}.npz", vx=vx, vy=vy)
            iy, ix = np.unravel_index(int(np.argmax(dm)), dm.shape)
            rec = dict(run=wd.name, image=image, config=config, tier=int(tier[1:]), ba_max=ba_max, ba_p3=ba_p3,
                       map_max=float(dm.max()), max_x=int(ix), max_y=int(iy),
                       map_p999=float(np.percentile(dm, 99.9)), band=BAND, seg=SEG,
                       seconds=time.monotonic() - t0)
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(f"{k + 1}/{len(runs)} {wd.name}: max {ba_max:.2f} at ({ix},{iy}) {rec['seconds']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
