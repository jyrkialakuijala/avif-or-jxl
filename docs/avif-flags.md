# AVIF encoder flags for high-quality HDR images

Can AVIF get closer to JPEG XL at quality 85–98 if libaom is given better options than its
defaults? This note screens the libaom options that seem most likely to matter for still
HDR images. It then combines the useful ones and checks the combinations on images that
were not used to choose them.

The tune modes (`tune=iq`, `tune=ssimulacra2`, …) and what each setting of `tune=iq`
contributes are in a separate note, [avif-tune-iq.md](avif-tune-iq.md). Every variant here
keeps stock avifenc's `tune=iq` and changes options on top of it.

## Setup

The setup is the same as in [avif-tune-iq.md](avif-tune-iq.md):
- `avifenc -s 6 -d 10 -y 444`, one thread, with options added as `-a key=value`.
- 24 HDR PQ images, split into two halves of 12 paired by compressibility. Options are
  screened and combined on the tuning half only, and then checked once on the held-out half.
- Bits needed to reach the main study's butteraugli 3-norm and ssimulacra2 tiers are
  compared with stock avifenc, image by image.
- Table entries are geometric-mean ratios; below 1 means fewer bits. `*` marks a 95%
  bootstrap interval excluding 1. `(k✗)` means the variant cannot reach the tier on k
  images; those images are left out of the ratio.
- Encode CPU is the median per-encode ratio against a stock run timed in the same way.
  Differences under about 10% are timing noise.

Picking the best of many variants on 12 images favours variants that were lucky on those
images. That is why the final choice is checked on the held-out half. A second check is
that a combination has to help on both metrics, not just one.

## Screening: one option at a time

<!-- BEGIN screening -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `dq-off` | `deltaq-mode=0` | 1.060* | 1.047* | 1.044* | 1.002 (1✗) | **1.038** | 1.022* | 1.007 | 1.010 | 0.967 (2✗) | **1.001** | 0.87× |
| `dq-perceptual-ai` | `deltaq-mode=3` | 0.992 | 0.977 | 0.938* | 0.912* (1✗) | **0.954** | 0.984 | 0.983 | 1.023 | 0.958* (3✗) | **0.987** | 0.94× |
| `dq-hdr` | `deltaq-mode=5` | 1.109* | 1.097* | 1.092* | 1.049 (1✗) | **1.086** | 1.038* | 1.021 | 1.010 | 0.970 (2✗) | **1.009** | 0.89× |
| `vb-50` | `deltaq-strength=50` | 1.015* | 1.009* | 1.009 | 0.974 | **1.002** | 1.001 | 0.996 | 1.000 | 0.963* (1✗) | **0.990** | 0.97× |
| `vb-150` | `deltaq-strength=150` | 0.995 | 0.999 | 1.000 | 1.004 | **0.999** | 0.999 | 0.996 | 1.013* | 1.012* (1✗) | **1.005** | 1.00× |
| `vb-200` | `deltaq-strength=200` | 1.000 | 1.004 | 0.996 | 1.015* | **1.004** | 0.999 | 0.998 | 1.015* | 1.016* | **1.007** | 1.03× |
| `sharp2` | `sharpness=2` | 0.969* | 0.974* | 1.006 | 1.019 | **0.991** | 0.999 | 0.996 | 1.029* | 1.021* (1✗) | **1.011** | 0.96× |
| `sharp4` | `sharpness=4` | 0.972* | 0.975* | 0.994 | 1.003 | **0.986** | 0.993 | 0.989* | 1.012 | 1.009 (1✗) | **1.001** | 0.97× |
| `qm-0-8` | `qm-min=0` `qm-max=8` | 0.968* | 0.973* | 0.987 | 0.972 | **0.975** | 0.980* | 0.988 | 1.011 | 1.000 (2✗) | **0.995** | 0.95× |
| `qm-4-15` | `qm-min=4` `qm-max=15` | 1.001* | 1.001* | 1.000 | 1.000 | **1.001** | 0.998 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 0.98× |
| `qm-6-12` | `qm-min=6` `qm-max=12` | 1.005* | 1.004* | 1.000 | 1.000 | **1.002** | 0.998 | 0.999 | 1.000 | 1.000 (1✗) | **0.999** | 0.98× |
| `cdef0` | `enable-cdef=0` | 1.002* | 1.002* | 1.000 | 1.000 | **1.001** | 1.002* | 1.001 | 1.000 | 1.000 (1✗) | **1.001** | 0.94× |
| `lr1` | `enable-restoration=1` | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | 1.000 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 0.98× |
| `mc-ycgco` | `--cicp 9/16/8` | 1.036* | 1.040* | 1.055* | 1.046* | **1.044** | 1.048* | 1.048* | 1.083* | 1.073* (1✗) | **1.063** | 0.99× |
| `mc-identity` | `--cicp 9/16/0` | 1.432* | 1.405* | 1.289* | 0.999 | **1.269** | 1.360* | 1.307* | 1.199* | 1.021 | **1.215** | 1.17× |
| `tx64-0` | `enable-tx64=0` | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | 1.000 | 1.000 | 1.000 | 1.000 (1✗) | **1.000** | 1.00× |
<!-- END screening -->

- **Delta-q mode:**
  - The perceptual mode for still images (`deltaq-mode=3`) is the largest single gain: about
    5% fewer bits on butteraugli (9% at q98) and about 1% on ssimulacra2. It also lowers the
    best quality AVIF can reach: at the highest setting the median ssimulacra2 drops from
    92.5 to 92.1, and 3 of 12 images no longer reach the q98 ssimulacra2 tier.
  - Turning delta-q off, or using the HDR mode that adjusts by block brightness
    (`deltaq-mode=5`), costs 4–9% on butteraugli.
  - Changing the strength of `tune=iq`'s variance boost (50–200%) changes little.
- **Quantisation matrices:** steeper matrices (`qm-min=0:qm-max=8`) save about 2.5% on
  butteraugli and 0.5% on ssimulacra2. At these qualities `tune=iq` uses the flattest level
  in its range (9–10). Capping the range at 8 makes the matrices steeper, so high
  frequencies get coarser quantisation. Ranges that still include level 9–10 (4–15, 6–12)
  change nothing.
- **Sharpness 2 or 4** instead of `tune=iq`'s 7 saves about 3% on butteraugli at q85–90 but
  costs on ssimulacra2 at q95–98.
- **CDEF and loop restoration:** turning CDEF off, or loop restoration on, changes nothing.
  CDEF is already off at these quantizers, and the encoder finds no use for loop
  restoration. Forcing CDEF on everywhere is covered in the tune note: it helps on
  butteraugli at q85–90 only.
- **Colour matrix:**
  - YCgCo costs 4–8% against BT.2020 non-constant luminance.
  - Coding RGB directly (identity matrix) costs 20–40% except at q98.
- **Disabling 64-point transforms** changes nothing at these qualities.

## Combinations

The options that helped on both metrics in screening were the perceptual delta-q mode, QM
range 0–8 and `tune=ssimulacra2`. Sharpness 4 helped on one metric, but not at the cost of
the other. These are combined below, still on the tuning half. The single options are
repeated for comparison.

<!-- BEGIN combos -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `dq-perceptual-ai` | `deltaq-mode=3` | 0.992 | 0.977 | 0.938* | 0.912* (1✗) | **0.954** | 0.984 | 0.983 | 1.023 | 0.958* (3✗) | **0.987** | 0.94× |
| `qm-0-8` | `qm-min=0` `qm-max=8` | 0.968* | 0.973* | 0.987 | 0.972 | **0.975** | 0.980* | 0.988 | 1.011 | 1.000 (2✗) | **0.995** | 0.95× |
| `sharp4` | `sharpness=4` | 0.972* | 0.975* | 0.994 | 1.003 | **0.986** | 0.993 | 0.989* | 1.012 | 1.009 (1✗) | **1.001** | 0.97× |
| `tune-ssimulacra2` | `tune=ssimulacra2` | 0.993 | 0.994 | 1.001 | 0.969* | **0.989** | 0.995* | 0.998 | 0.999 | 0.961* (1✗) | **0.988** | 1.09×¹ |
| `c-pai-qm08` | `deltaq-mode=3` `qm-min=0` `qm-max=8` | 0.953* | 0.958* | 0.937* | 0.896* (1✗) | **0.936** | 0.965* | 0.981 | 1.021 | 0.959 (3✗) | **0.981** | 0.89× |
| `c-pai-qm08-sharp4` | `deltaq-mode=3` `qm-min=0` `qm-max=8` `sharpness=4` | 0.933* | 0.944* | 0.929* | 0.904* (1✗) | **0.927** | 0.963* | 0.976 | 1.027 | 0.964 (3✗) | **0.982** | 0.91× |
| `c-qm08-sharp4` | `qm-min=0` `qm-max=8` `sharpness=4` | 0.955* | 0.964* | 0.992 | 0.985 | **0.974** | 0.982 | 0.988 | 1.024* | 1.024 (2✗) | **1.004** | 0.92× |
| `c-ts2-pai` | `tune=ssimulacra2` `deltaq-mode=3` | 0.990 | 0.976 | 0.938* | 0.881* (1✗) | **0.945** | 0.983 | 0.982 | 1.014 | 0.921* (2✗) | **0.975** | 0.99× |
| `c-ts2-qm08` | `tune=ssimulacra2` `qm-min=0` `qm-max=8` | 0.972* | 0.981* | 0.987 | 0.938* | **0.969** | 0.980* | 0.985* | 1.007 | 0.951* (2✗) | **0.981** | 1.06× |
| `c-ts2-pai-qm08` | `tune=ssimulacra2` `deltaq-mode=3` `qm-min=0` `qm-max=8` | 0.953* | 0.956* | 0.937* | 0.854* (1✗) | **0.924** | 0.964* | 0.981 | 1.008 | 0.913* (2✗) | **0.966** | 1.01× |
<!-- END combos -->

- **The delta-q and matrix gains add up.** Perceptual delta-q with QM 0–8 gives 0.936 on
  butteraugli and 0.981 on ssimulacra2, better than either option alone.
- **Sharpness 4 adds about 1% on butteraugli only.** On top of QM 0–8 without the delta-q
  change it adds nothing.
- **`tune=ssimulacra2` adds about 1.5% on ssimulacra2**, mostly at q98.
- **None of the combinations costs encode time.** Their CPU ratios are 0.89–1.06×, within
  the timing noise.

## Check on the held-out images

<!-- BEGIN holdout -->
| variant | options | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** | encode CPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `tune-ssimulacra2` | `tune=ssimulacra2` | 0.988* | 1.000 | 1.001 | 0.972* | **0.990** | 0.995 | 0.997* | 0.984 | 0.973 (2✗) | **0.987** | 1.09× |
| `dq-perceptual-ai` | `deltaq-mode=3` | 0.968 | 0.947* | 0.909* | 0.866* (1✗) | **0.922** | 0.956* | 0.954* | 0.945* | 0.953 (2✗) | **0.952** | 0.92× |
| `qm-0-8` | `qm-min=0` `qm-max=8` | 0.963* | 0.957* | 0.976* | 0.961* (1✗) | **0.964** | 0.974* | 0.973* | 0.987 | 0.990 (2✗) | **0.981** | 0.93× |
| `c-pai-qm08` | `deltaq-mode=3` `qm-min=0` `qm-max=8` | 0.936* | 0.925* | 0.896* | 0.838* (1✗) | **0.898** | 0.931* | 0.940* | 0.935* | 0.942 (2✗) | **0.937** | 0.82× |
| `c-pai-qm08-sharp4` | `deltaq-mode=3` `qm-min=0` `qm-max=8` `sharpness=4` | 0.919* | 0.913* | 0.896* | 0.830* (1✗) | **0.889** | 0.924* | 0.935* | 0.944* | 0.949 (2✗) | **0.938** | 0.83× |
| `c-ts2-pai-qm08` | `tune=ssimulacra2` `deltaq-mode=3` `qm-min=0` `qm-max=8` | 0.938* | 0.925* | 0.896* | 0.782* | **0.883** | 0.932* | 0.940* | 0.915* | 0.862* (2✗) | **0.912** | 0.93× |
<!-- END holdout -->

Three combinations and the three single options that went into them were run once on the
12 held-out images; nothing was changed after seeing the result.

- **The gains hold, and are slightly larger on these images.** `tune=ssimulacra2` with
  perceptual delta-q and QM 0–8 needs 0.883 of stock avifenc's bits on butteraugli and 0.912
  on ssimulacra2. Without `tune=ssimulacra2` it is 0.898 and 0.937; with sharpness 4 instead,
  0.889 and 0.938. The intervals at q85–95 exclude 1 on both metrics. The difference between
  the halves is within what 12 images allow (the intervals are ±3–5%).
- **The cost is a lower ceiling.** The perceptual delta-q mode spends fewer bits at the top
  of avifenc's quality scale as well. At `-q 99`, the best lossy setting, the medians over
  all 24 images change as follows:

  | at `-q 99` | stock avifenc | best combination |
  |---|---|---|
  | ssimulacra2 | 92.35 | 91.63 |
  | butteraugli | 0.413 | 0.465 |
  | bits per pixel | 4.14 | 2.86 |

  More images then fail to reach the q98 tiers (the ✗ counts). Above `-q 99` there is only
  lossless. With these options, AVIF covers q85–95 more cheaply but reaches less far towards
  q98.

## Against JPEG XL

All 24 images; ratio of AVIF bits to `cjxl -e 7` bits at the same tier (as in the main report).

<!-- BEGIN vs-jxl -->
| variant | butteraugli q85 | q90 | q95 | q98 | **mean** | ssimulacra2 q85 | q90 | q95 | q98 | **mean** |
|---|---|---|---|---|---|---|---|---|---|---|
| `base` | 1.031 | 1.069* | 1.244* | 1.693* | **1.234** | 1.043 | 1.085* | 1.286* | 1.498* (3✗) | **1.215** |
| `tune-ssimulacra2` | 1.021 | 1.066* | 1.245* | 1.643* | **1.221** | 1.038 | 1.082* | 1.275* | 1.448* (3✗) | **1.200** |
| `c-pai-qm08-sharp4` | 0.955 | 0.992 | 1.134* | 1.400* (2✗) | **1.107** | 0.984 | 1.036 | 1.266* | 1.403* (5✗) | **1.160** |
| `c-ts2-pai-qm08` | 0.975 | 1.006 | 1.139* | 1.319* (1✗) | **1.102** | 0.989 | 1.041 | 1.235* | 1.291* (4✗) | **1.132** |
<!-- END vs-jxl -->

- **Stock avifenc** against `cjxl -e 7` is 1.03, 1.07, 1.24 and 1.69 on butteraugli at
  q85–98. That is close to the main report (1.03, 1.08, 1.24, 1.64); this sweep uses a
  different set of quality settings.
- **The best combination brings q85–90 to a tie:**
  - q85: 0.975 on butteraugli and 0.989 on ssimulacra2, a slight lean towards AVIF that is
    not significant.
  - q90: 1.006 and 1.041.
- **JPEG XL keeps a clear lead at q95–98:**
  - q95: 1.14 and 1.24.
  - q98: 1.32 and 1.29. Here AVIF fails to reach the target on 1 and 4 of the 24 images;
    those images are left out, so the q98 ratios favour AVIF.
- **JPEG XL was left at its defaults** while about 35 AVIF variants were tried. The same search for
  cjxl's options was not done, so this is an upper bound on what tuning does for AVIF
  relative to JPEG XL, not a balanced tuned-against-tuned comparison.

## Recommendation for avifenc users

For 10-bit HDR stills at q85–95, add

```sh
avifenc -a deltaq-mode=3 -a qm-min=0 -a qm-max=8 ...
```

It saves about 6–10% of the bits on butteraugli and 2–6% on ssimulacra2 (tuning and
held-out halves), and the encode time does not change. Adding `-a tune=ssimulacra2` gives
another 1–3%, mostly at the high end. For near-lossless
archiving (q98 and above) keep the defaults, because these options lower the best quality
avifenc can reach short of lossless.

## Limits

- Only butteraugli and ssimulacra2 were used, with no viewing test. `deltaq-mode=3` moves
  bits between blocks according to a perceptual model that neither metric fully shares.
- 24 HDR panoramas, 10-bit 4:4:4 PQ, `-s 6` only, and libaom 3.15.3. Other content, bit
  depths, subsampling, speeds or libaom versions may behave differently.
- The options were chosen on 12 images. The held-out check guards against picking noise,
  but 12 images still give intervals of several percent.
