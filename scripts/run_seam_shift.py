#!/usr/bin/env python3
"""Control for run_seam_max.py: move the content, keep the partition grid.

Each 8k image is rolled by 1024 pixels in x and y (circularly) and encoded again at the same
setting as in run_large.py. Lines at multiples of 2048 and 4096 (JPEG XL DC groups, AV1 tile
boundaries at x=4096 and y=2048, AVIF grid cells) then fall on different content, while lines at
multiples of 1024 or less stay partition-aligned in both encodes. The distortion map is rolled
back, so the same content line can be compared on a boundary (original encode) and off it
(shifted encode). The equirectangular panoramas wrap horizontally; the vertical roll creates an
artificial join at original row 0/4095, far from the lines analysed.

Writes results/seam_max/shift__<run>.npz and results/seam_shift.jsonl. Single-threaded.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bench import pngio, tools  # noqa: E402
from run_large import read_pfm  # noqa: E402
from run_seam_max import piece_maxima  # noqa: E402

SHIFT = 1024
CONFIGS = ["jxl-e7", "avif-s6"]


def main():
    large = [json.loads(l) for f in sorted((ROOT / "results").glob("large_*.jsonl")) for l in open(f)]
    qs = {(r["image"], r["config"], r["tier"]): r["q"] for r in large}
    out = ROOT / "results/seam_shift.jsonl"
    done = {json.loads(l)["run"] for l in out.read_text().splitlines()} if out.exists() else set()
    todo = sorted(k for k in qs if k[1] in CONFIGS)
    with open(out, "a") as f:
        for n, (image, config, tier) in enumerate(todo):
            run = f"{image}__{config}__q{tier}"
            if run in done:
                continue
            t0 = time.monotonic()
            cfg = tools.CONFIGS[config]
            with tempfile.TemporaryDirectory(dir=ROOT / "work") as td:
                td = Path(td)
                src = td / "src.png"
                orig = pngio.read_png(ROOT / "corpus/hdr8k" / f"{image}.png")
                pngio.write_png(src, np.roll(orig, (SHIFT, SHIFT), axis=(0, 1)), cicp=pngio.CICP_BT2100_PQ, level=1)
                enc, dec, pfm = td / f"x.{cfg.codec}", td / "x.png", td / "d.pfm"
                tools.run(cfg.encode_cmd(src, enc, qs[(image, config, tier)], threads=1))
                tools.run(cfg.decode_cmd(enc, dec, threads=1))
                ba_max, ba_p3 = tools.butteraugli(src, dec, rawdistmap=pfm)
                dm = np.roll(np.ascontiguousarray(read_pfm(pfm), dtype=np.float32), (-SHIFT, -SHIFT), axis=(0, 1))
                nbytes = enc.stat().st_size
            vx, vy = piece_maxima(dm)
            np.savez_compressed(ROOT / "results/seam_max" / f"shift__{run}.npz", vx=vx, vy=vy)
            rec = dict(run=run, image=image, config=config, tier=tier, q=qs[(image, config, tier)], shift=SHIFT,
                       bytes=nbytes, ba_max=ba_max, ba_p3=ba_p3, seconds=time.monotonic() - t0)
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(f"{n + 1}/{len(todo)} {run}: max {ba_max:.2f} 3-norm {ba_p3:.3f} {rec['seconds']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
