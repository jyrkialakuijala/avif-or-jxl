# Worst-case error at partition boundaries in very large images

Both formats divide a large image into independently organised parts:
- **JPEG XL** codes it in groups of 256×256 pixels, and its low-frequency data in DC groups of
  2048×2048.
- **AVIF** splits a frame into AV1 tiles. At 8192×4096 the format's limits on tile size force at
  least four tiles, with boundaries at column 4096 and row 2048. With `--autotiling`, libavif
  picks more tiles to suit the thread count. An AVIF grid (`-g 4x2`) codes 2048×2048 cells as
  separate images.

The main report's seam test compares the *average* error across these boundaries with the
average across ordinary block edges. That would miss an encoder that hides a boundary by
smoothing it: the boundary would look clean on average while losing detail in a few places
along it. This note looks for that case, using the *largest* butteraugli error near each
boundary.

## Summary

- **No partition boundary in either format shows extra worst-case error.**
  - **Chance level:** a boundary is the worst of its local group of block edges about as often
    as chance predicts.
  - **Ratio to nearby edges:** the boundary's largest error is the same as theirs (median ratio
    0.97–1.00). The two exceptions are the middle row (JPEG XL 1.05, AVIF grid 0.93), which
    the control below traces to the content.
  - **Settings and boundaries:** this holds at all four quality tiers, for JPEG XL's groups and
    DC groups, for AVIF's default and automatic tiles, and for the AVIF grid.
- **JPEG XL has no visible local defects at its boundaries.** A local defect here means a
  boundary piece with a visible error (butteraugli above 1.0) that is more than twice as large
  as at any nearby edge.
- **AVIF's local defects are not tiling defects.** AVIF has a few such pieces, about 0.04–0.2
  per 1,000, against 0.02–0.08 at ordinary edges.
  - **What they show:** AV1 smoothing away faint detail, such as stains on a wall or a small
    cloud.
  - **Why tiling is not the cause:** the worst sky piece fails the same way in the default,
    automatically tiled and grid encodes, whose boundaries lie in different places.
- **The middle row is not a seam either.** Rows at 2048 are a JPEG XL DC-group boundary and an
  AVIF tile boundary, and also the horizon of these panoramas.
  - **What looked suspicious:** in both formats the error there differed from that of nearby
    rows by up to ±30%, depending on the image.
  - **The control:** shifting the image by 1,024 pixels moves the boundary away from the
    horizon. The middle row's values stay the same within 0.04 for every image and setting, so
    the horizon content causes them, not the boundary.
- **This test does not replace the average-based one.** It misses the AVIF grid's seams, which
  the main report's test finds. Those seams are small brightness steps in smooth sky, too small
  to change the largest local error. The two tests answer different questions:
  - **The average test:** is there a faint line?
  - **This test:** is detail destroyed anywhere along the boundary?

## Method

The input is the 72 decoded 8192×4096 images from the main report's large-image study:
- six HDR panoramas
- JPEG XL e7 and AVIF s6 at the 85, 90, 95 and 98 tiers
- AVIF `--autotiling` and the 4×2 grid at the 90 and 98 tiers

For each of them (`scripts/run_seam_max.py`):

1. **Distortion map:** butteraugli's per-pixel distortion map against the original, in
   absolute luminance, as in the main study.
2. **Pieces:** every column and row at a multiple of 64 pixels is cut into 64-pixel pieces.
   For each piece, the largest distortion within 4 pixels of the line is recorded. Multiples of
   64 are block edges for both codecs, so they form the comparison set.
3. **Comparison:** for boundaries every P pixels, each boundary piece is compared with the same
   piece of the nearby lines that are not multiples of P (the 64-aligned lines within 256
   pixels). The statistics are:
   - how often the boundary has the largest error of its group (chance: one in the number of
     lines in the group)
   - the boundary's largest error divided by the median of the nearby lines'
   - how often a boundary piece is a *visible local defect*. The same rule applied to every
     64-aligned line gives the rate at ordinary edges.

The control run (`scripts/run_seam_shift.py`) encodes each image again at the same setting,
circularly shifted by 1,024 pixels in both directions, and shifts the distortion map back.
- **Lines at multiples of 2048** lie on a large-partition boundary in the original encode and
  off it in the shifted one.
- **Lines at 1024 plus a multiple of 2048** go the other way.
- **The comparison:** the same content line is compared on and off a boundary, which separates
  boundary effects from content.

The control was run for JPEG XL e7 and AVIF s6 at all four tiers, single-threaded. Tables:
`scripts/analyze_seam_max.py`; raw piece maxima: `results/seam_max/`.

## Boundaries against nearby block edges

All tiers together. Period 256 is JPEG XL's group size, 2048 its DC-group size, and 2048
(rows) and 4096 (columns) are AVIF's default tile boundaries. At period 2048 the rows are a
single line per image, the middle row, where the horizon lies; its deviations (JPEG XL 18% and
1.05, the AVIF grid 6.6% and 0.93) come from that content, as the next table shows. Chance is lower at period 256
because fewer nearby lines are not multiples of 256.

<!-- BEGIN boundaries -->
| setting | boundary lines | period | boundary is the worst of its group (chance) | boundary ÷ nearby edges, median (99th pct) | visible local defects per 1000 pieces: boundary (any edge) |
|---|---|---|---|---|---|
| JPEG XL e7 | columns | 256 | 14.2% (14.3%) | 1.00 (1.42) | 0.00 (0.02) |
| JPEG XL e7 | columns | 2048 | 11.5% (11.1%) | 1.00 (1.41) | 0.00 (0.02) |
| JPEG XL e7 | columns | 4096 | 10.2% (11.1%) | 1.00 (1.36) | 0.00 (0.02) |
| JPEG XL e7 | rows | 256 | 13.2% (14.3%) | 1.00 (1.45) | 0.00 (0.02) |
| JPEG XL e7 | rows | 2048 | 18.3% (11.1%) | 1.05 (1.61) | 0.00 (0.02) |
| AVIF s6 | columns | 256 | 13.8% (14.3%) | 1.00 (1.49) | 0.06 (0.03) |
| AVIF s6 | columns | 2048 | 9.9% (11.1%) | 0.99 (1.46) | 0.00 (0.03) |
| AVIF s6 | columns | 4096 | 10.0% (11.1%) | 0.99 (1.42) | 0.00 (0.03) |
| AVIF s6 | rows | 256 | 12.5% (14.3%) | 1.00 (1.53) | 0.07 (0.03) |
| AVIF s6 | rows | 2048 | 9.7% (11.1%) | 0.97 (1.67) | 0.00 (0.03) |
| AVIF s6, --autotiling | columns | 256 | 13.7% (14.3%) | 1.00 (1.52) | 0.04 (0.02) |
| AVIF s6, --autotiling | columns | 2048 | 9.8% (11.1%) | 0.99 (1.48) | 0.00 (0.02) |
| AVIF s6, --autotiling | columns | 4096 | 8.7% (11.1%) | 0.99 (1.49) | 0.00 (0.02) |
| AVIF s6, --autotiling | rows | 256 | 12.8% (14.3%) | 1.00 (1.55) | 0.13 (0.04) |
| AVIF s6, --autotiling | rows | 2048 | 10.2% (11.1%) | 0.98 (1.74) | 0.00 (0.04) |
| AVIF s6, 4×2 grid | columns | 256 | 13.7% (14.3%) | 1.00 (1.52) | 0.21 (0.07) |
| AVIF s6, 4×2 grid | columns | 2048 | 9.2% (11.1%) | 0.98 (1.43) | 0.00 (0.07) |
| AVIF s6, 4×2 grid | columns | 4096 | 9.6% (11.1%) | 0.98 (1.47) | 0.00 (0.07) |
| AVIF s6, 4×2 grid | rows | 256 | 12.4% (14.3%) | 1.00 (1.52) | 0.13 (0.08) |
| AVIF s6, 4×2 grid | rows | 2048 | 6.6% (11.1%) | 0.93 (1.62) | 0.00 (0.08) |
<!-- END boundaries -->

## Same content, on and off a boundary

Lines whose status the 1,024-pixel shift changes: columns 1024–6144 and rows 1024 and 2048,
in both the original and the shifted encode. A ratio of 1.00 means the error near the line
does not depend on whether a boundary is there.

<!-- BEGIN shift -->
| setting | content lines × encodes | line is the worst of its group: on boundary / off | local ratio, on ÷ off (geometric mean, range over encodes) | largest error on / off |
|---|---|---|---|---|
| AVIF s6 | 192 | 10.3% / 10.2% | 1.00 (0.96–1.03) | 4.26 / 4.26 |
| JPEG XL e7 | 192 | 12.3% / 11.1% | 1.01 (0.97–1.05) | 3.28 / 3.30 |
<!-- END shift -->

## The largest local defects

The largest local defects were all in AVIF. Each pair below shows the original on the left and
the decoded AVIF on the right, tone-mapped to SDR, 192×192 pixels.

![Faint stains on a wall, AVIF s6 at the 85 tier: the stains are gone](img/seam-max/brown_photostudio_02__avif-s6__q85_x256_2496.png)

*A wall, AVIF s6, 85 tier: the faint stains are smoothed away (largest error 4.1, nearby edges
1.8). The line is a 128-pixel superblock edge, not a tile boundary.*

![A small cloud, AVIF s6 at the 90 tier: smoothed](img/seam-max/kloppenheim_06_puresky__avif-s6__q90_y1536_2176.png)

*A small cloud, AVIF s6, 90 tier: its texture is smoothed (2.9 against 1.3). The default,
`--autotiling` and grid encodes, which put their tile boundaries in different places, all fail
the same way here.*

## Caveats

- **Six images,** all equirectangular panoramas with the horizon on the middle row. The shift
  control handles that coincidence for the large partitions.
- **4-pixel band:** a defect that spreads further from the boundary than the 4-pixel band is
  compared against nearby lines that it also affects, and would be underestimated.
- **The tiers' settings** come from the 2048×1024 corpus, as in the main study.
