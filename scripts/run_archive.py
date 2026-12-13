#!/usr/bin/env python3
"""Extra encodes for the archiving view (docs/archiving.md), on top of the main sweep:
- cjxl e5/e7/e9 at -q 99.7 and 99.9 (the main sweep stops at 99.5, while avifenc's
  includes its highest setting, -q 100);
- lossless: cjxl -q 100 (exact 16-bit), avifenc -l at 10 and 12 bits (RGB coded with the
  identity matrix; exact at that bit depth, so the only error is rounding the 16-bit source).
- JPEG XL lossless of the same 10- and 12-bit roundings of the source that AVIF's lossless
  modes code (cjxl -d 0 --override_bitdepth), so the lossless sizes can be compared at equal
  precision.
- cjxl e5/e7/e9 at --distance 0.1 and 0.05. -q 99.9 is distance 0.109, and smaller
  distances go further; below 0.05 cjxl produces the same file as at 0.05.
One job at a time; resumable. Output: results/archive.jsonl.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bench import tools  # noqa: E402
import run_rd  # noqa: E402

LOSSLESS_AVIF = ("--cicp", "9/16/0", "-l")  # later --cicp overrides the default 9/16/9
EXTRA = [tools.Config("avif-s6-lossless", "avif", 6, extra=LOSSLESS_AVIF, rd=False),
         tools.Config("avif-s6-12bit-lossless", "avif", 6, depth=12, extra=LOSSLESS_AVIF, rd=False)]
PLAN = ([(c, q) for c in ("jxl-e5", "jxl-e7", "jxl-e9") for q in (99.7, 99.9)]
        + [("jxl-e7", 100), ("avif-s6-lossless", 100), ("avif-s6-12bit-lossless", 100)])


def jxl_lossless_at_depth(src, bits, work):
    """cjxl e7 lossless of the source rounded to `bits` per sample; metrics against the 16-bit source."""
    import shutil
    import tempfile
    import numpy as np
    from bench import pngio
    d = Path(tempfile.mkdtemp(dir=work))
    try:
        img = pngio.read_png(src)
        top = (1 << bits) - 1
        q = np.round(np.round(img.astype(np.float64) * top / 65535) * 65535 / top).astype(np.uint16)
        qpng, enc, dec = d / "q.png", d / "x.jxl", d / "x.png"
        pngio.write_png(qpng, q, cicp=pngio.read_cicp(src))
        enc_wall, enc_cpu = tools.timed([tools.tool("cjxl"), str(qpng), str(enc), "-d", "0", "-e", "7",
                                         f"--override_bitdepth={bits}", "--num_threads=0", "--quiet"])
        dec_wall, dec_cpu = tools.timed([tools.tool("djxl"), str(enc), str(dec), "--bits_per_sample=16",
                                         "--num_threads=0", "--quiet"])
        ba_max, ba_p3 = tools.butteraugli(src, dec)
        h, w = img.shape[:2]
        n = enc.stat().st_size
        return dict(image=Path(src).stem, config=f"jxl-e7-lossless-{bits}bit", codec="jxl", q=100, w=w, h=h,
                    bytes=n, bpp=8.0 * n / (w * h), enc_wall=enc_wall, enc_cpu=enc_cpu, dec_wall=dec_wall,
                    dec_cpu=dec_cpu, ba_max=ba_max, ba_p3=ba_p3, ssim2=tools.ssimulacra2(src, dec), lossless=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def jxl_distance(src, effort, dist, work):
    """cjxl at an explicit butteraugli distance; same measurements as run_rd.job."""
    import shutil
    import tempfile
    d = Path(tempfile.mkdtemp(dir=work))
    try:
        enc, dec = d / "x.jxl", d / "x.png"
        h, w = run_rd._dims(Path(src))
        enc_wall, enc_cpu = tools.timed([tools.tool("cjxl"), str(src), str(enc), "-d", f"{dist:g}", "-e", str(effort),
                                         "--num_threads=0", "--quiet"])
        dec_wall, dec_cpu = tools.timed(tools.CONFIGS["jxl-e7"].decode_cmd(enc, dec))
        ba_max, ba_p3 = tools.butteraugli(src, dec)
        n = enc.stat().st_size
        return dict(image=Path(src).stem, config=f"jxl-e{effort}", codec="jxl", q=f"d{dist:g}", distance=dist,
                    w=w, h=h, bytes=n, bpp=8.0 * n / (w * h), enc_wall=enc_wall, enc_cpu=enc_cpu,
                    dec_wall=dec_wall, dec_cpu=dec_cpu, ba_max=ba_max, ba_p3=ba_p3,
                    ssim2=tools.ssimulacra2(src, dec), lossless=False)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    for c in EXTRA:
        tools.CONFIGS[c.name] = c
    out = ROOT / "results/archive.jsonl"
    done = set()
    if out.exists():
        done = {(r["image"], r["config"], r["q"]) for r in map(json.loads, out.read_text().splitlines())}
    imgs = sorted((ROOT / "corpus/hdr").glob("*.png"))
    work = ROOT / "work/archive"
    work.mkdir(parents=True, exist_ok=True)
    todo = [(p, c, q) for c, q in PLAN for p in imgs if (p.stem, c, q) not in done]
    todo += [(p, f"jxl-e7-lossless-{b}bit", 100) for b in (10, 12) for p in imgs
             if (p.stem, f"jxl-e7-lossless-{b}bit", 100) not in done]
    todo += [(p, f"jxl-e{e}", f"d{dist:g}") for e in (5, 7, 9) for dist in (0.1, 0.05) for p in imgs
             if (p.stem, f"jxl-e{e}", f"d{dist:g}") not in done]
    print(f"{len(todo)} jobs", flush=True)
    with open(out, "a") as f:
        for k, (p, c, q) in enumerate(todo, 1):
            if isinstance(q, str):
                r = jxl_distance(str(p), int(c.split("-e")[1]), float(q[1:]), work)
            elif c.startswith("jxl-e7-lossless-"):
                r = jxl_lossless_at_depth(str(p), int(c.split("-")[-1][:-3]), work)
            else:
                r = run_rd.job(str(p), c, q, str(work))
                r["lossless"] = q == 100
            f.write(json.dumps(r) + "\n")
            f.flush()
            if k % 20 == 0 or k == len(todo):
                print(f"{k}/{len(todo)} {r['image']} {c} {q} bpp={r['bpp']:.2f} ba_max={r['ba_max']:.3f}", flush=True)


if __name__ == "__main__":
    main()
