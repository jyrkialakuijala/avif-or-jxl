# Checklist results: overhead, determinism, memory, predictability, code size

This note measures seven items of the [codec benchmark checklist](codec-benchmark-checklist.md)
that the main study did not cover, or covered only in part. The encoders are the same:
cjxl 0.13.0, and avifenc 1.4.2 with libaom 3.15.3, decoding with dav1d 1.5.5.

Code: `scripts/run_checklist_encodes.py` (small files, determinism, decoder memory),
`scripts/analyze_checklist.py` (variability, predictability, target size),
`scripts/analyze_sdr.py --set small` (thumbnails), `scripts/code_size.py` (code size).
Data: `results/small_images.jsonl`, `results/rd_small.jsonl`, `results/determinism.jsonl`,
`results/decode_memory.jsonl`, `results/checklist_hdr.json`, `results/checklist_sdr.json`,
`results/code_size.json`.

## Summary

| item | JPEG XL | AVIF |
|---|---|---|
| 7. smallest possible file (1×1 or 8×8) | 23–34 bytes | 293–304 bytes |
| 7. thumbnails, 64 px (butteraugli) | — | 1.10× JPEG XL's bits |
| 7. thumbnails, 128–256 px, q70–q85 (butteraugli) | — | 0.87–0.97× JPEG XL's bits |
| 16. same file across encoder thread counts | yes | no: 1 thread differs from 2, 4 and 8 |
| 16. same pixels from any decoder | yes | yes (dav1d and libaom agree bit for bit) |
| 12. decoder peak memory, 8192×4096, beyond the output image | about 100 MiB | about 215 MiB |
| 17. margin cost to reach a tier on 90% of images, HDR | 1.09–1.30 (butteraugli) | 1.16–1.45 |
| 17. margin cost, SDR | 1.18–1.27 (butteraugli) | 1.16–1.37 |
| 18. hitting a file size within 3% | 5–7 encodes, never fails | 4–6 encodes, fails often at high quality |
| 29. decoder code, x86-64 machine code | about 2.4 MB | about 3.2 MB |

## 7. Fixed overhead for small images

**Smallest possible files.** A 1×1 and an 8×8 grey image, encoded with each format's
smallest settings:

| format | 1×1 | 8×8 |
|---|---|---|
| JPEG XL lossy | 34 | 33 |
| JPEG XL lossless | 23 | 26 |
| AVIF lossy | 303 | 304 |
| AVIF lossless | 293 | 294 |
| JPEG | 283 | 283 |
| WebP lossy | 44 | 44 |

AVIF carries about 270 bytes more than JPEG XL in every file, mostly the HEIF container's
boxes. JPEG's 283 bytes are its Huffman and quantisation tables.

**Thumbnails.** The 24 Kodak images were downscaled to 64, 128 and 256 px on the long side.
Each cell is AVIF's bits ÷ JPEG XL's bits at default speeds (cjxl e7, avifenc s6 4:4:4),
by butteraugli 3-norm:

| long side | q70 | q80 | q85 | q90 | q95 |
|---|---|---|---|---|---|
| 64 px | 1.11 | 1.10 | 1.10 | 1.11 | 1.25 |
| 128 px | 0.91 | 0.94 | 0.97 | 1.02 | 1.26 |
| 256 px | 0.87 | 0.92 | 0.97 | 1.04 | 1.53 |

- **At 64 px** the files are about 1.4 kB, and AVIF's container overhead costs it about 10%.
- **At 128 and 256 px** AVIF needs fewer bits up to q85. JPEG XL needs fewer from q90 up.
- **ssimulacra2 is not used at 64 and 128 px.** Its multi-scale pyramid runs out of pixels,
  so the libjpeg tiers it defines are implausibly low there: 17–77 at 64 px. At 256 px it
  gives AVIF 0.81–0.92× JPEG XL's bits up to q95, and 1.11× at q98.

## 16. Determinism

Twelve images were encoded at q90: 6 HDR and 6 SDR, covering photo, noise, user interface and
gradient. Each was encoded twice with 1 thread, then with 2, 4 and 8 threads, and every file
was decoded with 1 and 8 threads.

- **JPEG XL:** every encode of an image is byte-identical, and every decode gives the same
  pixels.
- **AVIF:**
  - Repeated encodes with the same thread count are identical.
  - The 1-thread file differs from the 2-, 4- and 8-thread files, which agree with each
    other. On kodim23 the difference is 30 bytes in 87,900.
  - Decodes do not depend on the decoder's thread count.
  - dav1d and libaom decode every file to the same pixels.

So an AVIF pipeline that changes its encoder thread count between runs gets different
files. Caches and reproducible builds see that as a change.

## 12. Decoder peak memory

These are peak resident set sizes of `decode_bench` decoding to 16-bit RGB at q90. The
output buffer alone takes 12 MiB at 2048×1024 and 192 MiB at 8192×4096.

| image size | decoder | 1 thread | 4 threads |
|---|---|---|---|
| 2048×1024 | JPEG XL | 26 MiB | 30 MiB |
| 2048×1024 | AVIF (dav1d) | 32 MiB | 34 MiB |
| 8192×4096 | JPEG XL | 293 MiB | 300 MiB |
| 8192×4096 | AVIF (dav1d) | 407 MiB | 432 MiB |

Beyond the output buffer, AVIF uses about twice JPEG XL's working memory at 8192×4096:
about 215 MiB against about 100 MiB. A likely reason, not checked here, is that AVIF
decoding keeps a full YUV frame from dav1d besides the RGB output, while libjxl writes
its output group by group.

## 3, 17 and 18. Variability, predictability and target size

These are computed from the existing rate–quality sweeps, with no new encodes:
- the main study's 24 HDR images;
- the 50-image SDR corpus ([sdr.md](sdr.md)).

- **3, variability at one setting.** Each image is encoded with the median setting that
  reaches a tier, and the table gives the 10th–90th percentile of the quality that results.
  - On HDR, AVIF's spread is wider on both metrics.
  - On SDR the picture is mixed. By butteraugli at q90, JPEG XL images land at 0.49–1.01
    and AVIF images at 0.80–1.01; JPEG XL's spread is wider because many images come out
    better than they need to. By ssimulacra2 at q90, JPEG XL lands at 83.1–89.6 and AVIF
    at 84.8–88.8.
- **17, predictability.** An operator who wants 90% of images to reach a tier must use the
  90th-percentile setting for every image. Margin cost is the bits that setting spends
  divided by the bits each image needed, as a geometric mean; 1.00 would be perfectly
  predictable.

  | margin cost | JPEG XL (cjxl e7) | AVIF (avifenc s6) |
  |---|---|---|
  | HDR, butteraugli | 1.09–1.30 | 1.16–1.45 |
  | HDR, ssimulacra2 | 1.21–1.50 | 1.38–1.82 |
  | SDR, butteraugli | 1.18–1.27 | 1.16–1.37 |
  | SDR, ssimulacra2 | 1.21–1.36 | 1.15–1.36 |

  On HDR, JPEG XL's setting is the more predictable. On SDR the two are about equal: AVIF
  is more predictable by ssimulacra2 at q85–q95, but less so at q98.
- **18, target file size.** Neither encoder has a target-size mode, so hitting a byte budget
  means searching the quality setting.
  - **Bisection:** for a budget equal to each image's own size at the tier, bisection needs
    a median of 5–7 encodes with either encoder.
  - **JPEG XL** never fails, because `-q` is fractional.
  - **avifenc's `-q` is an integer**, so at high quality one step can be larger than 3%.
    It fails to get within 3% on 5–17 of 24 HDR images, and on 8–24 of 50 SDR images at
    q95–q98.
  - **Size spread:** between images at one setting, the p90/p10 ratio of file size is 5–7.6×
    for JPEG XL and 6.5–11.6× for AVIF on HDR. On SDR it is 2.6–5.4× and 2.9–6.3×.

## 29. Implementation size

These are lines of source code (C, C++ and assembly, without tests or tools) and x86-64
machine code (`.text`) from this build.

| component | source lines | machine code |
|---|---|---|
| libjxl, decoder and shared | 42,753 | 2.19 MB |
| Highway (SIMD library used by libjxl) | 94,773 | 0.03 MB |
| Brotli, decoder and common | 12,915 | 0.17 MB |
| **JPEG XL decoder, total** | **150,441** | **2.39 MB** |
| libavif | 24,330 | 0.24 MB |
| libyuv (inside libavif, colour conversion) | — | 0.92 MB |
| dav1d, C | 44,554 | 2.02 MB (with assembly) |
| dav1d, x86 assembly | 156,997 | |
| **AVIF decoder, total** | **225,881** (x86) | **3.18 MB** |
| libjxl encoder | 35,180 | 4.69 MB |
| libaom (encoder and decoder) | 422,150 | 8.51 MB |

- **Highway's line count is mostly headers**, of which a build uses one target's share; its
  own machine code is small, because it is inlined into libjxl's.
- **dav1d also has ARM** (66,043 lines), LoongArch (20,155) and RISC-V (7,102) assembly.
- **Colour management is not counted for JPEG XL.** libjxl's CMS adds 0.21 MB, but decoding
  to the image's own colour space does not need it.
- **libaom's line count** is av1/common, av1/encoder, av1/decoder and aom_dsp.
