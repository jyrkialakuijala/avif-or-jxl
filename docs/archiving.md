# Archiving: the worst error anywhere in the image

The main report matches quality with butteraugli 3-norm and ssimulacra2. Both summarise the
error over the whole image, so a small area that is clearly damaged can hide behind a
large area that is fine. Archiving asks a stricter question: is any part of the image
visibly changed? Butteraugli's max-norm answers that. It is the largest local error in the
image, and about 1.0 is conventionally taken as the threshold of a visible difference.

This note uses the same 24 HDR PQ images (16-bit sources, 2048×1024) and the same encodes as
the main study. It adds JPEG XL at `-q 99.7`, `-q 99.9`, `--distance 0.1` and `--distance 0.05`
(cjxl's smallest distance; smaller values give the same file), because the main sweep stops at
99.5 while avifenc's reaches its highest setting, `-q 100`. It also adds lossless encodes
for both formats.

Code: `scripts/run_archive.py` (extra encodes), `scripts/analyze_archive.py` (tables).
Data: `results/rd_hdr.jsonl`, `results/archive.jsonl`.

## Summary

- **JPEG XL goes much lower than 10-bit AVIF.** At `--distance 0.05` cjxl takes every image
  below max-norm 0.32, and the median image to 0.20, at about 7 bits per pixel.
- **10-bit AVIF levels off.** Its median stops at 0.70 even at `-q 100`, and two images never
  get below 1.0. Getting there takes 7–7.5 bits per pixel, about what cjxl needs for 0.20.
- **12-bit AVIF reaches lower than JPEG XL's lossy range, but at a cost.** It reaches a median
  of 0.14 at `-q 100`, for 12.7 bits per pixel. On the way down it needs 1.14–1.42× JPEG XL's
  bits for max-norm 0.6–1.5, and 1.37–1.69× for 0.2–0.4. Below 0.2, where cjxl's lossy range
  ends, the next JPEG XL step is lossless.
- **For the same worst-case error, AVIF needs 1.75–1.9× the bits at default speeds.** At the
  fast settings it needs 2.0–2.6×, at the slow settings 1.5–2.2×. 12-bit AVIF narrows this
  (see above), but it needs AV1's Professional profile, which few decoders support.
- **AVIF 4:2:0 and 8-bit AVIF are not archiving settings on this content.** 8-bit AVIF
  never gets below 3.3 (median), and 4:2:0 reaches max-norm 1.0 on only 4 of 24 images.
  (The `tune=ssimulacra2` row is not comparable: that setting was swept only up to `-q 99`.)
- **Lossless:**
  - JPEG XL stores the 16-bit source exactly, at 25.6 bits per pixel (median).
  - AVIF cannot: AV1 stops at 12 bits. Its lossless modes keep a rounded 12- or 10-bit copy,
    with a max-norm error of 0.085 or 0.47 from the rounding alone.
  - Compressing exactly those rounded images, AVIF's lossless files are 1.39× the size of
    JPEG XL's lossless files, at both 10 and 12 bits.

## How low can each encoder go?

The lowest max-norm each setting reaches within the sweep (lossy settings only), and how
many of the 24 images get below each level:

<!-- BEGIN ceiling -->
| encoder setting | best max-norm, median | worst image | bits/pixel there, median | images ≤ 1.5 | images ≤ 1.2 | images ≤ 1.0 | images ≤ 0.8 | images ≤ 0.6 | images ≤ 0.4 | images ≤ 0.3 | images ≤ 0.2 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cjxl e5 | 0.19 | 0.32 | 6.74 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 23/24 | 15/24 |
| cjxl e7 | 0.20 | 0.32 | 7.03 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 23/24 | 14/24 |
| cjxl e9 | 0.20 | 0.32 | 7.03 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 23/24 | 14/24 |
| avifenc s8 | 0.70 | 1.26 | 7.48 | 24/24 | 23/24 | 22/24 | 16/24 | 10/24 | 2/24 | 1/24 | 0/24 |
| avifenc s6 | 0.70 | 1.26 | 7.24 | 24/24 | 23/24 | 22/24 | 16/24 | 10/24 | 2/24 | 1/24 | 0/24 |
| avifenc s4 | 0.70 | 1.26 | 6.77 | 24/24 | 23/24 | 22/24 | 16/24 | 10/24 | 2/24 | 1/24 | 0/24 |
| avifenc s6 12-bit | 0.14 | 0.28 | 12.69 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 19/24 |
| avifenc s6 tune=ssimulacra2 | 0.97 | 2.41 | 3.68 | 21/24 | 18/24 | 14/24 | 2/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| avifenc s6 4:2:0 | 2.10 | 4.83 | 3.32 | 8/24 | 6/24 | 4/24 | 1/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| avifenc s6 8-bit | 3.31 | 5.52 | 3.46 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
<!-- END ceiling -->

## Bits needed for a given worst-case error

AVIF bits ÷ JPEG XL bits to bring the max-norm down to each level, as the geometric mean
over the images both reach, with a bootstrap 95% CI. Images that only one format reaches
are counted separately.

<!-- BEGIN ratios -->
| comparison | max-norm ≤ 1.5 | max-norm ≤ 1.2 | max-norm ≤ 1.0 | max-norm ≤ 0.8 | max-norm ≤ 0.6 | max-norm ≤ 0.4 | max-norm ≤ 0.3 | max-norm ≤ 0.2 |
|---|---|---|---|---|---|---|---|---|
| default: cjxl e7 vs avifenc s6 | 1.80 [1.66–1.95] | 1.77 [1.60–1.95] (n=23; 1 only JPEG XL reaches) | 1.75 [1.55–1.96] (n=22; 2 only JPEG XL reaches) | 1.90 [1.65–2.19] (n=16; 8 only JPEG XL reaches) | 1.64 [1.45–1.87] (n=10; 14 only JPEG XL reaches) | 1.22 (n=2; 22 only JPEG XL reaches) | 1.18 (n=1; 22 only JPEG XL reaches) | – (JPEG XL only: 14) |
| fast: cjxl e5 vs avifenc s8 | 2.22 [2.03–2.45] | 2.57 [2.20–3.05] (n=23; 1 only JPEG XL reaches) | 2.50 [2.16–2.92] (n=22; 2 only JPEG XL reaches) | 2.31 [1.99–2.69] (n=16; 8 only JPEG XL reaches) | 1.89 [1.70–2.10] (n=10; 14 only JPEG XL reaches) | 1.43 (n=2; 22 only JPEG XL reaches) | 1.36 (n=1; 22 only JPEG XL reaches) | – (JPEG XL only: 15) |
| slow: cjxl e9 vs avifenc s4 | 1.50 [1.36–1.64] | 1.74 [1.56–1.94] (n=23; 1 only JPEG XL reaches) | 2.19 [1.95–2.50] (n=22; 2 only JPEG XL reaches) | 2.13 [1.80–2.49] (n=16; 8 only JPEG XL reaches) | 1.53 [1.34–1.76] (n=10; 14 only JPEG XL reaches) | 1.15 (n=2; 22 only JPEG XL reaches) | 1.14 (n=1; 22 only JPEG XL reaches) | – (JPEG XL only: 14) |
| cjxl e7 vs avifenc s6 12-bit | 1.42 [1.34–1.51] | 1.29 [1.23–1.37] | 1.19 [1.11–1.26] | 1.14 [1.04–1.25] | 1.23 [1.11–1.35] | 1.37 [1.26–1.48] | 1.59 [1.46–1.73] (n=23; 1 only AVIF reaches) | 1.69 [1.56–1.85] (n=12; 2 only JPEG XL reaches; 7 only AVIF reaches) |
<!-- END ratios -->

## Lossless

The 16-bit source can be stored exactly only by JPEG XL. To compare the lossless modes at
equal precision, the source was also rounded to 12 and 10 bits per sample and compressed
losslessly by cjxl (`-d 0 --override_bitdepth`). AVIF's lossless modes code the same
rounding (`avifenc -l`, RGB with the identity matrix). The identical error columns confirm
that both formats store the same image.

<!-- BEGIN lossless -->
| lossless setting | bits/pixel, median | size vs JPEG XL lossless at the same precision | max-norm vs 16-bit source, median | worst image |
|---|---|---|---|---|
| cjxl -q 100 (lossless, exact 16-bit) | 25.60 | 1.00 | 0.000 | 0.000 |
| cjxl -d 0 of the source rounded to 12 bits | 13.59 | 1.00 | 0.085 | 0.178 |
| avifenc -l -d 12 (lossless at 12 bits) | 17.05 | 1.39 | 0.085 | 0.178 |
| cjxl -d 0 of the source rounded to 10 bits | 8.03 | 1.00 | 0.472 | 0.814 |
| avifenc -l -d 10 (lossless at 10 bits) | 10.71 | 1.39 | 0.472 | 0.814 |
<!-- END lossless -->

## Caveats

- **Sensitivity of the max-norm.** It is the error of the single worst area, so it is more
  sensitive to one difficult spot than the 3-norm is. With 24 images the intervals above are
  ±10–15%.
- **Both lossy ranges end before lossless.** cjxl's ends at `--distance 0.05`, and avifenc's
  at `-q 100`, which is lossless in its 4:4:4 YUV but not in RGB. Below that, both formats only
  offer lossless (see the lossless section).
- **Content and metric.** The images are HDR panoramas with smooth skies, and butteraugli is
  developed alongside JPEG XL. See the main README for both caveats.
