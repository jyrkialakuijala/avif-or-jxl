# avif-or-jxl

A reproducible comparison of **JPEG XL** and **AVIF** for storing high-quality HDR images.

The question this project tries to answer is a practical one: if you keep HDR photographs at
high quality (roughly "JPEG quality 85" up to near-lossless), which of the two formats should
you use? It looks at four things:

1. **Compression**: how many bits each format needs to reach a given visual quality,
   measured with butteraugli (3-norm) and ssimulacra2.
2. **Speed**: encoding and decoding times at realistic settings, single- and multi-threaded.
3. **Large images**: whether 8192×4096 images show seams or other artefacts caused by each
   format's internal partitioning (AV1 tiles; JPEG XL groups).
4. **A recommendation** at quality 85, 90, 95 and 98.

Everything (codec builds, test images, measurements, analysis and the report) is produced by
the scripts in this repository, so the results can be checked or redone with other settings.

## Status

| Part | State |
|---|---|
| Rate-distortion sweep (24 images, 8 encoder configurations) | done |
| Statistical review of the compression comparison | done |
| 8192×4096 tiling study | done |
| Timing and memory study (idle machine) | done |
| Alternative quality anchors (jpegli, WebP) | done |
| Report (`report/index.html`) | done |

The results below are from the first complete run. Corrections and re-runs with other
settings are welcome; numbers may change if they turn up problems.

## Method in brief

### Test images

24 HDR panoramas from [Poly Haven](https://polyhaven.com) (CC0), chosen by a fixed rule
(the most-downloaded images in content buckets: urban, nature, indoor, night, sunset, overcast,
clear skies, studio and others; see `scripts/select_polyhaven.py`). Each scene-linear EXR is
rendered the same way:

- exposure normalised so the log-average luminance sits at 18% of 203-nit diffuse white
  (ITU-R BT.2408);
- converted to Rec.2020 primaries, highlights rolled off to a 1000-nit peak with the
  ITU-R BT.2390 EETF;
- stored as a 16-bit PNG in BT.2100 PQ, with a `cICP` chunk.

The main corpus is 2048×1024. Six of the images are also rendered at their native
8192×4096 for the large-image study. The images are downloaded and checksum-verified,
not redistributed.

### Encoders and settings

All codecs are built from source at pinned versions by `scripts/build_deps.sh`:
libjxl v0.13.0, libavif v1.4.2, libaom v3.15.3, dav1d 1.5.5, plus libjpeg-turbo (system),
jpegli and libwebp v1.6.0 for the quality anchors.

| Configuration | Command line essentials |
|---|---|
| JPEG XL fast / default / slow | `cjxl -e 5`, `-e 7`, `-e 9` |
| AVIF fast / default / slow | `avifenc -s 8`, `-s 6`, `-s 4`, 10-bit, 4:4:4, `--cicp 9/16/9` |
| AVIF 12-bit | `avifenc -s 6 -d 12` |
| AVIF bit depth × subsampling | `avifenc -s 6`, `-d 8/10/12`, `-y 444/420` |
| AVIF tuned for ssimulacra2 | `avifenc -s 6 -a tune=ssimulacra2` |

With these versions avifenc uses libaom's `tune=iq` (its perceptual mode for still images)
by default. Each configuration is swept across about 20 quality settings.

### What "quality Q" means here

The `-q` options of the two encoders are on unrelated scales, so comparing `cjxl -q 90` with
`avifenc -q 90` would mostly compare two arbitrary mappings. Instead, each quality level is
anchored to libjpeg-turbo, which established the convention: **quality Q is the median
butteraugli 3-norm and ssimulacra2 that libjpeg-turbo at `-quality Q` with 4:4:4 sampling
reaches on SDR renditions of the same images.**

| Quality | butteraugli 3-norm target | ssimulacra2 target |
|---|---|---|
| 85 | 1.129 | 80.8 |
| 90 | 0.965 | 84.0 |
| 95 | 0.732 | 88.4 |
| 98 | 0.595 | 90.6 |

To see how much this choice matters, the whole comparison is repeated with the levels
defined by **jpegli** (4:4:4) and by **WebP** (`cwebp` defaults, which are always 4:2:0).
jpegli gives nearly the same levels and the same conclusions. WebP's quality scale stops
improving near the top (median ssimulacra2 never exceeds about 86), so WebP "q95" and "q98"
correspond to roughly libjpeg-turbo q92–93; the JPEG XL advantage measured there is
correspondingly smaller (1.11× and 1.15×), in line with the quality trend.

For every image and configuration, the rate-distortion curve is interpolated to find the bits
needed to reach each target. Results for plain nominal `-q` values are reported as well,
since that is what users actually type.

### Metrics

Both metrics are the tools shipped with libjxl (`butteraugli_main`, `ssimulacra2`). For PQ
input both work in absolute luminance (10000-nit PQ intensity target), so they account for
how bright the content is meant to be.

On this HDR material ssimulacra2 has a compressed top end: an invisible 14-bit
requantisation already scores about 93.6, and no codec setting scores much above 94. It
therefore distinguishes quality 95 from 98 poorly. Butteraugli degrades smoothly in that
range, so it carries more weight for the high-quality levels.

### Statistics

The image is the unit of analysis. Comparisons are paired by image and summarised on the log
scale of the size ratio (AVIF bytes ÷ JPEG XL bytes at equal quality). The report gives:

- the per-image geometric mean, the median image and the total-bytes ratio, since they
  answer different questions ("a typical image" vs. "total storage");
- bootstrap 95% confidence intervals over images, a paired t-test and Wilcoxon test, and an
  equivalence test (TOST) at ±5% and ±10%;
- Holm-corrected p-values. The primary comparison, fixed in advance, is default speeds
  (cjxl e7 vs avifenc s6), both metrics, four quality levels.

Random resampling uses xoshiro256** seeded through splitmix64 (`src/rng.h`, with a bit-exact
Python mirror in `bench/rng.py`), so every number is reproducible from the seed.

## Results

### Compression

Default speeds, butteraugli-matched; ratio = AVIF bytes ÷ JPEG XL bytes for the same quality
(above 1 means JPEG XL files are smaller):

| Quality | Geometric mean [95% CI] | Median image | Total bytes [95% CI] | Holm-adjusted p |
|---|---|---|---|---|
| 85 | 1.03 [0.97–1.10] | 1.08 | 1.11 [1.05–1.17] | 0.53 |
| 90 | 1.08 [1.02–1.14] | 1.12 | 1.13 [1.08–1.18] | 0.06 |
| 95 | 1.24 [1.18–1.31] | 1.21 | 1.23 [1.16–1.31] | < 0.001 |
| 98 | 1.64 [1.47–1.86] | 1.57 | 1.48 [1.34–1.67] | < 0.001 |

How to read this:

- **Quality 85**: the difference is small and not statistically significant per image, and
  it depends on content. AVIF needs fewer bits on smooth, low-bitrate images (clear skies,
  studio backdrops; up to about 25% fewer), while JPEG XL needs fewer on detailed ones
  (foliage, noisy night skies, city scenes; 10–35% fewer). The ratio rises steadily with
  image complexity (Spearman ρ = 0.64), with the crossover near 0.45 bpp. Because detailed
  images dominate total storage, AVIF needs about 11% more bytes in total.
- **Quality 90**: a modest JPEG XL advantage (about 8%), consistent with the trend but not
  robust to correction for multiple comparisons.
- **Quality 95 and 98**: JPEG XL needs clearly fewer bits on all or nearly all images.
  At 98, 10-bit AVIF approaches its precision limit: its best setting (`-q 100`, about
  7.2 bpp) reaches a butteraugli 3-norm of about 0.26, while JPEG XL reaches 0.17 at about
  3.7 bpp.
- **Slower presets narrow the gap.** cjxl e9 against avifenc s4 is level at 85 and 90,
  and favours JPEG XL by about 14% at 95 and 35% at 98.
- **12-bit AVIF** is level with JPEG XL up to quality 95 and about 14% larger at 98. It
  needs AV1's Professional profile, which has narrower decoder support than 10-bit.

### AVIF bit depth and chroma subsampling

The default comparison uses 10-bit 4:4:4 AVIF. The same comparison was repeated for 8, 10
and 12 bits, each with 4:4:4 and 4:2:0 (avifenc s6 vs cjxl e7, butteraugli-matched):

| AVIF | AV1 profile | q85 | q90 | q95 | q98 | best reachable butteraugli |
|---|---|---|---|---|---|---|
| 8-bit 4:4:4 | High | 2.86× (8/24) | 2.44× (5/24) | 1.85× (2/24) | 1.69× (1/24) | 1.63 |
| 8-bit 4:2:0 | Main | 2.26× (6/24) | 2.00× (3/24) | 1.57× (1/24) | none reach | 1.65 |
| 10-bit 4:4:4 | High | 1.03× | 1.08× | 1.24× | 1.64× | 0.26 |
| 10-bit 4:2:0 | Main | 1.07× | 1.16× (23/24) | 1.38× (21/24) | 1.76× (16/24) | 0.51 |
| 12-bit 4:4:4 | Professional | 0.98× | 1.00× | 1.05× | 1.14× | 0.05 |
| 12-bit 4:2:0 | Professional | 1.03× | 1.08× (23/24) | 1.16× (21/24) | 1.33× (18/24) | 0.41 |

Ratios are AVIF bytes ÷ JPEG XL bytes; (n/24) is how many images AVIF can bring to that
quality at all. The ratio covers only those images, so it understates the AVIF penalty.

- **8-bit AVIF cannot store PQ HDR at these qualities.** Even `-q 100` stays worse than
  the q85 target on 16 of 24 images. Converting the source to 8-bit BT.2020 YCbCr and back,
  with no compression, gives the same error, so the limit is 8-bit PQ itself, not the encoder.
- **4:2:0 costs bits at every level on this content**, including q85. This matters because
  10-bit 4:2:0 (Main profile) is the AVIF variant with the widest decoder support.
- **12-bit 4:2:0** is worse than 12-bit 4:4:4 at every level and needs the same
  Professional profile.

### Speed

Idle 16-core Ryzen 9 9950X3D; median over six images and four quality levels; encoders timed
as command-line tools from PNG, decoders as libraries to 16-bit RGB.

| | 2 MP, 1 thread | 33 MP, 1 thread | 33 MP, 16 threads |
|---|---|---|---|
| Encode, cjxl e7 | 0.59 s | 9.1 s | 5.4 s |
| Encode, avifenc s6 | 1.48 s | 17.5 s | 5.9 s |
| Decode, JPEG XL | 34 ms | 429 ms | 122 ms |
| Decode, AVIF (dav1d + YUV→RGB) | 34 ms | 624 ms | 334 ms |

- JPEG XL encodes faster on one thread; with 16 threads the default settings are close.
- Decoding takes the same time on one thread; JPEG XL scales better with threads. Of AVIF's
  334 ms, 220 ms is AV1 decoding and the rest is libavif's conversion to RGB, which a
  renderer that consumes YUV directly could skip.
- Peak encoder memory at 33 MP: cjxl e7 0.85 GiB, avifenc s6 1.2 GiB, avifenc s4 1.6 GiB.
  cjxl e9 is the outlier: 8.8 GiB, and 69 s with 16 threads because it barely uses them.
- JPEG XL output is identical for any thread count. avifenc picks AV1 tiling from the thread
  count, so its output changes slightly (±0.5% in size at 33 MP).

### Very large images (8192×4096)

- **No tiling seams in either format at default settings.** Error steps across AV1 tile
  boundaries and JPEG XL group/DC-group boundaries are within a few percent of ordinary block
  edges and track what the content itself shows. The detector does find seams in a positive
  control: an AVIF grid of eight independently coded 2048×2048 cells (`avifenc -g 4x2`),
  where the boundary columns stand out by about 1.2–1.5×.
- **No global quality penalty.** Each 2048×2048 region has the same quality inside the full
  encode as when encoded alone (Δ butteraugli within ±0.04, Δ ssimulacra2 within ±0.6), and
  full images are within 1% of the size of the separately encoded regions.
- **No detail destroyed along boundaries.** [docs/large-image-seams.md](docs/large-image-seams.md)
  checks the *largest* butteraugli error near every boundary, which would catch an encoder that
  hides a seam by smoothing it. Boundaries in both formats are no worse than ordinary block
  edges, and a control with the image shifted by 1,024 pixels gives the same result. AVIF's
  few large local errors (faint stains, a small cloud smoothed away) come from AV1's smoothing,
  not from its tiles.

### Below quality 85

A separate note, [docs/low-quality.md](docs/low-quality.md), repeats the comparison at
quality 70, 75 and 80. That range matters for social media and other services where cost
weighs more than image quality. There the default-speed formats tie (AVIF ÷ JPEG XL
0.98–1.01 on butteraugli), the slowest AVIF setting is a few percent smaller, and the
fastest AVIF setting is about 20% larger. The JPEG XL advantage reported above is a
high-quality effect. The corpus is HDR, while social media content is mostly 8-bit SDR,
so treat the note as indicative.

### Tuning AVIF's encoder options

Two notes look at whether better libaom options change the picture:
- [docs/avif-tune-iq.md](docs/avif-tune-iq.md) compares the tune modes and measures what each
  setting of the default `tune=iq` contributes.
- [docs/avif-flags.md](docs/avif-flags.md) tests the other flags and their combinations, and
  checks the result on held-out images.

On held-out images, `-a deltaq-mode=3 -a qm-min=0 -a qm-max=8` (optionally with
`-a tune=ssimulacra2`) saves 6–12% of AVIF's bits at no extra encode time. That brings q85–90
to a tie with default cjxl, while AVIF still needs 14–32% more bits at q95–98. It also lowers the
best quality avifenc reaches short of lossless. JPEG XL's options were not tuned in the same
way.

### Archiving and what websites serve

- [docs/archiving.md](docs/archiving.md) looks at the worst error anywhere in the image
  (butteraugli max-norm), which is what matters for archiving, and at lossless sizes. For
  the same worst-case error, default AVIF needs 1.75–1.9× the bits of default JPEG XL.
  10-bit AVIF levels off at a median max-norm of 0.70, where JPEG XL reaches 0.20 (at
  `--distance 0.05`) for about the same bits. JPEG XL stores the 16-bit source
  exactly; AV1 cannot, and at equal 10- or 12-bit precision AVIF's lossless files are 1.39×
  larger.
- [docs/web-image-quality.md](docs/web-image-quality.md) measures the images that 100 websites
  serve: format, size, bits per pixel, and the JPEG/WebP quality read from the files. 57
  sites could be measured. The median site serves JPEG at about quality 85, and WebP mostly
  at cwebp's default of 80. Estimated two ways, the median served JPEG scores about
  ssimulacra2 80, just below this study's q85 tier.

### 8-bit SDR images

[docs/sdr.md](docs/sdr.md) repeats the comparison on 50 8-bit images: Kodak, downscaled
camera photos, and synthetic text and graphics.
- **Up to q85 the result is split.** ssimulacra2 gives AVIF about 10% fewer bits, while
  butteraugli gives JPEG XL up to 12% fewer.
- **From q90 up,** JPEG XL is ahead on both metrics. 8-bit AVIF cannot reach the q98
  butteraugli tier on 39 of 50 images.
- **On text and graphics,** AVIF needs a third to two thirds of JPEG XL's bits.

[docs/checklist-results.md](docs/checklist-results.md) covers:
- small-file overhead: about 270 bytes more for AVIF;
- determinism: AVIF output changes between 1 and more encoder threads;
- decoder memory: AVIF needs about twice JPEG XL's working memory at 8192×4096;
- predictability of the quality setting, and hitting a target file size;
- code size.

### Existing JPEGs

[docs/jpeg-recompression.md](docs/jpeg-recompression.md) takes 988 served JPEGs and 24 camera-style
JPEGs with no original at hand.
- **JPEG XL** stores them losslessly about 20% smaller, and gives back the identical JPEG file.
- **AVIF** must decode and encode them again. On camera JPEGs, AVIF at JPEG XL's size scores below
  the JPEG against the original; even at -q 95 it does not get back to the JPEG's quality.

### What else a codec benchmark should cover

[docs/codec-benchmark-checklist.md](docs/codec-benchmark-checklist.md) lists 32 categories that matter
when choosing an image codec, from density and speed to attack surface and long-term
preservation. For each it says why it matters, how to measure it, and how far this project
covers it. The main gaps are a viewing test with people, generation loss, progressive
previews, and specification complexity.

## Possible sources of bias

A comparison like this can tilt without anyone intending it. Known risks, and what is done
about them:

- **Metric provenance.** Butteraugli was developed alongside JPEG XL, and libjxl's encoder
  is tuned with it. ssimulacra2 also comes from the JPEG XL ecosystem. On the other side,
  libaom documents its default still-image mode `tune=iq` as "guided by the SSIMULACRA 2
  metric and subjective quality checks", and also offers `tune=ssimulacra2` outright. So
  each format's encoder is tuned towards one of the two metrics. On independent grounds,
  butteraugli 3-norm came out on top in a thorough metric comparison within the ISO JPEG
  AIC-3 work (not yet published). Both metrics are reported, the metric-tuned AVIF mode is
  tested separately, and conclusions that hold under only one metric are labelled as such.
- **Quality anchor.** Defining quality levels via libjpeg-turbo on SDR renditions is a
  choice. jpegli and WebP are run as alternative anchors; the report shows how the ratio
  changes continuously with the quality level, so no conclusion rests on a sharp boundary.
- **Corpus.** All 24 images are equirectangular HDR panoramas from one source. The
  quality-85 result in particular depends on how many smooth sky images the corpus contains.
  Results may differ for other content (portraits, product photos, screen content) and for
  ordinary camera framing.
- **Settings.** Encoders are used close to their defaults. Expert tuning of either encoder
  could change the results, which is why the fast, default and slow presets are all
  reported.
- **No human viewing study.** All quality judgements here are metric-based.

Corrections, additional encoders or settings, and other test corpora are welcome.

## Running it

No root access is needed; everything is built under `third_party/`.

```sh
scripts/build_deps.sh && scripts/build_tools.sh   # pinned codecs, metrics, decode_bench
.venv/bin/python scripts/fetch_corpus.py           # download + render the HDR corpus (~1.5 GB)
.venv/bin/python scripts/run_anchor.py             # libjpeg-turbo quality anchor
.venv/bin/python scripts/run_anchor.py --encoder jpegli   # alternative anchors
.venv/bin/python scripts/run_anchor.py --encoder webp
.venv/bin/python scripts/run_rd.py -j 30           # rate-distortion sweep (about 1 h on 32 threads)
.venv/bin/python scripts/analyze.py                # tiers, statistics -> results/summary.json
.venv/bin/python scripts/analyze_lowq.py           # q70-80 tiers -> docs/low-quality.md tables
.venv/bin/python scripts/run_large.py              # 8192x4096 tiling study
.venv/bin/python scripts/run_seam_max.py && .venv/bin/python scripts/run_seam_shift.py && .venv/bin/python scripts/analyze_seam_max.py --crops   # docs/large-image-seams.md
.venv/bin/python scripts/run_timing.py             # speed study (run on an idle machine)
.venv/bin/python scripts/run_memory.py             # peak encoder memory
.venv/bin/python scripts/make_report.py            # report/index.html
.venv/bin/python scripts/make_pdf.py               # report/report.pdf (needs Chrome or Chromium)
.venv/bin/python scripts/explore_avif.py --family tune -j 1    # AVIF option exploration (also: flags, combo)
.venv/bin/python scripts/analyze_explore.py --family any --split tune   # (and --split holdout, --split all --jxl)
.venv/bin/python scripts/make_explore_docs.py      # tables in docs/avif-tune-iq.md, docs/avif-flags.md
.venv/bin/python scripts/run_archive.py && .venv/bin/python scripts/analyze_archive.py   # docs/archiving.md
.venv/bin/python scripts/web_survey.py && .venv/bin/python scripts/web_analyze.py     # docs/web-image-quality.md (network)
.venv/bin/python -I scripts/estimate_web_jpeg_ssim2.py && .venv/bin/python scripts/show_web_jpeg_quality.py   # served-JPEG ssimulacra2
.venv/bin/python scripts/make_sdr_corpus.py && .venv/bin/python scripts/run_sdr.py -j 1 && .venv/bin/python scripts/analyze_sdr.py   # docs/sdr.md
.venv/bin/python scripts/run_checklist_encodes.py small determinism memory && .venv/bin/python scripts/analyze_sdr.py --set small   # docs/checklist-results.md
.venv/bin/python scripts/analyze_checklist.py --set hdr && .venv/bin/python scripts/analyze_checklist.py --set sdr && .venv/bin/python scripts/code_size.py
.venv/bin/python -I scripts/run_jpeg_recompress.py --fetch && .venv/bin/python -I scripts/run_jpeg_recompress.py --run && .venv/bin/python -I scripts/analyze_jpeg_recompress.py   # docs/jpeg-recompression.md
python3 tests/test_rng.py                          # RNG: Python mirror matches src/rng.h
```

| Path | Contents |
|---|---|
| `bench/` | PNG/cICP I/O, HDR rendering, codec and metric wrappers, RNG |
| `scripts/` | the pipeline above |
| `src/` | `rng.h`, `decode_bench.cc` (in-memory decode timing for both formats) |
| `corpus/polyhaven_manifest.json` | image list with URLs and checksums |
| `results/` | raw per-encode measurements (JSONL) and `summary.json` |
| `report/` | the generated report |

## License

Code: BSD-3-Clause. Test images: CC0, from Poly Haven, downloaded rather than redistributed.
