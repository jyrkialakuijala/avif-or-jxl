# Existing JPEGs: JPEG XL lossless recompression or AVIF re-encoding

Most images already stored and served are JPEGs. This page measures what each format can do with a
JPEG when the original is no longer available.

- **JPEG XL** can store a JPEG losslessly. cjxl recodes the JPEG's DCT coefficients, and djxl
  gives back the original JPEG file, identical bit for bit.
- **AVIF** has no such mode. The JPEG has to be decoded to pixels and encoded again, which adds a
  second generation of loss on top of the JPEG's own.

## Summary

- **JPEG XL makes served JPEGs about 20% smaller in total, with no loss.**
  - 988 JPEGs from 40 websites: 20.2% in total at effort 7, 20.9% at effort 9. The median file
    saves 14.3%.
  - All 986 transcoded files gave back the identical JPEG file. The other two are CMYK JPEGs,
    which cjxl refused.
  - Camera-style JPEGs (3 to 24 megapixels) save 19 to 20%.
  - Effort 7 transcodes at about 57 megapixels per second on one core.
  - Progressive JPEGs (already Huffman-optimised) save less: 14% in total. Thumbnails under
    200 px save a median of only 5.5%, and some of the smallest files grow.
- **AVIF re-encoding does not get back to the JPEG's own quality.** In the camera set, which has
  originals:
  - AVIF at the JPEG XL file's size scores about 2.5 to 3.5 ssimulacra2 points (medians) below the JPEG, measured
    against the original. Butteraugli is about 30% worse.
  - Even at avifenc -q 95, the highest setting tried, AVIF stayed below the JPEG on both metrics for
    every camera image. Re-encoding costs quality that more bytes at these settings do not buy back.
- **AVIF can be smaller when some loss is accepted.** For high-quality JPEGs (quality 90 and up),
  AVIF reaches ssimulacra2 85 against the decoded JPEG at about 0.4× the JPEG XL size. That is a
  lossy step down from the JPEG, not a like-for-like move.
  - For JPEGs below quality 80, AVIF needs about as many bytes as JPEG XL's lossless file, or more,
    just to stay near the decoded JPEG.
- **Recommendation:** to move an existing JPEG library, transcode to JPEG XL. Re-encode to AVIF only
  if a deliberate quality drop is wanted and the generation loss is acceptable.

## Method

- **Web set:** the JPEGs found by the web survey (`results/web_images.jsonl`, see
  [web-image-quality.md](web-image-quality.md)), fetched again with the same settings and respecting
  robots.txt.
  - 1,016 files; 1,012 measured. The 4 left out are 20×5 and 20×7 pixel images, too small for
    ssimulacra2.
  - 280 MB in total. The files stay in `work/jpeg-web` and are not committed.
- **Camera set:** 12 images from the imagecompression.info 8-bit set at full resolution (the 28 and
  39 megapixel images were left out). Each is saved by libjpeg-turbo the way a camera would save
  it, at quality 92 4:2:0 and at quality 97 4:2:2. Their originals allow the total loss to be
  measured.
- **JPEG XL:** `cjxl` lossless JPEG transcoding at effort 7 and 9 (libjxl 0.13.0). The `djxl`
  reconstruction is compared byte for byte with the input JPEG.
- **AVIF:** the JPEG is decoded with `djpeg` and encoded with `avifenc -s 6 -d 8` (libavif 1.4.2,
  aom 3.15.3, tune=iq).
  - Chroma: 4:2:0 JPEGs stay 4:2:0; all others are encoded as 4:4:4.
  - Settings: -q 60, 70, 80, 90 and 95.
  - Each encode is measured with ssimulacra2 and butteraugli (3-norm, 203 nits) against the decoded
    JPEG. Camera images are also measured against the original.
- **Sizes for a target:** the bytes AVIF needs for a target are interpolated in log bytes along the
  monotone envelope of the five settings. Ratios are geometric means over the files that reached
  the target.
- **Run:** one job at a time, on one core.

## JPEG XL: lossless recompression

Savings are relative to the JPEG file. "Total" is the saving on the sum of the bytes.

### By chroma subsampling

<!-- BEGIN jxl-web -->
| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |
|---|---|---|---|---|---|---|
| all | 986 | 40,034 | 14.3% | 20.2% | 20.9% | 986 of 986 |
| 4:2:0 | 648 | 38,392 | 13.1% | 19.3% | 19.9% | 648 of 648 |
| 4:4:4 | 319 | 58,466 | 16.8% | 20.7% | 21.5% | 319 of 319 |
| 4:2:2 | 9 | 48,518 | 13.7% | 17.0% | 17.7% | 9 of 9 |
| greyscale | 10 | 7,296 | 6.4% | 8.6% | 9.9% | 10 of 10 |
<!-- END jxl-web -->

### By the JPEG's estimated quality

<!-- BEGIN jxl-web-quality -->
| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |
|---|---|---|---|---|---|---|
| all | 986 | 40,034 | 14.3% | 20.2% | 20.9% | 986 of 986 |
| below 80 | 393 | 27,293 | 13.1% | 20.2% | 20.8% | 393 of 393 |
| 80–89 | 217 | 35,365 | 13.7% | 23.3% | 24.3% | 217 of 217 |
| 90 and up | 376 | 77,148 | 15.7% | 19.6% | 20.3% | 376 of 376 |
<!-- END jxl-web-quality -->

### By image size (longer side)

<!-- BEGIN jxl-web-size -->
| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |
|---|---|---|---|---|---|---|
| all | 986 | 40,034 | 14.3% | 20.2% | 20.9% | 986 of 986 |
| under 200 px | 187 | 5,074 | 5.5% | 20.2% | 20.8% | 187 of 187 |
| 200–999 px | 544 | 35,514 | 13.3% | 15.9% | 16.3% | 544 of 544 |
| 1000 px and up | 255 | 237,801 | 19.4% | 20.8% | 21.6% | 255 of 255 |
<!-- END jxl-web-size -->

### Baseline and progressive JPEGs

<!-- BEGIN jxl-web-progressive -->
| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |
|---|---|---|---|---|---|---|
| all | 986 | 40,034 | 14.3% | 20.2% | 20.9% | 986 of 986 |
| baseline | 772 | 51,476 | 15.2% | 20.5% | 21.2% | 772 of 772 |
| progressive | 214 | 20,276 | 9.2% | 14.3% | 15.0% | 214 of 214 |
<!-- END jxl-web-progressive -->

### Camera-style JPEGs

<!-- BEGIN jxl-camera -->
| group | files | JPEG bytes, median | JPEG XL e7 saving: median | total | JPEG XL e9 saving: total | exact round trip |
|---|---|---|---|---|---|---|
| all | 24 | 2,007,410 | 19.8% | 19.8% | 20.0% | 24 of 24 |
| q92-420 | 12 | 1,432,454 | 19.1% | 19.4% | 19.6% | 12 of 12 |
| q97-422 | 12 | 3,102,200 | 19.9% | 20.0% | 20.1% | 12 of 12 |
<!-- END jxl-camera -->

## AVIF: decoded and encoded again

How many bytes AVIF needs to stay within a quality target of the **decoded JPEG**. The bytes are
given relative to JPEG XL's lossless file and to the JPEG. A target that the highest setting
(-q 95) did not reach is counted under "not reached", and that file is left out of the ratio.

Read these with care:

- The ratios cover only the files that reached the target. Where many did not, the ratio
  describes the easier files.
- The reference is the JPEG, not the original. A re-encode that removes JPEG artefacts is
  counted as a loss.

### Web JPEGs

<!-- BEGIN avif-web -->
| group | files | ssimulacra2 ≥ 85 | ssimulacra2 ≥ 90 | ssimulacra2 ≥ 95 | butteraugli ≤ 1 | butteraugli ≤ 0.6 |
|---|---|---|---|---|---|---|
| all | 986 | 0.65× JXL, 0.54× JPEG (42 not reached) | 0.83× JXL, 0.70× JPEG (371 not reached) | 0.33× JXL, 0.27× JPEG (955 not reached) | 0.62× JXL, 0.52× JPEG (213 not reached) | 0.72× JXL, 0.62× JPEG (691 not reached) |
| below 80 | 393 | 1.03× JXL, 0.88× JPEG (17 not reached) | 1.31× JXL, 1.16× JPEG (159 not reached) | 0.96× JXL, 0.96× JPEG (383 not reached) | 0.98× JXL, 0.86× JPEG (119 not reached) | 1.15× JXL, 1.07× JPEG (288 not reached) |
| 80–89 | 217 | 0.68× JXL, 0.58× JPEG (4 not reached) | 0.80× JXL, 0.68× JPEG (79 not reached) | 0.11× JXL, 0.08× JPEG (203 not reached) | 0.66× JXL, 0.56× JPEG (39 not reached) | 0.62× JXL, 0.53× JPEG (143 not reached) |
| 90 and up | 376 | 0.38× JXL, 0.31× JPEG (21 not reached) | 0.54× JXL, 0.44× JPEG (133 not reached) | 0.61× JXL, 0.51× JPEG (369 not reached) | 0.40× JXL, 0.33× JPEG (55 not reached) | 0.51× JXL, 0.41× JPEG (260 not reached) |
<!-- END avif-web -->

### Camera-style JPEGs

<!-- BEGIN avif-camera -->
| group | files | ssimulacra2 ≥ 85 | ssimulacra2 ≥ 90 | ssimulacra2 ≥ 95 | butteraugli ≤ 1 | butteraugli ≤ 0.6 |
|---|---|---|---|---|---|---|
| all | 24 | 0.53× JXL, 0.42× JPEG | 0.85× JXL, 0.68× JPEG (9 not reached) | not reached | 0.51× JXL, 0.41× JPEG (3 not reached) | 0.94× JXL, 0.75× JPEG (11 not reached) |
| q92-420 | 12 | 0.73× JXL, 0.59× JPEG | 1.08× JXL, 0.87× JPEG (6 not reached) | not reached | 0.69× JXL, 0.55× JPEG (2 not reached) | 1.07× JXL, 0.86× JPEG (6 not reached) |
| q97-422 | 12 | 0.38× JXL, 0.30× JPEG | 0.72× JXL, 0.57× JPEG (3 not reached) | not reached | 0.38× JXL, 0.31× JPEG (1 not reached) | 0.83× JXL, 0.66× JPEG (5 not reached) |
<!-- END avif-camera -->

## Against the original (camera set)

The JPEG and its JPEG XL transcode are the same image, so they score the same against the
original. The AVIF column gives AVIF at the same file size as the JPEG XL transcode. Values are
medians over the 12 images.

<!-- BEGIN camera-original -->
| camera JPEG | images | JPEG = JPEG XL vs original: ssimulacra2 | butteraugli 3-norm | AVIF at JPEG XL's size vs original: ssimulacra2 | butteraugli 3-norm | AVIF size for the JPEG's own quality (ssimulacra2 vs original) |
|---|---|---|---|---|---|---|
| q92-420 | 12 | 84.9 | 0.916 | 81.43 | 1.20 | not reached |
| q97-422 | 12 | 89.9 | 0.603 | 87.34 | 0.81 | not reached |
<!-- END camera-original -->

## Caveats

- **AVIF settings.** -q 95 was the highest AVIF setting tried. Higher settings, up to lossless,
  would reach every target at some size, but would then be much larger than the JPEG XL file.
- **4:2:0 is subsampled twice.** For a 4:2:0 JPEG, AVIF 4:2:0 subsamples the chroma that djpeg has
  already upsampled. This is part of the generation loss of a real pixel-domain re-encode.
- **Quality estimates.** The JPEG quality of web files is estimated from their quantisation tables
  (see [web-image-quality.md](web-image-quality.md)).
- **Errors.**

<!-- BEGIN errors -->
2 of 1012 files had a JPEG XL error: EncodeImageJXL() failed.
<!-- END errors -->
