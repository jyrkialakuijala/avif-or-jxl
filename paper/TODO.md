# Paper: open review findings

Findings from three reviews of `paper.tex` (a journal editor, a professor of image quality and
user experience, a compression enthusiast) that could not be fixed by rewording or from existing
data. Each needs new measurements or a decision by the author.

## For the author to confirm

- [ ] Competing-interests statement: wording, affiliation, funding.
- [ ] "Exploratory comparisons were added after the primary results were seen" (Statistics).
- [ ] Target venue. This decides length, format and how much of the operational material stays.

## New experiments, most valuable first

- [ ] **Viewing test.** SDR photographs at quality 80, 85 and 90, where the metrics disagree.
      About 12 images, 20 to 30 observers, paired comparison against a hidden reference or the
      flicker test, fixed viewing distance, calibrated display, results in just-noticeable
      differences. Then check which metric predicted the outcome.
- [x] **Check the metrics against published subjective data** (done: Section "The metrics
      against human ratings", `scripts/analyze_cid22.py`, `scripts/analyze_aic_hdr.py`). Original item:: CID22 for SDR and the AIC-HDR2025
      dataset for HDR (both in `references.bib`). Cheaper than a viewing test of our own.
- [ ] **Bit rate at the visibility threshold.** The bits each encoder needs to stay within one
      just-noticeable difference of the original. Needs the viewing test or validated metrics.
- [ ] **A second AV1 encoder** (SVT-AV1, possibly rav1e), same levels and corpora.
- [ ] **Effort-matched comparison.** Bits against encoding time at fixed quality, over all efforts
      and speeds, in place of three presets that differ twofold in time.
- [ ] **Search libjxl's options** as libaom's were searched, on held-out images.
- [ ] **Broader HDR corpus**: ordinary camera framing, more than one source, a second tone-mapping
      pipeline.
- [ ] **Panoramas through a viewport.** Measure errors on reprojected views, not the flat
      equirectangular image.
- [ ] **Modern SDR corpus** at higher resolution, to stand beside or replace Kodak.
- [ ] **Text and graphics**: real screenshots and documents, more than 10 images, and a legibility
      criterion in place of photographic metrics. Verify that AV1's screen-content tools are the
      cause.
- [ ] **An independent metric**, for HDR in particular (for example ColorVideoVDP or HDR-VDP), and
      PSNR curves as a sanity check.
- [ ] **Real camera JPEGs** for the recompression study, and AVIF settings above `-q 95`.
- [ ] **Prior recompression tools** (Lepton, Brunsli) on the same 988 web JPEGs.
- [ ] **Loading experience**: time to a usable picture on a slow connection, progressive
      rendering.
- [ ] **Decoding on a phone-class processor**, not only a 16-core desktop.
- [ ] **Lossless**: efforts other than the default, and encoding and decoding times.
- [ ] **Encoder features left off**: AV1 film-grain synthesis, JPEG XL noise synthesis, progressive
      and faster-decoding modes. At least say why each was excluded.
- [ ] **Mechanism of the 12-bit result.** Why 12-bit AVIF closes most of the gap to JPEG XL.
- [ ] **A catalogue of JPEG XL's typical errors**, to balance the AVIF artefact figure.
- [ ] **`cjxl -e 9` at 33 megapixels** (8.8 GiB, barely multithreaded): find out whether it is
      intended, and report it upstream if not.
- [ ] **Energy, generation loss, damaged files** (already planned in the repository; the energy
      script is ready).

## Presentation

- [ ] Enlarge the artefact crops or add a difference image; the smoothing is hard to see in print.
- [ ] Shorten the abstract: lead with the one finding a practitioner needs.
- [ ] A column in just-noticeable differences beside the level names, once such data exist.
- [ ] Preregister the analysis of any further experiment.

## References

- [ ] Four related-work sources have verified bibliographic data but unread content
      (`alakuijala2020benchmarking`, `akyazi2019assessment`, `barman2020avif`,
      `testolina2023aic3dataset`); they are not cited yet. See `references-notes.md`.
- [ ] HEIF (ISO/IEC 23008-12) is not cited: edition and year could not be confirmed.
- [ ] The ITU reports BT.2390 and BT.2408 were verified by catalogue page only.

## From the fourth review (compression, colour science, user behaviour)

- [ ] **AVIF with ICtCp** for HDR (`--cicp 9/16/14`), same levels, against the YCbCr results.
- [ ] **Wide-gamut content.** The HDR sources have Rec.709 primaries; add images that fill
      Rec.2020 or P3, especially for the 4:2:0 results.
- [ ] **SDR metric luminance.** Repeat the SDR analysis with butteraugli at about 100 nits.
- [ ] **4:2:0 conversion.** Test `avifenc --sharpyuv`, and measure how much of the 4:2:0 penalty
      is chroma error leaking into luminance.
- [ ] **Per-image targets on the SDR corpus** and for the other presets
      (`scripts/analyze_paper_extras.py` covers HDR at default presets only).
- [ ] **Cluster the SDR bootstrap** by source image, and the thumbnails by Kodak image.
- [ ] **Devices.** Phone-sized and high-density viewing; what each level means there.
- [ ] **Zoom and inspection** as a factor in any viewing test.
- [ ] **HDR on real displays.** Peak below 1000 nits and system tone mapping.
- [ ] **Saliency.** Images with faces and text; region-weighted errors.
- [ ] **Decoder precision and dithering** in the 8-bit AVIF path: describe the no-compression
      control fully in the method, and check whether dithering changes the result.
- [ ] **A source for the link between load time and user behaviour**, if the paper is to argue
      from it.

## From the check against human ratings

- [ ] **Recompute the AIC-HDR2025 metric scores** with our tools and settings (needs the 600 MB
      image archive); the paper uses the study's own scores.
- [ ] **Find out why the metrics lean in opposite directions** on SDR (towards JPEG XL) and HDR
      (towards AVIF). Candidates: the encoders' different artefacts, image size, viewing protocol,
      the luminance range.
- [ ] **Encoder versions in CID22**: find the libjxl and libaom versions from its paper, and say
      how far the lean could change with `tune=iq`.
- [ ] **Per-codec calibration**: test whether a codec-specific offset to each metric, fitted on
      CID22, changes the SDR conclusions, and whether that is defensible across encoder versions.
- [ ] **CID22 training set scores** are not public; ask whether they can be used, for a larger
      sample at high quality.
