# Codec benchmark checklist: what to measure when choosing an image codec

A codec comparison is only as useful as the questions it asks. This note lists 32
categories that matter when choosing an image codec for real use. For each it says why
it matters, how it can be measured, and how far this project covers it.

It is a checklist, not a scoring scheme. Different uses weigh the categories very
differently: a photo archive, a news site and a phone camera care about different things.

## Compression

### 1. Average density at a given quality

**Why:** the basic storage and bandwidth cost.
**How:**
- Bits per pixel needed to reach a fixed score on a perceptual metric, per image.
- The ratio between codecs, summarised as a geometric mean over a corpus with a confidence
  interval. Comparing at equal *quality*, not equal quality *setting*, matters: `-q 90`
  means different things in different encoders.

**Here:** yes. This is the main report, at quality 85–98, with q70–80 in
[low-quality.md](low-quality.md), and on 8-bit SDR images in [sdr.md](sdr.md).

### 2. Density across the whole quality range

**Why:** codec rankings change with quality. On this project's HDR corpus, AVIF and JPEG XL
tie at q70–85, while JPEG XL needs 24–64% fewer bits at q95–98. A single operating point
can mislead in either direction.
**How:** rate–distortion curves over the full range of interest, not one or two points.
**Here:** yes (main report, low-quality note).

### 3. Variability of quality at a fixed setting

**Why:** an operator picks one quality setting for millions of images. If the resulting
quality varies widely between images, either some images come out visibly bad or the
setting has to be raised for all of them.
**How:** for one nominal setting, the spread of metric scores over images (for example the
10th and 90th percentiles), and the bits spent.
**Here:** yes, in [checklist-results.md](checklist-results.md), for HDR and SDR.

### 4. Worst-case local error

**Why:** averaging metrics (3-norm, ssimulacra2) can hide one clearly damaged area, such as a
face, a logo or a line of text. For archiving, medical and professional use, one such area
makes the image unusable.
**How:** a max-norm metric (for example butteraugli max-norm): the bits needed to keep the
worst area below a threshold, and the lowest worst-case error the codec can reach.
**Here:** yes, in [archiving.md](archiving.md).

### 5. Worst-case images

**Why:** a geometric mean over a corpus hides the images where a codec fails. Users notice
the failures, not the average.
**How:**
- Per-image results.
- A corpus that deliberately includes hard content: smooth gradients, film grain and noise,
  text and line art, skin, saturated colours, dark scenes, high dynamic range.

**Here:** partly. Per-image tables exist for the HDR panoramas and the 50-image SDR corpus
([sdr.md](sdr.md), split into photos and text and graphics).

### 6. Highest reachable quality, and lossless

**Why:** some uses need visually lossless or exact storage: camera masters, editing
intermediates, archives. A codec may level off before reaching visually lossless quality,
because of its internal precision or its coding tools.
**How:**
- The best quality each setting reaches, as a ceiling per image.
- Lossless size, compared at equal precision.

**Here:** yes. The main report has ceiling tables, and [archiving.md](archiving.md) has
lossless sizes at 10, 12 and 16 bits.

### 7. Fixed overhead for small images

**Why:** container and header bytes matter for thumbnails, icons and sprites. A few hundred
bytes of fixed overhead is nothing for a photo but a large share of a 2 KB thumbnail, and
the [web survey](web-image-quality.md) shows how many served images are that small.
**How:** the size of the smallest valid file, the header and container bytes of typical
files, and density on images of 32–256 pixels.
**Here:** yes, in [checklist-results.md](checklist-results.md): minimal files and thumbnails at 64–256 px.

### 8. Agreement with human judgement

**Why:** every quality category above relies on metrics, and metrics can be wrong in
systematic ways, especially near visually lossless, on HDR content and for specific kinds of
artefact. Codecs are also tuned with metrics, which can bias a comparison towards one codec.
**How:**
- A subjective test with people for the decisions that matter, for example with the JPEG
  AIC-3 methods for the near-visually-lossless range.
- At least a spot check: show people the image pairs where the metrics disagree most.
- How much the conclusions change with the metric used.

**Here:** no viewing test. Two metrics are used, and conclusions are drawn only where they
agree.

## Speed and resources

### 9. Encoding speed, one thread

**Why:** the CPU cost of encoding a batch. Servers often run many single-threaded encodes in
parallel, so this is what they pay.
**How:** CPU time per megapixel at the preset that is actually used, on an idle machine.
**Here:** yes (main report, speed section).

### 10. Encoding speed, many threads

**Why:** the wall time for one large image in interactive use: export from an editor, a
camera, an upload preview.
**How:** wall time for a large image with all cores, and how it scales with threads.
**Here:** yes (16 threads, 8192×4096).

### 11. Decoding speed

**Why:** paid on every view, often on the weakest device. It decides page load time,
scrolling smoothness in galleries and battery use.
**How:**
- One thread and many threads, small and large images, with timings that include colour
  conversion to the display format.
- Ideally also on a mid-range phone, not only a desktop.

**Here:** yes for desktop; no phone measurements.

### 12. Peak memory, encode and decode

**Why:** phones, browsers with many images open, serverless limits, very large images.
**How:** peak resident memory for encode and decode, at typical and very large image sizes.
**Here:** yes. Encode memory is in the main report, and decode memory is in [checklist-results.md](checklist-results.md).

### 13. Speed against density

**Why:** every encoder offers presets. The useful ones lie on the efficiency frontier: no
other preset is both faster and smaller.
**How:** density against encode time for every preset, for each codec.
**Here:** yes, as fast, default and slow pairs.

### 14. Energy use and hardware support

**Why:** on phones and laptops, energy often matters more than raw speed. Hardware encoders
and decoders can change the picture completely, but only if they are actually used for
still images; hardware AV1 video decoders, for example, are rarely used for AVIF stills.
**How:** joules per decoded and encoded megapixel on representative devices, and which
hardware paths are available and used in practice.
**Here:** no.

## Robustness and behaviour

### 15. Large-image behaviour

**Why:**
- Panoramas, satellite and aerial imagery, print and medical images are large.
- Codecs split images into tiles or groups, which can create visible seams or global quality
  changes.
- Maximum dimensions differ between formats.

**How:** seam detection along tile boundaries, local quality inside a large encode compared
with the same region encoded alone, and format limits.
**Here:** yes (8192×4096 study in the main report).

### 16. Determinism

**Why:** identical output for identical input simplifies caching, deduplication and
reproducible builds, and makes bugs reproducible.
**How:** compare output bytes across thread counts, machines, CPU instruction sets and
library versions.
**Here:** yes, in [checklist-results.md](checklist-results.md): repeats, encoder and decoder thread counts, and two AV1 decoders.

### 17. Predictability of the quality setting

**Why:** if a setting gives a predictable quality, one encode is enough. If not, services
search for the right setting with several encodes per image, which multiplies the cost.
**How:** the spread of metric scores at a fixed setting (see 3), and how well the setting
predicts the score image by image.
**Here:** yes, in [checklist-results.md](checklist-results.md), as the margin cost of a fixed setting.

### 18. Hitting a target file size

**Why:** many services work to a byte budget per image (a CDN tier, an ad slot, a message
size limit) rather than to a quality. How accurately and cheaply a codec hits a given size,
without several trial encodes, is a different question from how predictable its quality
setting is.
**How:** the error between the requested and the actual size, and the number of encodes
needed, for a range of targets.
**Here:** yes, in [checklist-results.md](checklist-results.md), as encodes needed by bisection.

### 19. Generation loss

**Why:** images are often decoded, edited or resized, and re-encoded many times: social media
re-uploads, editing workflows, content moving between services. Some codecs degrade much
faster than others under repeated encoding.
**How:** the metric score after 1, 5, 10 and 50 decode–encode cycles at a fixed setting, with
and without small edits (crop, resize, colour change) between them.
**Here:** no.

### 20. Behaviour after resizing and cropping

**Why:** responsive images are usually resized from one master. Artefacts that are invisible
at full size can show up, or disappear, after resizing.
**How:** quality of resized and cropped versions relative to the same operations on the
original.
**Here:** no.

### 21. Robustness to damaged files

**Why:** interrupted downloads, storage errors and transmission errors produce truncated or
corrupted files. A decoder may show a partial image, report an error, or crash. This is
separate from deliberate attacks (see attack surface).
**How:** decode files truncated at many points and files with random bit errors; record
what is shown and whether the decoder fails cleanly.
**Here:** no.

### 22. Colour correctness across decoders

**Why:** an image should look the same in every browser, operating system viewer and editor.
This depends on correct handling of ICC profiles, CICP signalling, HDR tone mapping and gain
maps, and on decoders conforming to the specification. A codec that compresses well but
renders inconsistent colours fails in practice.
**How:** decode the same files with each relevant decoder and viewer; compare pixels and
displayed colours against a reference, for SDR, wide-gamut and HDR images.
**Here:** no.

## Features

### 23. Bit depth, HDR and wide gamut

**Why:** HDR displays are common, and HDR photography needs at least 10 bits. 8-bit
quantisation of PQ alone is visible.
**How:**
- Density and the best reachable quality at each bit depth, on HDR content, in absolute
  luminance.
- Support for PQ, HLG and gain maps.

**Here:** yes (8/10/12-bit grid, PQ content).

### 24. Chroma handling

**Why:** 4:2:0 halves colour resolution. It can cost quality on saturated edges, text and
graphics, and some formats or profiles only allow 4:2:0.
**How:** the same comparison with 4:4:4 and 4:2:0, and a look at colour edges.
**Here:** yes (4:2:0 grid).

### 25. Progressive and partial decoding

**Why:**
- Perceived speed on slow connections: a useful preview after the first 10–20% of the
  bytes.
- Responsive delivery from one file, where a smaller image is cut from the start of the
  file.

**How:** the metric score of the image decoded from the first N% of the file, and the
decoder support for doing so.
**Here:** no. The web survey records progressive JPEG and scan counts, but no codec
comparison was done.

### 26. Alpha, animation, layers and metadata

**Why:**
- Product photos on transparent backgrounds, stickers and animations.
- Archives need EXIF, XMP and ICC metadata kept intact.

**How:** density with alpha, animation efficiency, and round-trip preservation of metadata.
**Here:** no.

### 27. Lossless recompression of existing JPEGs

**Why:** the web and most photo archives hold billions of existing JPEGs. A codec that can
shrink them losslessly, with the original JPEG file recoverable bit for bit, gives a saving
without any quality cost. JPEG XL can do this; AVIF cannot.
**How:** size saving and decode speed on a large set of real-world JPEGs, and verification of
the bit-exact round trip.
**Here:** yes, without decode speed: [jpeg-recompression.md](jpeg-recompression.md), on 988 served and
24 camera-style JPEGs, with the AVIF re-encoding alternative measured against the originals.

## Implementation, security and ecosystem

### 28. Decoder support and maturity

**Why:** a codec that cannot be shown where the images are viewed does not help, however
well it compresses.
**How:** support in browsers, operating systems, image libraries and hardware decoders;
implementation maturity and licensing.
**Here:** no. This is out of scope by design, and the main report says so.

### 29. Implementation complexity

**Why:** it decides how hard the codec is to maintain, audit, port and optimise, and how many
people can work on it. It also drives decoder code size, which matters for WebAssembly,
browsers and embedded devices.
**How:**
- Lines of code in the reference encoder and decoder, counted separately.
- Number of dependencies.
- Decoder binary size, native and WebAssembly.
- Amount of SIMD- and platform-specific code, and build complexity.

A smaller codebase is not automatically better: some complexity buys compression or speed.
The question is what each part of the complexity buys. State the counting rules.
**Here:** partly, in [checklist-results.md](checklist-results.md): source lines and machine code. Dependencies and WebAssembly
size are not measured.

### 30. Specification complexity

**Why:** it decides whether independent implementations are realistic. That in turn decides
interoperability and long-term preservation, and whether decoders written from the
specification agree with each other.
**How:**
- Pages of normative text.
- Number of coding tools, modes, profiles, levels and optional features.
- Layers involved: AVIF, for example, is a container (HEIF/ISOBMFF), plus AV1, plus the MIAF
  and AVIF profiles. It inherits a video codec's full toolset, most of which still images do
  not use but a complete decoder must implement.
- Whether a conformance test suite exists, and how many independent decoders pass it.
- How many errata the specification has needed.

**Here:** no.

### 31. Attack surface

**Why:** image decoders run on untrusted input in every browser, messenger and operating
system thumbnailer. Image parsers have been the entry point of several real-world zero-click
exploits.
**How:**
- Number of parsers involved: container, codec bitstream, metadata, ICC, Exif, XMP.
- Features that open extra code paths: grids, tiles, layers, animation, gain maps, auxiliary
  images, alpha, transforms.
- Memory-safe implementations available (for example decoders written in Rust).
- Continuous fuzzing coverage (for example OSS-Fuzz).
- CVE history, per year and per thousand lines of code. CVE counts also reflect how much a
  codebase is examined, so interpret them with care.
- Whether decoding can be sandboxed or limited (dimension and memory limits).

**Here:** no.

### 32. Long-term preservation

**Why:** for archives the question is whether the file can still be read in 50 years.
**How:**
- An open, stable specification, ideally an international standard.
- More than one independent implementation.
- Royalty-free licensing.
- How often the format has changed in incompatible ways.
- Whether the decoder can be kept alive cheaply (see implementation and specification
  complexity).

**Here:** no; it complements [archiving.md](archiving.md).

## Priorities

For a typical deployment decision, these come first:

1. **Density across the quality range** (1–2): the main cost.
2. **Variability and predictability of quality** (3, 17): one setting is used for
   everything, and the spread decides how much quality margin is paid for.
3. **Worst-case behaviour** (4–5): one bad image is what users see and complain about.
4. **Decoding speed and memory** (11–12): paid on every view, on the weakest devices.
5. **Encoding cost at the chosen preset** (9, 13): paid once per image, but dominant for
   rarely viewed content.
6. **Attack surface** (31): for any decoder that sees untrusted input.
7. **Decoder support** (28): a hard constraint rather than a trade-off.

## Gaps in this project

These would be the most useful additions, each about the size of a side study:

- **Agreement with human judgement (8):** a viewing test of the decisions that matter.
- **Generation loss (19):** easy to add with the existing pipeline.
- **Progressive first-preview quality (25):** both formats support progressive
  decoding, and careful comparisons are rare.
- **Lossless JPEG recompression (27):** decisive for migrating existing photo archives.
- **Decode memory (12).**
- **Implementation and specification complexity, and attack surface (29–31):**
  measurable from the source code and the specifications, with stated counting rules.
- **An SDR corpus with hard content (5):** text, faces, graphics and noise, at
  typical web sizes.
