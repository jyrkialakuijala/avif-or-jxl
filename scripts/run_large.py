#!/usr/bin/env python3
"""Large-image (8192x4096) study: do the formats' internal partitioning schemes (AV1 tiles,
JPEG XL groups / DC groups) leave seams or other global artefacts?

For each 8k image x config x quality tier (using the -q setting that reaches the tier on the
2k corpus, from results/summary.json):
  1. Encode the full image multithreaded (wall time, CPU time, peak RSS), decode.
  2. Global butteraugli (max, 3-norm) and ssimulacra2.
  3. Seam analysis on the residual (decoded - original, PQ code values, BT.2020 luma
     weights): mean |horizontal / vertical step of the residual| on lines at multiples of P,
     relative to the other 64-aligned lines (which are block boundaries for both codecs).
     A ratio near 1.0 means partition boundaries at period P are no worse than any block edge.
     The same is done on butteraugli's per-pixel distortion map.
  4. Context penalty: each 2048x2048 region is also encoded on its own at the same setting;
     its quality inside the full encode is compared with the standalone encode.
Writes results/large.jsonl (one line per image/config/tier) and keeps decoded images in
work/large for the report's visual crops.
"""
import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import pngio, tools  # noqa: E402

CONFIGS = ["jxl-e7", "avif-s6", "avif-s6-autotile", "avif-s6-grid"]
BASE_CFG = {"avif-s6-autotile": "avif-s6", "avif-s6-grid": "avif-s6"}  # quality setting borrowed from
TIERS = [85, 90, 95, 98]
PERIODS = [128, 256, 512, 1024, 2048, 4096]
CROP = 2048
THREADS = 16
LUMA = np.array([0.2627, 0.6780, 0.0593], np.float32)


def read_pfm(path):
    with open(path, "rb") as f:
        assert f.readline().strip() in (b"Pf", b"PF")
        w, h = map(int, f.readline().split())
        scale = float(f.readline())
        data = np.fromfile(f, "<f4" if scale < 0 else ">f4")
    ch = data.size // (w * h)
    img = data.reshape(h, w, ch) if ch > 1 else data.reshape(h, w)
    return img[::-1]  # PFM rows are bottom-to-top


def line_profiles(a):
    """Mean |step| between adjacent columns (x) and rows (y) of a 2-D array."""
    dx = np.abs(np.diff(a, axis=1)).mean(axis=0)  # dx[i] = step between columns i and i+1
    dy = np.abs(np.diff(a, axis=0)).mean(axis=1)
    return dx, dy


NEIGHBOR_OFFSETS = 64 * np.array([-4, -3, -2, -1, 1, 2, 3, 4])


def seam_ratios(step, n):
    """step[i] is the mean |step| across line i+1 (between pixel i and i+1).
    For every line at a multiple of P, compare its step with the median step of the nearby
    64-aligned lines (within +-256 px) that are not multiples of P. Multiples of 64 are
    superblock / large-transform edges for both codecs, so this isolates what is special about
    period-P partition boundaries while keeping the local content the same.
    Returns, per P, the mean of those local ratios over all lines at multiples of P.
    1.0 = partition boundaries look like any other block edge."""
    out = {}
    for p in PERIODS:
        lines = np.arange(p, n, p)
        if not lines.size:
            continue
        ratios = []
        for b in lines:
            nb = b + NEIGHBOR_OFFSETS
            nb = nb[(nb > 0) & (nb < n) & (nb % p != 0)]
            ref = np.median(step[nb - 1])
            if ref > 0:
                ratios.append(step[b - 1] / ref)
        out[str(p)] = float(np.mean(ratios)) if ratios else None
    return out


def profile_ratios(profile, n):
    """For a per-line distortion profile (mean butteraugli per column), compare lines adjacent to
    multiples of P with lines adjacent to other multiples of 64."""
    near = lambda m: (m[:, None] + np.array([-1, 0])[None, :]).ravel()  # noqa: E731
    out = {}
    for p in PERIODS:
        if p >= n:
            continue
        on_lines = np.arange(p, n, p)
        base_lines = np.array([x for x in range(64, n, 64) if x % p])
        on = profile[near(on_lines)].mean()
        base = profile[near(base_lines)].mean()
        out[str(p)] = float(on / base) if base > 0 else None
    return out


def encode_decode(cfg, src, enc, dec, q, threads):
    wall, cpu, rss = tools.timed_rss(cfg.encode_cmd(src, enc, q, threads=threads))
    dwall, dcpu, drss = tools.timed_rss(cfg.decode_cmd(enc, dec, threads=threads))
    return dict(bytes=enc.stat().st_size, enc_wall=wall, enc_cpu=cpu, enc_rss_mib=rss,
                dec_wall=dwall, dec_cpu=dcpu, dec_rss_mib=drss)


def crop_job(args):
    """Standalone encode of one crop + metrics of both standalone and in-context versions."""
    cfg_name, q, orig_crop, ctx_crop, d = args
    cfg = tools.CONFIGS[cfg_name]
    d = Path(d)
    enc, dec = d / f"alone.{cfg.codec}", d / "alone.png"
    tools.run(cfg.encode_cmd(orig_crop, enc, q, threads=1))
    tools.run(cfg.decode_cmd(enc, dec, threads=1))
    a_max, a_p3 = tools.butteraugli(orig_crop, dec)
    c_max, c_p3 = tools.butteraugli(orig_crop, ctx_crop)
    return dict(alone_bytes=enc.stat().st_size,
                alone_ba_p3=a_p3, alone_ba_max=a_max, alone_ssim2=tools.ssimulacra2(orig_crop, dec),
                ctx_ba_p3=c_p3, ctx_ba_max=c_max, ctx_ssim2=tools.ssimulacra2(orig_crop, ctx_crop))


CROP_CONFIGS = {"jxl-e7", "avif-s6"}
CROP_TIERS = {90, 98}


def one(image: Path, cfg_name: str, tier: int, q: float, crop_pool: ProcessPoolExecutor):
    cfg = tools.CONFIGS[cfg_name]
    wd = ROOT / "work/large" / f"{image.stem}__{cfg_name}__q{tier}"
    wd.mkdir(parents=True, exist_ok=True)
    enc, dec = wd / f"full.{cfg.codec}", wd / "full.png"
    rec = dict(image=image.stem, config=cfg_name, tier=tier, q=q)
    rec.update(encode_decode(cfg, image, enc, dec, q, THREADS))

    orig = pngio.read_png(image)
    out = pngio.read_png(dec)
    h, w = orig.shape[:2]
    rec.update(w=w, h=h, bpp=8.0 * rec["bytes"] / (w * h))

    distmap = wd / "distmap.pfm"
    rec["ba_max"], rec["ba_p3"] = tools.butteraugli(image, dec, rawdistmap=distmap)
    rec["ssim2"] = tools.ssimulacra2(image, dec)

    # Seams in the residual (in 10-bit PQ code-value units for readability).
    res = ((out.astype(np.float32) - orig.astype(np.float32)) / 64.0) @ LUMA
    dx, dy = line_profiles(res)
    rec["seam_resid_x"] = seam_ratios(dx, w)
    rec["seam_resid_y"] = seam_ratios(dy, h)
    # Content control: the same statistic on the original image itself.
    ox, oy = line_profiles((orig.astype(np.float32) / 64.0) @ LUMA)
    rec["seam_content_x"] = seam_ratios(ox, w)
    rec["seam_content_y"] = seam_ratios(oy, h)
    rec["resid_rms"] = float(np.sqrt(np.mean(res ** 2)))
    # Seams in butteraugli's distortion map.
    dm = read_pfm(distmap)
    rec["seam_ba_x"] = profile_ratios(dm.mean(axis=0), w)
    rec["seam_ba_y"] = profile_ratios(dm.mean(axis=1), h)
    # Low-frequency (per 256x256 block) mean residual: a tiling scheme with per-tile decisions
    # could show up as block-to-block brightness offsets.
    blk = res[: h // 256 * 256, : w // 256 * 256].reshape(h // 256, 256, w // 256, 256).mean(axis=(1, 3))
    rec["block_mean_resid_std"] = float(blk.std())
    np.save(wd / "colprofile_ba.npy", dm.mean(axis=0))
    np.save(wd / "colstep_resid.npy", dx)
    np.save(wd / "rowstep_resid.npy", dy)
    distmap.unlink()

    # Context penalty: 2048x2048 regions, standalone vs inside the full encode
    # (default configs at quality 90 and 98 only; it is the expensive part of this study).
    if cfg_name not in CROP_CONFIGS or tier not in CROP_TIERS:
        return rec
    jobs = []
    for cy in range(0, h, CROP):
        for cx in range(0, w, CROP):
            cd = wd / f"crop_{cx}_{cy}"
            cd.mkdir(exist_ok=True)
            oc, xc = cd / "orig.png", cd / "ctx.png"
            pngio.write_png(oc, orig[cy:cy + CROP, cx:cx + CROP], cicp=pngio.CICP_BT2100_PQ, level=1)
            pngio.write_png(xc, out[cy:cy + CROP, cx:cx + CROP], cicp=pngio.CICP_BT2100_PQ, level=1)
            jobs.append((cfg_name, q, str(oc), str(xc), str(cd)))
    crops = list(crop_pool.map(crop_job, jobs))
    for (_, _, oc, _, cd), c in zip(jobs, crops):
        c["region"] = Path(cd).name
        shutil.rmtree(cd, ignore_errors=True)
    rec["crops"] = crops
    rec["standalone_total_bytes"] = int(sum(c["alone_bytes"] for c in crops))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results/large.jsonl"))
    ap.add_argument("--metric", default="ba_p3", help="metric whose tier q-settings are used")
    ap.add_argument("--images", default="")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--tiers", default=",".join(map(str, TIERS)))
    args = ap.parse_args()
    summary = json.loads((ROOT / "results/summary.json").read_text())
    qset = summary["q_settings"][args.metric]
    imgs = sorted((ROOT / "corpus/hdr8k").glob("*.png"))
    if args.images:
        imgs = [p for p in imgs if p.stem in args.images.split(",")]
    out = Path(args.out)
    done = set()
    if out.exists():
        done = {(r["image"], r["config"], r["tier"]) for r in map(json.loads, out.read_text().splitlines())}
    with ProcessPoolExecutor(8) as crop_pool, open(out, "a") as f:
        for img in imgs:
            for c in args.configs.split(","):
                for t in map(int, args.tiers.split(",")):
                    if (img.stem, c, t) in done:
                        continue
                    q = qset[str(t)][BASE_CFG.get(c, c)]["median_q"]
                    # Settings as a user would type them: cjxl takes fractional -q, avifenc integers.
                    q = round(q * 4) / 4 if tools.CONFIGS[c].codec == "jxl" else int(round(q))
                    rec = one(img, c, t, q, crop_pool)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(f"{img.stem} {c} q{t} (-q {q}): bpp {rec['bpp']:.3f} ba3 {rec['ba_p3']:.3f} "
                          f"s2 {rec['ssim2']:.2f} enc {rec['enc_wall']:.1f}s rss {rec['enc_rss_mib']:.0f}MiB "
                          f"seamX {rec['seam_resid_x']} seamY {rec['seam_resid_y']}", flush=True)


if __name__ == "__main__":
    main()
