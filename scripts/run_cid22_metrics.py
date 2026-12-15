#!/usr/bin/env python3
"""Run butteraugli (203 nits) and ssimulacra2 on the CID22 validation set.

CID22 (https://cloudinary.com/labs/cid22, CC BY-SA 4.0) has human opinion scores for 4,292
compressed versions of 49 8-bit images, 512x512, including JPEG XL and AVIF. Download and
extract CID22_validation_set.zip into work/cid22 first.

The dataset is untrusted input: run with `python -I`. Images are copied to plain PNG files
with Pillow (pixels only) before the metric tools read them.
Writes results/cid22_metrics.jsonl. One job at a time; resumable.

  taskset -c 7 .venv/bin/python -I scripts/run_cid22_metrics.py
"""
import csv
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from bench import tools  # noqa: E402

DATA = ROOT / "work/cid22/CID22_validation_set"
OUT = ROOT / "results/cid22_metrics.jsonl"
SDR_WHITE_NITS = 203


def plain_png(src, dst):
    Image.open(src).convert("RGB").save(dst)


def main():
    with open(DATA / "CID22_validation_set.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["encoder"] != "Reference"]
    done = set()
    if OUT.exists():
        done = {json.loads(l)["distorted_img"] for l in OUT.read_text().splitlines()}
    todo = [r for r in rows if r["distorted_img"] not in done]
    print(f"{len(rows)} distorted images, {len(done)} done, {len(todo)} to do", flush=True)
    d = Path(tempfile.mkdtemp(dir=ROOT / "work"))
    start = last = time.time()
    failed = 0
    try:
        with open(OUT, "a") as out:
            for i, r in enumerate(todo, 1):
                ref, dist = d / "ref.png", d / "dist.png"
                try:
                    plain_png(DATA / r["reference_img"], ref)
                    plain_png(DATA / r["distorted_img"], dist)
                    text = tools.run([tools.tool("butteraugli_main"), str(ref), str(dist), "--pnorm", "3",
                                      "--intensity_target", str(SDR_WHITE_NITS)]).stdout
                    rec = dict(reference_img=r["reference_img"], distorted_img=r["distorted_img"],
                               encoder=r["encoder"], setting=r["setting"], bpp=float(r["bpp"]),
                               mcos=float(r["MCOS"]), ba_max=float(text.split()[0]),
                               ba_p3=float(text.split("3-norm:")[1].split()[0]),
                               ssim2=tools.ssimulacra2(ref, dist))
                    out.write(json.dumps(rec) + "\n")
                    out.flush()
                except Exception as e:  # keep going; report at the end
                    failed += 1
                    print(f"FAILED {r['distorted_img']}: {str(e)[:200]}", flush=True)
                now = time.time()
                if now - last >= 60 or i == len(todo):
                    last = now
                    left = (now - start) / i * (len(todo) - i)
                    print(f"{i}/{len(todo)} done, {now - start:.0f} s spent, about {left:.0f} s left, "
                          f"{failed} failed", flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
