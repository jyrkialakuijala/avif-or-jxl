#!/usr/bin/env python3
"""Rate-distortion sweep: every image x config x quality setting.

Each job encodes single-threaded, decodes, and measures butteraugli (max and 3-norm) and
ssimulacra2 against the 16-bit PQ original. Results are appended to a JSONL file; finished
jobs are skipped on re-run, so the sweep can be interrupted and resumed.

Timings recorded here are taken under full machine load and are only indicative; the
dedicated timing study is scripts/run_timing.py.

  scripts/run_rd.py --corpus corpus/hdr --out results/rd_hdr.jsonl -j 30
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import pngio, tools  # noqa: E402


def job(img: str, cfg_name: str, q: float, workdir: str):
    cfg = tools.CONFIGS[cfg_name]
    src = Path(img)
    h, w = _dims(src)
    d = Path(tempfile.mkdtemp(dir=workdir))
    try:
        enc = d / ("x." + cfg.codec)
        dec = d / "x.png"
        enc_wall, enc_cpu = tools.timed(cfg.encode_cmd(src, enc, q, threads=1))
        dec_wall, dec_cpu = tools.timed(cfg.decode_cmd(enc, dec, threads=1))
        ba_max, ba_p3 = tools.butteraugli(src, dec)
        s2 = tools.ssimulacra2(src, dec)
        nbytes = enc.stat().st_size
        return dict(image=src.stem, config=cfg_name, codec=cfg.codec, q=q, w=w, h=h,
                    bytes=nbytes, bpp=8.0 * nbytes / (w * h),
                    enc_wall=enc_wall, enc_cpu=enc_cpu, dec_wall=dec_wall, dec_cpu=dec_cpu,
                    ba_max=ba_max, ba_p3=ba_p3, ssim2=s2)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _dims(png: Path):
    import struct
    with open(png, "rb") as f:
        f.read(16)
        w, h = struct.unpack(">II", f.read(8))
    return h, w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(ROOT / "corpus/hdr"))
    ap.add_argument("--out", default=str(ROOT / "results/rd_hdr.jsonl"))
    ap.add_argument("--configs", default=",".join(n for n, c in tools.CONFIGS.items() if c.rd))
    ap.add_argument("--images", default="", help="comma-separated stems to restrict to")
    ap.add_argument("-j", "--jobs", type=int, default=max(1, os.cpu_count() - 2))
    args = ap.parse_args()

    imgs = sorted(Path(args.corpus).glob("*.png"))
    if args.images:
        keep = set(args.images.split(","))
        imgs = [p for p in imgs if p.stem in keep]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["image"], r["config"], r["q"]))

    todo = []
    for name in args.configs.split(","):
        cfg = tools.CONFIGS[name]
        for p in imgs:
            for q in tools.Q_GRID[cfg.codec]:
                if (p.stem, name, q) not in done:
                    todo.append((str(p), name, q))
    print(f"{len(todo)} jobs ({len(done)} already done)", flush=True)

    workdir = ROOT / "work/rd"
    workdir.mkdir(parents=True, exist_ok=True)
    n = 0
    with ProcessPoolExecutor(args.jobs) as ex, open(out, "a") as f:
        futs = {ex.submit(job, *t, str(workdir)): t for t in todo}
        for fut in as_completed(futs):
            n += 1
            try:
                r = fut.result()
            except Exception as e:  # keep going; report at the end
                print(f"FAILED {futs[fut]}: {e}", flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            if n % 50 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} {r['image']} {r['config']} q{r['q']} "
                      f"bpp={r['bpp']:.3f} s2={r['ssim2']:.2f} ba3={r['ba_p3']:.3f}", flush=True)


if __name__ == "__main__":
    main()
