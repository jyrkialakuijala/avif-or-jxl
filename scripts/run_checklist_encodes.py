#!/usr/bin/env python3
"""Encodes for checklist items 7, 12 and 16 (docs/codec-benchmark-checklist.md). One core:
run it under taskset -c <core>; the thread-count tests then share that core, which does not
change their output.

- small: fixed overhead and density on small images.
    * the smallest files: 1x1 and 8x8 grey, lossy and lossless;
    * the 24 Kodak images downscaled (Lanczos) to 64, 128 and 256 pixels on the long side and
      swept like run_sdr.py (cjxl e7, avifenc s6 4:4:4 and 4:2:0, libjpeg-turbo 4:4:4 anchor).
      Output: results/small_images.jsonl, results/rd_small.jsonl.
- determinism: is the output the same for 1, 2, 4 and 8 threads and on a repeat run? Encoded
  bytes and decoded pixels, 6 HDR 2k images and 6 SDR images, at -q 90; and do dav1d and
  libaom decode an AVIF to identical pixels? Output: results/determinism.jsonl.
- memory: peak RSS of decoding (src/decode_bench, from memory to 16-bit RGB, 1 thread) for the
  2k and 8k timing images at the q90 setting. Output: results/decode_memory.jsonl.

  scripts/run_checklist_encodes.py small determinism memory
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bench import pngio, tools  # noqa: E402
import run_sdr  # noqa: E402

SMALL_SIZES = [64, 128, 256]
SMALL_CONFIGS = ["jxl-e7", "avif-s6", "avif-s6-420", "jpeg-turbo-444"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def small():
    wd = ROOT / "work/small"
    wd.mkdir(parents=True, exist_ok=True)
    out = []
    for n in (1, 8):
        src = wd / f"grey{n}.png"
        Image.new("RGB", (n, n), (128, 128, 128)).save(src)
        d = Path(tempfile.mkdtemp(dir=wd))
        for name, cmd, f in [
            ("jxl lossy", [tools.tool("cjxl"), src, d / "a.jxl", "-q", "90", "--quiet"], "a.jxl"),
            ("jxl lossless", [tools.tool("cjxl"), src, d / "b.jxl", "-d", "0", "--quiet"], "b.jxl"),
            ("avif lossy", [tools.tool("avifenc"), "-q", "90", "-s", "6", src, d / "c.avif"], "c.avif"),
            ("avif lossless", [tools.tool("avifenc"), "-l", "-s", "6", src, d / "e.avif"], "e.avif"),
            ("jpeg", ["sh", "-c", f"convert {src} ppm:- | cjpeg -quality 90 -optimize > {d / 'f.jpg'}"], "f.jpg"),
            ("webp lossy", [tools.tool("cwebp"), "-quiet", "-q", "90", src, "-o", d / "g.webp"], "g.webp"),
        ]:
            tools.run([str(c) for c in cmd])
            out.append(dict(kind="minimal", size=n, format=name, bytes=(d / f).stat().st_size))
        shutil.rmtree(d)
    (ROOT / "results/small_images.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
    for r in out:
        print(r, flush=True)

    # Thumbnails of the Kodak images, swept with run_sdr's settings.
    thumbs = wd / "thumbs"
    thumbs.mkdir(exist_ok=True)
    for p in sorted((ROOT / "corpus/sdr-photo").glob("kodim*.png")):
        im = Image.open(p).convert("RGB")
        for s in SMALL_SIZES:
            t = thumbs / f"{p.stem}_{s}.png"
            if not t.exists():
                f = s / max(im.size)
                im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS).save(t)
    res = ROOT / "results/rd_small.jsonl"
    done = {(r["image"], r["config"], r["q"]) for r in map(json.loads, res.read_text().splitlines())} if res.exists() else set()
    with open(res, "a") as f:
        for t in sorted(thumbs.glob("*.png")):
            for c in SMALL_CONFIGS:
                for q in run_sdr.CONFIGS[c][2]:
                    if (t.stem, c, q) in done:
                        continue
                    r = run_sdr.job(str(t), c, q, str(wd))
                    r["side"] = int(t.stem.rsplit("_", 1)[1])
                    f.write(json.dumps(r) + "\n")
    print("small: done", flush=True)


def determinism():
    wd = ROOT / "work/determinism"
    wd.mkdir(parents=True, exist_ok=True)
    hdr = sorted((ROOT / "corpus/hdr").glob("*.png"))[::4][:6]
    sdr = [ROOT / "corpus/sdr-photo" / f"{n}.png" for n in
           ("kodim05", "kodim23", "ic_cathedral", "ic_leaves_iso_1600_crop", "syn_ui", "syn_gradient_sky")]
    out = []
    for src in hdr + sdr:
        kind = "hdr" if "hdr" in str(src.parent) else "sdr"
        for c in ("jxl-e7", "avif-s6"):
            cfg = tools.CONFIGS[c]
            files, pix = {}, {}
            for threads, rep in ((1, 0), (1, 1), (2, 0), (4, 0), (8, 0)):
                enc = wd / f"x{threads}_{rep}.{cfg.codec}"
                cmd = cfg.encode_cmd(src, enc, 90, threads=threads)
                if kind == "sdr" and cfg.codec == "avif":  # SDR input: keep its sRGB signalling, 8-bit
                    cmd = [tools.tool("avifenc"), "-q", "90", "-s", "6", "-d", "8", "-y", "444", "-j", str(threads),
                           str(src), str(enc)]
                tools.run(cmd)
                files[(threads, rep)] = sha(enc)
                for dt in (1, 8):
                    dec = wd / "d.png"
                    tools.run(cfg.decode_cmd(enc, dec, threads=dt))
                    pix[(threads, rep, dt)] = hashlib.sha256(pngio.read_png(dec).tobytes()).hexdigest()[:16]
            rec = dict(image=src.stem, set=kind, config=c,
                       repeat_identical=files[(1, 0)] == files[(1, 1)],
                       threads_identical_bytes=len({files[k] for k in files}) == 1,
                       distinct_files=len(set(files.values())),
                       decoder_threads_identical=all(pix[(t, r, 1)] == pix[(t, r, 8)] for t, r in files),
                       distinct_decodes=len(set(pix.values())))
            if cfg.codec == "avif":
                enc = wd / "x1_0.avif"
                a, b = wd / "dav1d.png", wd / "aom.png"
                tools.run([tools.tool("avifdec"), "-d", "16", "--codec", "dav1d", str(enc), str(a)])
                tools.run([tools.tool("avifdec"), "-d", "16", "--codec", "aom", str(enc), str(b)])
                rec["dav1d_equals_libaom"] = bool(np.array_equal(pngio.read_png(a), pngio.read_png(b)))
            out.append(rec)
            print(rec, flush=True)
    (ROOT / "results/determinism.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))


def memory():
    wd = ROOT / "work/timing"
    timing = [json.loads(l) for l in open(ROOT / "results/timing.jsonl")]
    qs = {(r["image"], r["config"], r["tier"]): r["q"] for r in timing}
    images = sorted({r["image"] for r in timing})
    out = []
    for size in ("2k", "8k"):
        for c in ("jxl-e7", "avif-s6"):
            cfg = tools.CONFIGS[c]
            for im in images:
                src = wd / f"{im}_{size}.png"
                enc = ROOT / "work" / f"mem.{cfg.codec}"
                tools.run(cfg.encode_cmd(src, enc, qs[(im, c, 90)], threads=1))
                for threads in (1, 4):
                    wall, cpu, rss = tools.timed_rss([tools.tool("decode_bench"), str(enc), str(threads), "1"])
                    w, h = (2048, 1024) if size == "2k" else (8192, 4096)
                    rec = dict(image=im, size=size, config=c, threads=threads, dec_rss_mib=rss,
                               output_buffer_mib=w * h * 6 / 2 ** 20, file_mib=enc.stat().st_size / 2 ** 20)
                    out.append(rec)
                    print(rec, flush=True)
    (ROOT / "results/decode_memory.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))


if __name__ == "__main__":
    for part in sys.argv[1:]:
        {"small": small, "determinism": determinism, "memory": memory}[part]()
