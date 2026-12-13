# AVIF tune modes: what `tune=iq` does on HDR images

Stock `avifenc` (libavif 1.4.2 with libaom 3.15.3) encodes still images with libaom's
`tune=iq`, a mode for still images that its authors tuned with ssimulacra2 and with checks
by people. libaom also offers `tune=ssimulacra2`, which goes further towards that metric,
and the older `tune=ssim` and `tune=psnr`. This note measures the four tune modes on the
project's HDR corpus at quality 85–98. It then undoes the settings that `tune=iq` changes,
one at a time, to see which of them matter for 10-bit 4:4:4 HDR PQ images.

AVIF options other than the tune mode are covered in [avif-flags.md](avif-flags.md).

## Setup

- `avifenc -s 6 -d 10 -y 444`, one thread, PQ (cICP 9/16/9), as in the main study. Options
  are added with `-a`; an explicit option overrides the value that the tune mode would set.
- 24 images split into a tuning half and a held-out half of 12 each, paired by how
  compressible they are so that both halves get similar content. All choices are made on
  the tuning half; the held-out half only checks them.
- Each variant is swept over 13 quality settings per image. Its bits at each quality tier
  (the same butteraugli 3-norm and ssimulacra2 targets as the main report) are compared
  with stock avifenc, image by image.
- Table entries are the geometric mean of the per-image ratio of bits. Below 1 the variant
  needs fewer bits than stock avifenc. `*` marks a 95% bootstrap interval that excludes 1.
  `(k✗)` means the variant cannot reach that tier on k images, which are left out of the
  ratio. **mean** is the geometric mean over the four tiers.
- Encode CPU is the median per-encode ratio against a stock avifenc run timed at the same
  time; differences under about 10% are within the timing noise. ¹ These variants were first encoded with 16 jobs running in parallel, so their
  times come from the held-out run instead.

Code: `scripts/explore_avif.py` (variants, split), `scripts/analyze_explore.py` (ratios),
`scripts/make_explore_docs.py` (these tables). Raw data: `results/avif_explore.jsonl`.

## Where the quality tiers fall in libaom's settings

Several of `tune=iq`'s settings depend on the quantizer, so it helps to know which
quantizer the tiers use. With `tune=iq`, libavif maps quality to quantizer through a fixed
table, and libaom maps quantizer to `qindex` (0–255) as 4 × quantizer. Stock avifenc
reaches the tiers at these median settings:

| tier | avifenc `-q` | quantizer | qindex |
|---|---|---|---|
| 85 | 85–86 | 12 | 48 |
| 90 | 88–90 | 8–9 | 32–36 |
| 95 | 93–94 | 5–6 | 20–24 |
| 98 | 96 | 3 | 12 |

All of this is at the fine end of the quantizer range. Some `tune=iq` mechanisms switch off
there, or reach the end of their range.

## The four tune modes

<!-- BEGIN tune-modes -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `base` | (none) | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | 1.000 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 1.00×¹ |
| `tune-ssimulacra2` | `tune=ssimulacra2` | 0.993 | 0.994 | 1.001 | 0.969* | **0.989** | 0.995* | 0.998 | 0.999 | 0.961* (1✗) | **0.988** | 1.09×¹ |
| `tune-ssim` | `tune=ssim` | 1.133* | 1.153* | 1.213* | 1.086 (1✗) | **1.146** | 1.097* | 1.091* | 1.122* | 1.016 (1✗) | **1.081** | –¹ |
| `tune-psnr` | `tune=psnr` | 1.173* | 1.194* | 1.241* | 1.106 (1✗) | **1.178** | 1.106* | 1.097* | 1.128* | 1.022 (1✗) | **1.088** | 0.96× |
<!-- END tune-modes -->

Held-out images (the same comparison on the other 12 images):

<!-- BEGIN tune-holdout -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `base` | (none) | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | 1.000 | 1.000 | 1.000 | 1.000 (2✗) | **1.000** | 1.00× |
| `tune-ssimulacra2` | `tune=ssimulacra2` | 0.988* | 1.000 | 1.001 | 0.972* | **0.990** | 0.995 | 0.997* | 0.984 | 0.973 (2✗) | **0.987** | 1.09× |
<!-- END tune-holdout -->

- **`tune=iq` is much better than the older modes on this content.** `tune=ssim` needs
  about 15% more bits on butteraugli and 8% on ssimulacra2; `tune=psnr` about 18% and 9%.
  `tune=psnr` encodes at about the same speed, so the older modes save no encode time either.
- **`tune=ssimulacra2` is about 1% better than `tune=iq` on both metrics, and 3–4% better
  at q98.** That is small, the held-out images show the
  same (0.990 and 0.987), and it took about 9% more encode CPU there. libaom describes it as tuned further
  towards the metric than human checks supported, and the same caution applies here.
  Butteraugli also prefers it slightly, so it is not a pure metric effect on this content.

For 4:4:4 at these quantizers, the documented differences between the two modes have little
room to act:
- Their luma quantisation-matrix formulas pick the same level (10 for qindex ≤ 40, 9 at 48).
- Their chroma rules for 4:4:4 are the same.
- Adaptive sharpness, which only `tune=iq` enables, has no measurable effect here (see the
  ablation below).

The remaining difference comes from internal code paths that I have not separated.

## What each `tune=iq` setting contributes

Each row undoes one setting of `tune=iq` (all other settings stay as `tune=iq` sets them).
Above 1 means that setting was helping; below 1 means the image would be smaller without it.

<!-- BEGIN ablation -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `iq-no-qm` | `enable-qm=0` | 1.128* | 1.107* | 1.081* | 1.082* | **1.099** | 1.085* | 1.061* | 1.048* | 1.066* | **1.065** | 0.94× |
| `iq-qm-4-10` | `qm-min=4` `qm-max=10` | 1.001* | 1.001* | 1.000 | 1.000 | **1.001** | 0.998 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 1.09× |
| `iq-sharp0` | `sharpness=0` | 0.987 | 0.992 | 1.020 | 1.026* | **1.006** | 1.008 | 1.013 | 1.058* | 1.056* (1✗) | **1.033** | 1.06× |
| `iq-dist-psnr` | `dist-metric=psnr` | 1.007* | 1.003* | 1.011 | 1.038* | **1.015** | 1.005* | 0.996 | 1.036* | 1.067 (1✗) | **1.026** | 1.01× |
| `iq-cdef1` | `enable-cdef=1` | 0.930* | 0.955* | 0.995 | 0.998* | **0.969** | 1.000 | 1.006* | 1.006 | 1.000 (1✗) | **1.003** | 1.02× |
| `iq-no-chroma-dq` | `enable-chroma-deltaq=0` | 1.039* | 1.046* | 1.037* | 1.078* | **1.050** | 1.000 | 0.995 | 0.993 | 0.991 | **0.995** | 1.02× |
| `iq-dq-objective` | `deltaq-mode=1` | 1.060* | 1.047* | 1.044* | 1.002 (1✗) | **1.038** | 1.022* | 1.007 | 1.010 | 0.967 (2✗) | **1.001** | 0.90× |
| `iq-screen1` | `screen-detection-mode=1` | 1.005 | 1.005 | 1.001 | 0.990 | **1.000** | 1.006 | 1.004 | 1.000 | 0.996 (1✗) | **1.002** | 1.00× |
| `iq-no-adapt-sharp` | `enable-adaptive-sharpness=0` | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | 1.000 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 1.00× |
<!-- END ablation -->

- **Quantisation matrices are the most valuable setting.** Turning them off costs 10% on
  butteraugli and 6–7% on ssimulacra2.
- **Variance-boost delta-q earns about 4% on butteraugli.** Replacing it with libaom's
  default objective delta-q costs about 4% on butteraugli and nothing on ssimulacra2.
  The perceptual delta-q mode for still images (`deltaq-mode=3`) does better still; see
  [avif-flags.md](avif-flags.md).
- **4:4:4 chroma delta-q earns about 5% on butteraugli and nothing on ssimulacra2.**
  libaom codes the chroma AC coefficients coarser than luma, by up to 24 qindex steps
  (half the base qindex, capped at 24: +24 at q85, +16 at q90, +10 at q95, +6 at q98).
  libaom's comments report that this improved ssimulacra2 by 2.5–3% on SDR test images. On
  these HDR PQ images ssimulacra2 is neutral to it (removing it changes the bits by
  −0.5%), while butteraugli clearly prefers it.
- **Adaptive CDEF is the one setting that costs bits on butteraugli.** `tune=iq` turns CDEF
  off for qindex ≤ 32 and uses reduced strength above that. Forcing CDEF on everywhere
  (`enable-cdef=1`) saves 7% at q85 and 4.5% at q90 on butteraugli, but nothing on
  ssimulacra2. At q95–98 CDEF finds nothing to do either way.
- **Sharpness 7 and QM-PSNR distortion each change bits by 1–3%,** in different
  directions at different tiers. Sharpness 7 costs about 1% at q85–90 on butteraugli and
  saves 2–6% at q95–98, mostly on ssimulacra2. QM-PSNR distortion saves up to 4% on butteraugli and 7% on ssimulacra2 at
  q95–98, and little at q85–90.
- **Several settings change nothing at these qualities:**
  - The QM range (4–10 instead of 2–10): the matrix level used is 9–10 anyway.
  - Screen-content detection: these are photographs.
  - Adaptive sharpness.

## What to take from this

- Keep `tune=iq` (the default). Going back to `tune=ssim`, as some tools and older libavif
  versions do, costs 8–15% of the file size at the same quality.
- `tune=ssimulacra2` on its own gives about 1% for about 9% more encode time. Combined
  with the perceptual delta-q mode it adds more, mostly at q98 (see
  [avif-flags.md](avif-flags.md)).
- The settings worth changing on top of `tune=iq` are not in the tune mode itself:
  - the delta-q mode
  - the quantisation-matrix range
  - for butteraugli at q85–90, CDEF

  They are measured in [avif-flags.md](avif-flags.md).
- Everything here is measured with butteraugli and ssimulacra2. `tune=iq` was itself
  designed with ssimulacra2 and with people looking at the images; no viewing test was done
  here. See the main README for the caveats about both metrics.
