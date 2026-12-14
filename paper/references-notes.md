# Notes on references.bib

All 53 entries were checked on 2026-12-14 against a page that was actually opened. "DOI record"
below means the bibliographic record that `https://doi.org/<DOI>` serves through content
negotiation (the registration agency's record deposited by the publisher); the publisher's own
HTML landing pages for IEEE, SPIE and Springer were not opened (they answer automated clients
with an empty or challenge page). Three known errors in DOI records were corrected from a
second opened source, as noted.

## 1. Entries: what each supports, and where it was verified

### JPEG XL

- `iso18181-1` — Background "The formats" (replaces `\bibitem{jxl}`): the codestream standard, edition 2, 2024. Verified at https://jpeg.org/jpegxl/workplan.html (iso.org answered HTTP 403).
- `iso18181-2` — Background (lossless JPEG transcoding with bit-exact reconstruction needs the file format's `jbrd` box); Section "Moving existing JPEGs". The workplan page lists edition 3 as ISO/IEC 18181-2:2026. Verified at https://jpeg.org/jpegxl/workplan.html
- `sneyers2025jpegxl` — Background (group sizes, bit depth, XYB, JPEG recompression about 20 %); related work (subjective and CVVDP comparison with AVIF). arXiv only; no journal reference is recorded. Verified at https://arxiv.org/abs/2506.05987 (PDF read).
- `alakuijala2019jpegxl` — Background: architecture and coding tools of JPEG XL. DOI record https://doi.org/10.1117/12.2529237; author list taken from https://jpeg.org/jpegxl/documentation.html because the DOI record lists Szabadka twice and misspells Vandevenne.
- `alakuijala2020benchmarking` — related work: the JPEG XL authors' own benchmark. DOI record https://doi.org/10.1117/12.2556264; author list cross-checked at https://jpeg.org/jpegxl/documentation.html
- `rhatushnyak2019committee` — Background: public text of the committee draft (the ISO text is paywalled). Verified at https://arxiv.org/abs/1908.03565
- `jpeg2023whitepaper` — Background: feature summary of JPEG XL. Title, document number N100400 and year verified at https://jpeg.org/jpegxl/documentation.html; the PDF itself (ds.jpeg.org) failed TLS certificate verification and was not opened.
- `akyazi2019assessment` — related work: subjective and objective assessment of the JPEG XL proposals (JPEG committee evaluation; predates AVIF comparisons). DOI record https://doi.org/10.1117/12.2530196; content not opened.

### AVIF and AV1

- `avif-spec` — Background "The formats" (replaces `\bibitem{avif}`): v1.2.0, AOM Final Deliverable, 16 October 2025; grid derived image items; Baseline/Advanced profiles. Verified at https://aomediacodec.github.io/av1-avif/ (this version: https://aomediacodec.github.io/av1-avif/v1.2.0.html).
- `av1-spec` — Background (replaces `\bibitem{av1}`): profiles, bit depths, subsampling, tile limits; Section "Very large images". Version 1.0.0 with Errata 1, last modified 2019-01-08. Verified at https://aomediacodec.github.io/av1-spec/av1-spec.pdf (PDF read).
- `han2021av1` — Background: AV1 coding tools (directional intra prediction, transforms, restoration filters, palette, intra block copy). DOI record https://doi.org/10.1109/JPROC.2021.3058584; authors and title also at https://arxiv.org/abs/2008.06091
- `chen2020av1` — Background: AV1 coding tools, journal overview by Chen et al. DOI record https://doi.org/10.1017/ATSIP.2020.2

### Metrics and their evaluation

- `alakuijala2017guetzli` — Background "The metrics" (replaces `\bibitem{guetzli}`): butteraugli as the target of a perceptually guided encoder. Verified at https://arxiv.org/abs/1703.04421 (PDF read).
- `alakuijala2017users` — Background "The metrics": human-rater evidence for butteraugli-guided encoding. Verified at https://arxiv.org/abs/1703.04416
- `butteraugli-repo` — Background "The metrics": butteraugli itself; scope statement ("roughly corresponding to jpeg qualities 90 to 95"). Verified at https://github.com/google/butteraugli (README read).
- `ssimulacra2-repo` — Background "The metrics" (replaces `\bibitem{ssimulacra2}`): score scale and correlation tables. Verified at https://github.com/cloudinary/ssimulacra2 (README read).
- `sneyers2023cid22` — Background "The metrics" and Threats to validity: the subjective data ssimulacra2 was fitted to. Preprint only. DOI record https://doi.org/10.36227/techrxiv.22659061; BibTeX also at https://cloudinary.com/labs/cid22
- `cid22-dataset` — Threats to validity: correlation of butteraugli (2-norm, 3-norm, max-norm) and ssimulacra2 with subjective scores; related work (codec comparison at medium to near-lossless quality). Verified at https://cloudinary.com/labs/cid22
- `testolina2023aic3dataset` — Threats to validity (no viewing test yet): subjective data for the high-quality to nearly visually lossless range. DOI record https://doi.org/10.1109/QoMEX58391.2023.10178554; content not opened.
- `testolina2023assessment` — Threats to validity: the JPEG AIC-3 methodology. DOI record https://doi.org/10.1117/12.2677347; content not opened.
- `testolina2025finegrained` — Threats to validity; related work: AIC-3 boosted and plain triplet comparisons, quality in JND units. DOI record https://doi.org/10.1109/DCC62719.2025.00020; abstract read at https://arxiv.org/abs/2410.09501
- `jenadeleh2025hdr` — related work for the HDR sections: AIC-HDR2025 subjective HDR dataset. DOI found through the Crossref title search (https://api.crossref.org, record 10.1109/qomex65720.2025.11219975); abstract and authors read at https://arxiv.org/abs/2506.12505
- `jenadeleh2025learning` — related work: AIC-3 applied to JPEG AI. DOI record https://doi.org/10.1109/QoMEX65720.2025.11219943; abstract read at https://arxiv.org/abs/2504.06301

### Related comparisons of JPEG XL and AVIF

- `sneyers2022contemplating` — Introduction and related work. Verified at https://cloudinary.com/blog/contemplating-codec-comparisons (published 2022-12-14).
- `avifteam2022comparisons` — Introduction and related work. Verified at https://storage.googleapis.com/avif-comparison/index.html (updated 2022-12-14).
- `mroczek2024adopting` — related work, Section "Operational properties": deployment experience at scale. Verified at https://aomedia.org/docs/ICIP-2024-Adopting-Modern-Image-Codecs-at-Scale.pdf (slides read; not a paper in the ICIP proceedings as far as verified).
- `barman2020avif` — related work: early academic evaluation of AVIF. DOI record https://doi.org/10.1109/QoMEX48832.2020.9123131; content not opened.

### Lossless JPEG recompression

- `horn2017lepton` — Section "Moving existing JPEGs": prior work, lossless JPEG recompression to 77 % on average. Verified at https://www.usenix.org/conference/nsdi17/technical-sessions/presentation/horn and https://arxiv.org/abs/1704.06192. The USENIX page spells the third author "Lesniewski-Lass"; the authors' own arXiv record has "Lesniewski-Laas", which the entry uses.
- `brunsli-repo` — Section "Moving existing JPEGs": the predecessor of JPEG XL's JPEG recompression ("22% decrease in file size while allowing the original JPEG to be recovered byte-by-byte"). Verified at https://github.com/google/brunsli (README read).

### Encoders and decoders

- `libjxl` — Method "Encoder configurations" (replaces `\bibitem{libjxl}`): v0.13.0, released 2026-11-11. Verified at https://github.com/libjxl/libjxl/releases/tag/v0.13.0 (GitHub API).
- `libavif` — Method (replaces part of `\bibitem{libavif}`): v1.4.2, released 2026-05-26; changelog entry on the tune=iq default. Verified at https://github.com/AOMediaCodec/libavif/releases/tag/v1.4.2 and its CHANGELOG.md.
- `libaom` — Method: v3.15.3, dated 2026-10-20 in its CHANGELOG. Verified at https://aomedia.googlesource.com/aom/+/refs/tags/v3.15.3/CHANGELOG
- `libaom-tune` — Background "The encoders" and Threats to validity: documentation of `tune=iq` and `tune=ssimulacra2`. Verified at https://aomedia.googlesource.com/aom/+/refs/tags/v3.15.3/aom/aomcx.h and the CHANGELOG at the same tag.
- `dav1d` — Method and Section "Encoding and decoding speed": tag 1.5.5, dated 2026-11-16. Verified at https://code.videolan.org/videolan/dav1d (GitLab API, tags).
- `libjpeg-turbo` — Method "Quality levels" (replaces part of `\bibitem{anchors}`): the quality anchor. The paper names no version; the newest release seen was 3.2.1 (2026-10-27). Verified at https://libjpeg-turbo.org/ and https://github.com/libjpeg-turbo/libjpeg-turbo
- `jpegli-repo` — Method "Quality levels": alternative anchor. Verified at https://github.com/google/jpegli (README read).
- `szabadka2024jpegli` — Method "Quality levels": announcement of jpegli, 3 April 2024. Verified at https://opensource.googleblog.com/2024/04/introducing-jpegli-new-jpeg-coding-library.html
- `bruse2024jpegli` — Method "Quality levels": rater study of jpegli at about libjpeg-turbo quality 95. Verified at https://arxiv.org/abs/2403.18589
- `libwebp` — Method "Quality levels": alternative anchor, tag v1.6.0 (tagged commit dated 2025-07-08). Verified at https://chromium.googlesource.com/webm/libwebp and the GitHub mirror's tag list.

### HDR and colour

- `itu-bt2100` — Method "Test images" (PQ): BT.2100-3 (02/2025), in force. Verified at https://www.itu.int/rec/R-REC-BT.2100
- `itu-bt2020` — Method "Test images" (Rec. 2020 primaries): BT.2020-2 (10/2015), in force. Verified at https://www.itu.int/rec/R-REC-BT.2020
- `itu-bt2390` — Method "Test images" (highlight roll-off, EETF): Report BT.2390-12 (03/2025). Verified at https://www.itu.int/pub/R-REP-BT.2390 (catalogue page; the report PDF was not opened).
- `itu-bt2408` — Method "Test images" and "Quality levels" (203 cd/m2 reference white): Report BT.2408-9 (03/2026); the title changed from "Guidance for operational practices in HDR television production" (up to -8, 11/2024) to "Guidelines for operational practices in high dynamic range television production". Verified at https://www.itu.int/pub/R-REP-BT.2408 (catalogue page; the report PDF was not opened).
- `w3c-png3` — Method "Timing" and HDR input files (PNG with the `cICP` chunk): W3C Recommendation, 24 June 2025. Verified at https://www.w3.org/TR/png-3/

### Statistics and random numbers

- `holm1979simple` — Method "Statistics" (Holm correction). Verified at the zbMATH Open record https://zbmath.org/3624650 (Zbl 0402.62058), a bibliographic database, not the publisher: JSTOR (https://www.jstor.org/stable/4615733) answered with a JavaScript challenge and the article has no registered DOI. The issue number is left out because the record does not give it.
- `schuirmann1987comparison` — Method "Statistics" (equivalence tests, TOST). DOI record https://doi.org/10.1007/BF01068419
- `efron1979bootstrap` — Method "Statistics" (bootstrap confidence intervals). DOI record https://doi.org/10.1214/aos/1176344552
- `blackman2021scrambled` — Reproducibility (xoshiro256**). DOI record https://doi.org/10.1145/3460772; generator family and the advice to seed with SplitMix also read at https://prng.di.unimi.it/
- `steele2014splittable` — Reproducibility (splitmix64 originates in SplitMix). DOI record https://doi.org/10.1145/2660193.2660195

### Test corpora and web statistics

- `polyhaven` — Method "Test images" (replaces part of `\bibitem{corpora}`): CC0 licence of the HDR panoramas. Verified at https://polyhaven.com/license
- `kodak` — Method "Test images": the 24 Kodak images. Verified at https://r0k.us/graphics/kodak/
- `imagecompression-info` — Method "Test images". Verified at https://imagecompression.info/test_images/
- `judis2024media` — Section "What websites serve", independent comparison point: of all images on the crawled web in 2024, JPEG 32.4 %, PNG 28.4 %, GIF 16.8 %, WebP 12 %, SVG 6.4 %, ICO 1.3 %, AVIF 1.0 %; the crawler did not accept JPEG XL. Verified at https://almanac.httparchive.org/en/2024/media (the 2025 Web Almanac has no Media chapter: https://almanac.httparchive.org/en/2025/media is HTTP 404).

### Material for a related-work paragraph (quality range and metrics of each comparison)

Only what the opened page states is given.

- `sneyers2025jpegxl` — subjective results in JND units (AIC-3 triplet comparisons) on a few images plus CVVDP aggregates with libjxl 0.11.1 and libavif 1.1.1 (aom 3.11.0). By content: nature, JPEG XL ahead of all others by 20–30 %; urban, similar to AVIF; indoors, AVIF slightly better on average; illustrations, AVIF ahead by about 20–30 %. HDR by CVVDP: "in the low-quality range (below 0.5 bpp), AVIF performs better, while in the medium to high quality range, JPEG XL performs about 20% better than AVIF."
- `cid22-dataset` / `sneyers2023cid22` — subjective opinion scores, 250 reference images and 21,903 distorted images, JPEG, WebP, AVIF, JPEG XL and others, medium quality to near visually lossless; 8-bit SDR.
- `avifteam2022comparisons` — objective only: "averages the MS-SSIM BD-Rate from the subset1 and Kodak test sets in the range of 0.1 to 3 bits per pixel", 13 metrics measured; decoding and encoding speed; 8-bit SDR.
- `sneyers2022contemplating` — reply to the above with CID22 subjective data and metric correlations; reads the AVIF team's own tables as "9 out of the 13 quality metrics measured favor JPEG XL" at practical speed presets.
- `jenadeleh2025hdr` — HDR, subjective (AIC-3, four controlled labs, 151 participants, 34,560 ratings): 100 test images from five HDR sources, four codecs at five levels, "from visible distortions to compression levels below the visually lossless threshold". The abstract does not name the four codecs, and the paper body was not read.
- `testolina2025finegrained` — subjective, JND units, high-fidelity range; the abstract does not list the codecs.
- `mroczek2024adopting` — industry slides (Meta): BD-rates under SSIMULACRA 2.1 against encode latency; JPEG XL experiments from 2021.
- `alakuijala2020benchmarking`, `akyazi2019assessment`, `barman2020avif`, `testolina2023aic3dataset` — bibliographic data verified, content not opened, so no quality range or metric is stated here.

## 2. Looked for but not verified (not in references.bib unless stated)

- **ISO/IEC 18181-1 on iso.org** (https://www.iso.org/standard/85066.html): HTTP 403 for automated clients. Edition and year are taken from the JPEG committee's workplan page instead (entries are included).
- **HEIF, ISO/IEC 23008-12, current edition and year**: iso.org answered HTTP 403. The AVIF v1.2.0 normative references give only the title ("Information technology — High efficiency coding and media delivery in heterogeneous environments — Part 12: Image File Format", https://www.iso.org/standard/89044.html) without a year; https://www.mpeg.org/standards/MPEG-H/12/ lists "ISO/IEC 23008-12:2017 [Edition 1]" and a 4th edition in progress but no years for editions 2 and 3. Left out.
- **Holm (1979) at the publisher**: JSTOR not reachable; included from zbMATH Open as stated above.
- **JPEG XL white paper PDF**: ds.jpeg.org failed TLS certificate verification; the entry rests on the documentation page's listing.
- **A journal version of the JPEG XL overview** (arXiv:2506.05987): none found; arXiv shows no journal reference.
- **CID22 as an IEEE MultiMedia article**: the dataset page's own BibTeX says `pubstate={Submitted}`; only the TechRxiv preprint DOI resolves. The DOI 10.1109/MMUL.2023.3340853 does not exist.
- **A butteraugli-specific peer-reviewed publication**: none found; the repository and the two Guetzli preprints are cited instead.
- **A SSIMULACRA 2 paper or report**: none found; the repository README and the CID22 preprint are the citable sources.
- **A peer-reviewed jpegli paper**: none found; arXiv preprint and the blog announcement are cited.
- **Chen et al., "An Overview of Core Coding Tools in the AV1 Video Codec", PCS 2018** (DOI 10.1109/PCS.2018.8456249): the DOI record exists but misspells an author ("Murherjee") and the IEEE page could not be opened to correct it; the 2020 APSIPA journal paper by the same group is included instead.
- **Testolina et al., "Towards JPEG AIC part 3", SPIE 2022** (DOI 10.1117/12.2636687): the DOI record misspells an author ("Sneyer") and the SPIE page could not be opened; left out.
- **SPIE volume and paper numbers** for the three SPIE entries: not in the DOI records (which give only a sequence number as "pages"); left out of the entries.
- **Mozilla and Chrome evaluations of JPEG XL against AVIF**: the Chrome-side evaluation is the AVIF team's report (included). For Mozilla only the standards-position issue (https://github.com/mozilla/standards-positions/issues/522, opened 2021-05-07, closed) was found, which is not an evaluation; left out.
- **JPEG committee evaluation of JPEG XL against AVIF**: none found; the committee-side evaluations found (Akyazi and Ebrahimi 2019; the AIC-3 work) are included.
- **Peer-reviewed academic JPEG XL versus AVIF comparisons 2020–2026 beyond the AIC-3 line of work**: two searches returned only blogs and the sources above.
- **HTTP Archive Web Almanac 2025, Media chapter**: does not exist (404); the 2024 chapter is included.
- **Contents of Reports BT.2390 and BT.2408** (EETF, 203 cd/m2): only the ITU catalogue pages were opened, so the titles and editions are verified but the two technical statements are not.

## 3. Background statements checked against the sources

**Confirmed**

- *JPEG XL groups of 256×256 and DC groups of 2048×2048.* `sneyers2025jpegxl`: "In VarDCT mode, all groups have dimensions 256×256 … First the LF image is encoded, also in 256x256 groups (corresponding to 2048 × 2048 pixels, since this data corresponds to the 1:8 image)." This holds for the lossy (VarDCT) mode the paragraph describes; in Modular mode the group size is selectable (128, 256, 512 or 1024).
- *Lossless transcoding of existing JPEG files with bit-exact reconstruction.* https://jpeg.org/jpegxl/: "Existing JPEG files can be losslessly transcoded to JPEG XL, significantly reducing their size. These can be restored into the exact same JPEG file". `sneyers2025jpegxl`: "by about 20% while allowing byte-for-byte exact reconstruction of the original JPEG file"; the reconstruction data is the `jbrd` box of the file format (Part 2).
- *AV1 sample depth 8, 10 or 12 bits; Main: 4:2:0 at 8 and 10 bits; High adds 4:4:4; Professional adds 12 bits and 4:2:2.* `av1-spec`, Annex A.2: "The Main profile supports YUV 4:2:0 or monochrome bitstreams with bit depth equal to 8 or 10. The High profile further adds support for 4:4:4 bitstreams with the same bit depth constraints. Finally, the Professional profile extends support over the High profile to also bitstreams with bit depth equal to 12, and also adds support for the 4:2:2 video format." The paper only omits monochrome.
- *AV1 tile size limits force at least four tiles at 8192×4096* (Section "Very large images"). `av1-spec`, constants: "MAX_TILE_WIDTH 4096 … MAX_TILE_AREA 4096 * 2304". 8192·4096 / (4096·2304) = 3.56, so at least four tiles, and the width limit forces a boundary inside the 8192 columns.
- *A very large image can also be stored as a grid.* `avif-spec`: "A grid derived image item ('grid') as defined in [HEIF] may be used in an AVIF file" and "It is still possible to use the Advanced profile to create larger images using a grid derived image item."
- *ssimulacra2: about 90 is visually lossless, about 70 is high quality, 100 is identical.* `ssimulacra2-repo`: "70 = high quality. … Artifacts are perceptible, but not annoying"; "90 = visually lossless. Distortion not noticeable by an average observer in a flicker test at 1:1 from a normal viewing distance"; "100 = mathematically lossless". The README also ties 85 to "libjpeg-turbo 4:4:4 quality 90" and 90 to "libjpeg-turbo 4:4:4 quality 95", which agrees with the SDR column of the paper's Table of quality levels (86.3 and 90.0).
- *avifenc uses libaom's tune=iq by default; libaom documents it as guided by ssimulacra2 and subjective checks.* `libaom-tune` (aomcx.h): "'Image Quality' tuning mode. Increases image quality and consistency, guided by the SSIMULACRA 2 metric and subjective quality checks." libavif CHANGELOG: "Use AOM_TUNE_IQ by default when encoding still non-RGB color samples with libaom v3.13.0 or later."

**Confirmed with a qualification**

- *"It supports up to 32 bits per sample."* `sneyers2025jpegxl`: "in the current standard the bit depth is limited to 32-bit", but for integer samples "The maximum bit depth is 31 in this case" and "in principle up to 31-bit unsigned integer or 32-bit signed integer data can be stored losslessly"; 32 bits applies to floating point ("JPEG XL can losslessly represent 32-bit floating point data"). Saying "up to 32-bit floating-point samples" would be exact.
- *The butteraugli 3-norm "lies between the mean and the maximum".* `sneyers2025jpegxl` describes the norm as "a specialized '3-norm' (a mixture of L3, L6, and L12 norms)", so it is not a plain L3 norm of the error map.

**Contradicted or loosely worded**

- *"libaom's default mode is tuned towards ssimulacra2"* (end of "The metrics"; repeated in Threats to validity as "libaom's default still-image mode"). Two points. (a) tune=iq is not libaom's default; it is the default that libavif selects, and only for non-RGB (YUV) colour samples, per the libavif changelog sentence quoted above. (b) libaom reserves the stronger wording for a different mode: "A tuning mode that optimizes for maximum SSIMULACRA 2 scores" is `AOM_TUNE_SSIMULACRA2`, and its documentation adds that it "fine-tunes the encoder in ways that have been shown to not come with a corresponding positive impact on subjective quality in human evaluations." For tune=iq the wording is "guided by" (aomcx.h) and "developed by using the SSIMULACRA 2 metric for guidance and validated with subjective visual quality checks" (CHANGELOG, v3.12.0). The "home advantage" argument still stands, but the sentence should say "libavif's default tuning of libaom (tune=iq) was developed with ssimulacra2 as a guide".

**Left open**

- *Butteraugli maximum: "about 1.0 is the conventional threshold of a visible difference".* No opened source states this for the max-norm score in those words. The nearest: libjxl `encode.h` (v0.13.0) on the distance parameter, "0.0 = mathematically lossless … 1.0 = visually lossless. Recommended range: 0.5 .. 3.0"; the butteraugli README, "The scalar value can be compared to two reference values that divide the value space into three experience classes: 'great', 'acceptable' and 'not acceptable'", without giving the two values; libjxl `butteraugli.h`, "A diffvalue smaller than kButteraugliGood indicates that images can be observed as the same image", again without the number in the files read. The sentence needs either the libjxl citation with "distance 1.0" wording or the numeric constants looked up in the source.
- *Butteraugli maximum as an archival criterion.* Related caution from `cid22-dataset`: on CID22 the max-norm correlates less with subjective scores (SRCC 0.7738) than the 3-norm (0.8387) or ssimulacra2 (0.882); the butteraugli README says it was "mostly tuned … within a small range of quality, roughly corresponding to jpeg qualities 90 to 95".
- *"Both metrics come from the JPEG XL ecosystem."* Consistent with `cid22-dataset` ("Butteraugli, SSIMULACRA 1 and 2 are also part of libjxl"), though butteraugli (2016, Guetzli) predates JPEG XL per `sneyers2025jpegxl`.
- *Tile boundaries "at column 4096 and row 2048".* The specification fixes only the limits; where the encoder puts the boundaries is a libaom/libavif choice that no opened document states.
- *203-nit diffuse white (BT.2408) and the BT.2390 roll-off to 1000 nits.* Report contents were not opened (see section 2).
