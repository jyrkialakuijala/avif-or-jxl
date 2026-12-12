#!/usr/bin/env python3
"""Encode/decode speed on an otherwise idle machine.

- Inputs: the six images that exist at 8192x4096, at both 2048x1024 and 8192x4096, re-saved as
  *uncompressed* PNGs so that PNG decoding inside cjxl/avifenc costs little and the same for both.
- Encoders: CLI wall time (what a user experiences), 1 and 16 threads, at the -q setting that
  reaches each quality tier (from results/summary.json, butteraugli-matched).
- Decoders: src/decode_bench (from memory into 16-bit RGB, no file I/O), 1 and 16 threads;
  for AVIF dav1d is used and the YUV->RGB conversion is included (and also reported separately).

  scripts/run_timing.py            # full run (~1-2 h)
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import pngio, tools  # noqa: E402

SPEED_CONFIGS = ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4"]
TIERS = [85, 90, 95, 98]


def prepare_inputs(names, wd: Path):
    out = {}
    for size, src_dir in (("2k", "corpus/hdr"), ("8k", "corpus/hdr8k")):
        for n in names:
            dst = wd / f"{n}_{size}.png"
            if not dst.exists():
                pngio.write_png(dst, pngio.read_png(ROOT / src_dir / f"{n}.png"), cicp=pngio.CICP_BT2100_PQ, level=0)
            out[(n, size)] = dst
    return out


def decode_time(path: Path, threads: int, reps: int):
    r = tools.run([tools.tool("decode_bench"), str(path), str(threads), str(reps)])
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results/timing.jsonl"))
    ap.add_argument("--threads", default="1,16")
    ap.add_argument("--sizes", default="2k,8k")
    args = ap.parse_args()
    summary = json.loads((ROOT / "results/summary.json").read_text())
    qset = summary["q_settings"]["ba_p3"]
    names = sorted(p.stem for p in (ROOT / "corpus/hdr8k").glob("*.png"))
    wd = ROOT / "work/timing"
    wd.mkdir(parents=True, exist_ok=True)
    inputs = prepare_inputs(names, wd)

    out = Path(args.out)
    done = set()
    if out.exists():
        done = {(r["image"], r["size"], r["config"], r["tier"], r["threads"])
                for r in map(json.loads, out.read_text().splitlines())}
    with open(out, "a") as f:
        for size in args.sizes.split(","):
            for threads in map(int, args.threads.split(",")):
                for c in SPEED_CONFIGS:
                    cfg = tools.CONFIGS[c]
                    # Single-threaded 8k encodes at the slowest settings take many minutes each;
                    # keep them to the default-speed configs.
                    if size == "8k" and threads == 1 and c not in ("jxl-e7", "avif-s6"):
                        continue
                    for t in TIERS:
                        q = qset[str(t)][c]["median_q"]
                        q = round(q * 4) / 4 if cfg.codec == "jxl" else int(round(q))
                        for n in names:
                            key = (n, size, c, t, threads)
                            if key in done:
                                continue
                            src = inputs[(n, size)]
                            enc = wd / f"x.{cfg.codec}"
                            wall, cpu, rss = tools.timed_rss(cfg.encode_cmd(src, enc, q, threads=threads))
                            d = decode_time(enc, threads, 5 if size == "2k" else 3)
                            h, w = (1024, 2048) if size == "2k" else (4096, 8192)
                            rec = dict(image=n, size=size, w=w, h=h, config=c, codec=cfg.codec, tier=t, q=q,
                                       threads=threads, bytes=enc.stat().st_size,
                                       enc_wall=wall, enc_cpu=cpu, enc_rss_mib=rss,
                                       dec_s=d["median_s"], dec_yuv_s=d.get("yuv_median_s"))
                            f.write(json.dumps(rec) + "\n")
                            f.flush()
                            print(f"{size} t{threads} {c} q{t} {n}: enc {wall:.2f}s dec {d['median_s']*1000:.1f}ms "
                                  f"rss {rss:.0f}MiB", flush=True)
                            enc.unlink()


if __name__ == "__main__":
    os.nice(0)
    main()
