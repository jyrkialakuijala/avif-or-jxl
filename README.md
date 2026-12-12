# avif-or-jxl

A reproducible benchmark of **JPEG XL vs AVIF for high-quality HDR images** (quality 85–100,
10+ bits, BT.2100 PQ), measuring compression with **butteraugli 3-norm** and **ssimulacra2**,
practical **encode/decode times**, and whether **very large images (8192×4096)** suffer from
seams or other global artefacts caused by each format's internal tiling.

The end product is a report with a recommendation at quality 85, 90, 95 and 98.

> Status: work in progress. Results and the report will land in `report/`.

## What "quality Q" means here

Nominal `-q` values are not comparable across encoders (`cjxl -q` maps to a butteraugli
distance, `avifenc -q` to an AV1 quantizer table). So the tiers are anchored to the format
that defined the convention: **"quality Q" = the median butteraugli 3-norm / ssimulacra2
that libjpeg-turbo 4:4:4 at `-quality Q` reaches on SDR renditions of the same images**.
For each HDR image and encoder setting we then find the bits each format needs to reach
that target. Results for plain nominal `-q Q` are reported as well.

## Pipeline

| Step | Script |
|---|---|
| Build pinned libjxl, libavif, aom, dav1d, nasm (no root needed) | `scripts/build_deps.sh`, `scripts/build_tools.sh` |
| Download CC0 Poly Haven HDRIs and render PQ 16-bit PNGs (2048×1024 and 8192×4096) | `scripts/fetch_corpus.py` |
| libjpeg-turbo quality anchor | `scripts/run_anchor.py` |
| Rate-distortion sweep (all images × configs × q) | `scripts/run_rd.py` |
| Tier analysis, bootstrap CIs | `scripts/analyze.py` |
| 8192×4096 seam / tiling study | `scripts/run_large.py` |
| Timing study (idle machine) | `scripts/run_timing.py` |

```sh
scripts/build_deps.sh && scripts/build_tools.sh
.venv/bin/python scripts/fetch_corpus.py
.venv/bin/python scripts/run_anchor.py
.venv/bin/python scripts/run_rd.py -j 30
.venv/bin/python scripts/analyze.py
.venv/bin/python scripts/run_large.py
```

## Corpus

24 HDR panoramas from [Poly Haven](https://polyhaven.com) (CC0), selected deterministically
across content types (`corpus/polyhaven_manifest.json`, `scripts/select_polyhaven.py`).
Scene-linear EXR → exposure normalised (log-average → 18% of 203-nit diffuse white) →
Rec.2020 → ITU-R BT.2390 EETF roll-off to a 1000-nit peak → PQ, 16-bit PNG with a `cICP` chunk.

## License

BSD-3-Clause. Test images are CC0 (Poly Haven) and are downloaded, not redistributed.
