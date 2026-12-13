#!/usr/bin/env python3
"""Rate-distortion sweep on the 8-bit SDR corpus (corpus/sdr-photo, scripts/make_sdr_corpus.py).

Same method as the HDR sweep (run_rd.py), with SDR settings:
- input: 8-bit sRGB PNG; outputs decoded to 8 bits, as a browser or viewer shows them;
- AVIF: 8-bit 4:4:4 at speeds 8/6/4, 8-bit 4:2:0 (what most sites serve), 10-bit 4:4:4;
  avifenc's default tune (iq); no --cicp, so avifenc keeps the PNG's sRGB signalling;
- butteraugli with --intensity_target 203 (SDR white at 203 nits, as in run_anchor.py).
The libjpeg-turbo anchor that defines the quality tiers is in the same output file
(config "jpeg-turbo-444"), plus jpegli and libjpeg-turbo 4:2:0 for context.

One job at a time by default (-j 1); resumable.

  scripts/run_sdr.py [-j 1]
"""
import argparse
import json
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import tools  # noqa: E402

CORPUS = ROOT / "corpus/sdr-photo"
OUT = ROOT / "results/rd_sdr.jsonl"
SDR_WHITE_NITS = 203

JXL_Q = [40, 50, 60, 70, 75, 80, 83, 85, 87, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99]
AVIF_Q = [40, 50, 60, 65, 70, 75, 78, 81, 84, 87, 90, 92, 94, 96, 98, 100]
JPEG_Q = [50, 60, 70, 75, 80, 85, 88, 90, 92, 94, 95, 96, 97, 98, 99, 100]

# name: (codec, encode args, grid)
CONFIGS = {
    "jxl-e5": ("jxl", ["-e", "5"], JXL_Q),
    "jxl-e7": ("jxl", ["-e", "7"], JXL_Q),
    "jxl-e9": ("jxl", ["-e", "9"], JXL_Q),
    "avif-s8": ("avif", ["-s", "8", "-d", "8", "-y", "444"], AVIF_Q),
    "avif-s6": ("avif", ["-s", "6", "-d", "8", "-y", "444"], AVIF_Q),
    "avif-s4": ("avif", ["-s", "4", "-d", "8", "-y", "444"], AVIF_Q),
    "avif-s6-420": ("avif", ["-s", "6", "-d", "8", "-y", "420"], AVIF_Q),
    "avif-s6-10bit": ("avif", ["-s", "6", "-d", "10", "-y", "444"], AVIF_Q),
    "jpeg-turbo-444": ("jpeg", ["-sample", "1x1"], JPEG_Q),
    "jpeg-turbo-420": ("jpeg", ["-sample", "2x2"], JPEG_Q),
    "jpegli-444": ("jpegli", ["--chroma_subsampling=444"], JPEG_Q),
}


def encode_decode(cfg, src, d, q):
    codec, args, _ = CONFIGS[cfg]
    if codec == "jxl":
        enc = d / "x.jxl"
        ecmd = [tools.tool("cjxl"), str(src), str(enc), "-q", f"{q:g}", *args, "--num_threads=0", "--quiet"]
        dcmd = [tools.tool("djxl"), str(enc), str(d / "x.png"), "--bits_per_sample=8", "--num_threads=0", "--quiet"]
    elif codec == "avif":
        enc = d / "x.avif"
        ecmd = [tools.tool("avifenc"), "-q", f"{q:g}", *args, "-j", "1", str(src), str(enc)]
        dcmd = [tools.tool("avifdec"), "-d", "8", "-j", "1", "--codec", "dav1d", str(enc), str(d / "x.png")]
    else:
        ppm = d / "o.ppm"
        tools.run(["convert", str(src), "-depth", "8", f"ppm:{ppm}"])
        enc = d / "x.jpg"
        if codec == "jpegli":
            ecmd = [tools.tool("cjpegli"), str(ppm), str(enc), "-q", f"{q:g}", *args, "--quiet"]
        else:
            ecmd = ["cjpeg", "-quality", f"{q:g}", *args, "-optimize", "-outfile", str(enc), str(ppm)]
        dcmd = ["sh", "-c", f"djpeg -outfile {d / 'x.ppm'} {enc} && convert {d / 'x.ppm'} {d / 'x.png'}"]
    enc_wall, enc_cpu = tools.timed(ecmd)
    dec_wall, dec_cpu = tools.timed(dcmd)
    return enc, d / "x.png", enc_wall, enc_cpu, dec_wall, dec_cpu


def butteraugli(a, b):
    out = tools.run([tools.tool("butteraugli_main"), str(a), str(b), "--pnorm", "3",
                     "--intensity_target", str(SDR_WHITE_NITS)]).stdout
    return float(out.split()[0]), float(out.split("3-norm:")[1].split()[0])


def job(img, cfg, q, workdir):
    src = Path(img)
    d = Path(tempfile.mkdtemp(dir=workdir))
    try:
        enc, dec, ew, ec, dw, dc = encode_decode(cfg, src, d, q)
        from PIL import Image
        w, h = Image.open(src).size
        ba_max, ba_p3 = butteraugli(src, dec)
        n = enc.stat().st_size
        return dict(image=src.stem, config=cfg, codec=CONFIGS[cfg][0], q=q, w=w, h=h, bytes=n, bpp=8.0 * n / (w * h),
                    enc_wall=ew, enc_cpu=ec, dec_wall=dw, dec_cpu=dc, ba_max=ba_max, ba_p3=ba_p3,
                    ssim2=tools.ssimulacra2(src, dec))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", "--jobs", type=int, default=1)
    ap.add_argument("--configs", default=",".join(CONFIGS))
    args = ap.parse_args()
    imgs = sorted(CORPUS.glob("*.png"))
    done = set()
    if OUT.exists():
        done = {(r["image"], r["config"], r["q"]) for r in map(json.loads, OUT.read_text().splitlines())}
    # Anchors first (they are cheap and define the tiers), then the codecs, image by image.
    order = sorted(args.configs.split(","), key=lambda c: (CONFIGS[c][0] not in ("jpeg", "jpegli"), c))
    todo = [(str(p), c, q) for c in order for p in imgs for q in CONFIGS[c][2] if (p.stem, c, q) not in done]
    print(f"{len(todo)} jobs ({len(done)} done)", flush=True)
    wd = ROOT / "work/sdr"
    wd.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.jobs) as ex, open(OUT, "a") as f:
        futs = {ex.submit(job, *t, str(wd)): t for t in todo}
        for n, fut in enumerate(as_completed(futs), 1):
            try:
                r = fut.result()
            except Exception as e:
                print(f"FAILED {futs[fut]}: {e}", flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} {r['image']} {r['config']} q{r['q']} bpp={r['bpp']:.3f} "
                      f"s2={r['ssim2']:.2f} ba3={r['ba_p3']:.3f}", flush=True)


if __name__ == "__main__":
    main()
