#!/usr/bin/env python3
"""Explore avifenc/libaom options that might make AVIF compress these HDR images better.

Every variant is avifenc -s 6, 10-bit 4:4:4 (the default configuration of the main study)
with extra options. Each is swept over a quality grid on the *tuning* half of the corpus;
the analysis (scripts/analyze_explore.py) measures bits needed at the q85..q98 targets of
the main study, relative to stock avifenc. Promising combinations are then checked on the
*held-out* half, which plays no part in choosing them.

  scripts/explore_avif.py --family tune    # tune modes + one-at-a-time ablation of tune=iq
  scripts/explore_avif.py --family flags   # other encoder options, on top of tune=iq
  scripts/explore_avif.py --family combo --split all

Results are appended to results/avif_explore.jsonl (resumable, like run_rd.py).
"""
import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bench import tools  # noqa: E402
from bench.rng import Rng  # noqa: E402

SPLIT_SEED = 20261213
Q_GRID = [64, 70, 75, 79, 82, 85, 87, 89, 91, 93, 95, 97, 99]


def a(*kv):
    out = []
    for x in kv:
        out += ["-a", x]
    return tuple(out)


# name -> (extra avifenc arguments, description). "base" is stock avifenc (tune=iq implied).
TUNE = {
    "base": ((), "avifenc default (tune=iq)"),
    "tune-ssimulacra2": (a("tune=ssimulacra2"), "tune=ssimulacra2"),
    "tune-ssim": (a("tune=ssim"), "tune=ssim (libavif's default before tune=iq)"),
    "tune-psnr": (a("tune=psnr"), "tune=psnr (libaom's own default)"),
    # tune=iq with one of its settings put back to libaom's default
    "iq-no-qm": (a("enable-qm=0"), "quantisation matrices off"),
    "iq-qm-4-10": (a("qm-min=4", "qm-max=10"), "QM range 4-10 (all-intra default) instead of 2-10"),
    "iq-sharp0": (a("sharpness=0"), "sharpness 0 instead of 7"),
    "iq-dist-psnr": (a("dist-metric=psnr"), "RD distortion PSNR instead of QM-PSNR"),
    "iq-cdef1": (a("enable-cdef=1"), "CDEF always on instead of adaptive"),
    "iq-no-chroma-dq": (a("enable-chroma-deltaq=0"), "no chroma delta-q (4:4:4: chroma AC +24 removed)"),
    "iq-dq-objective": (a("deltaq-mode=1"), "delta-q objective instead of variance boost"),
    "iq-screen1": (a("screen-detection-mode=1"), "standard screen-content detection"),
    "iq-no-adapt-sharp": (a("enable-adaptive-sharpness=0"), "adaptive sharpness off"),
}
FLAGS = {
    "dq-off": (a("deltaq-mode=0"), "no delta-q"),
    "dq-perceptual-ai": (a("deltaq-mode=3"), "delta-q perceptual (all-intra)"),
    "dq-hdr": (a("deltaq-mode=5"), "delta-q HDR (by block brightness)"),
    "vb-50": (a("deltaq-strength=50"), "variance boost strength 50%"),
    "vb-150": (a("deltaq-strength=150"), "variance boost strength 150%"),
    "vb-200": (a("deltaq-strength=200"), "variance boost strength 200%"),
    "sharp2": (a("sharpness=2"), "sharpness 2"),
    "sharp4": (a("sharpness=4"), "sharpness 4"),
    "qm-0-8": (a("qm-min=0", "qm-max=8"), "QM range 0-8 (steeper matrices)"),
    "qm-4-15": (a("qm-min=4", "qm-max=15"), "QM range 4-15 (flatter at high quality)"),
    "qm-6-12": (a("qm-min=6", "qm-max=12"), "QM range 6-12"),
    "cdef0": (a("enable-cdef=0"), "CDEF off"),
    "lr1": (a("enable-restoration=1"), "loop restoration on"),
    "mc-ycgco": (("--cicp", "9/16/8"), "YCgCo matrix instead of BT.2020 NCL"),
    "mc-identity": (("--cicp", "9/16/0"), "identity matrix (RGB/GBR coding)"),
    "tx64-0": (a("enable-tx64=0"), "no 64-point transforms"),
}
# filled in after the screening rounds (see docs/avif-flags.md)
COMBO = {
    # Stock avifenc again, run alongside the combinations: the screening "base" was timed while
    # other jobs were running, so encode CPU is compared against this control instead.
    "base-ctl": ((), "avifenc default, timing control"),
    "c-pai-qm08": (a("deltaq-mode=3", "qm-min=0", "qm-max=8"), "delta-q perceptual + QM 0-8"),
    "c-pai-qm08-sharp4": (a("deltaq-mode=3", "qm-min=0", "qm-max=8", "sharpness=4"),
                          "delta-q perceptual + QM 0-8 + sharpness 4"),
    "c-qm08-sharp4": (a("qm-min=0", "qm-max=8", "sharpness=4"), "QM 0-8 + sharpness 4"),
    "c-ts2-pai": (a("tune=ssimulacra2", "deltaq-mode=3"), "tune=ssimulacra2 + delta-q perceptual"),
    "c-ts2-qm08": (a("tune=ssimulacra2", "qm-min=0", "qm-max=8"), "tune=ssimulacra2 + QM 0-8"),
    "c-ts2-pai-qm08": (a("tune=ssimulacra2", "deltaq-mode=3", "qm-min=0", "qm-max=8"),
                       "tune=ssimulacra2 + delta-q perceptual + QM 0-8"),
}


def variants(family):
    return {"tune": TUNE, "flags": FLAGS, "combo": COMBO}[family]


def all_variants():
    return {**TUNE, **FLAGS, **COMBO}


def split_images(images):
    """Deterministic half split: (tuning, held-out), stratified by compressibility.

    Images are ordered by the bits cjxl -e 7 -q 90 needs (from the main sweep), paired with
    their neighbour, and one of each pair goes to each half (choice by xoshiro256**). An
    unstratified shuffle put all five clear-sky images in one half, and those are exactly the
    images on which the two formats differ most."""
    bpp = {}
    for line in (ROOT / "results/rd_hdr.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["config"] == "jxl-e7" and r["q"] == 90:
            bpp[r["image"]] = r["bpp"]
    xs = sorted(images, key=lambda im: (bpp[im], im))
    rng = Rng(SPLIT_SEED)
    tune, hold = [], []
    for i in range(0, len(xs) - 1, 2):
        pair = [xs[i], xs[i + 1]]
        k = rng.below(2)
        tune.append(pair[k])
        hold.append(pair[1 - k])
    if len(xs) % 2:
        tune.append(xs[-1])
    return sorted(tune), sorted(hold)


def config_for(name):
    extra, _ = all_variants()[name]
    return tools.Config("avx-" + name, "avif", 6, extra=tuple(extra), rd=False)


def job(img, name, q, workdir):
    import run_rd
    cfg = config_for(name)
    tools.CONFIGS[cfg.name] = cfg
    r = run_rd.job(img, cfg.name, q, workdir)
    r["variant"] = name
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", choices=["tune", "flags", "combo"], required=True)
    ap.add_argument("--variants", default="", help="comma-separated subset")
    ap.add_argument("--split", choices=["tune", "holdout", "all"], default="tune")
    ap.add_argument("--out", default=str(ROOT / "results/avif_explore.jsonl"))
    ap.add_argument("-j", "--jobs", type=int, default=max(1, os.cpu_count() // 2))
    args = ap.parse_args()

    imgs = sorted((ROOT / "corpus/hdr").glob("*.png"))
    tune_set, hold_set = split_images([p.stem for p in imgs])
    keep = {"tune": tune_set, "holdout": hold_set, "all": tune_set + hold_set}[args.split]
    imgs = [p for p in imgs if p.stem in keep]
    names = args.variants.split(",") if args.variants else list(variants(args.family))

    out = Path(args.out)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["image"], r["variant"], r["q"]))
    todo = [(str(p), n, q) for n in names for p in imgs for q in Q_GRID if (p.stem, n, q) not in done]
    print(f"{len(todo)} jobs ({len(names)} variants x {len(imgs)} images x {len(Q_GRID)} q)", flush=True)

    workdir = ROOT / "work/explore"
    workdir.mkdir(parents=True, exist_ok=True)
    n = 0
    with ProcessPoolExecutor(args.jobs) as ex, open(out, "a") as f:
        futs = {ex.submit(job, *t, str(workdir)): t for t in todo}
        for fut in as_completed(futs):
            n += 1
            try:
                r = fut.result()
            except Exception as e:
                print(f"FAILED {futs[fut]}: {e}", flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} {r['image']} {r['variant']} q{r['q']} bpp={r['bpp']:.3f} "
                      f"s2={r['ssim2']:.2f} ba3={r['ba_p3']:.3f}", flush=True)


if __name__ == "__main__":
    main()
