# What image quality do websites actually serve?

The main study asks which format to use at quality 85–98. This note looks at the other
side: the quality that 100 popular websites actually serve today, by format and image size.
It is a snapshot taken on one day from one location (Europe), with no login.

## Findings

Each site counts once: per-site medians and shares, then the median or mean over sites.

- **Formats.** On the 57 sites that could be measured, the average shares of a site's images
  are JPEG 30%, WebP 31%, AVIF 25% and PNG 14%.
  - 17 sites serve AVIF to a current Chrome. Among them are AliExpress (almost only AVIF),
    Alibaba, the Guardian (almost only AVIF), the Met Museum (almost only AVIF) and Amazon
    (a mix).
  - No site served JPEG XL; Chrome does not ask for it.
- **JPEG quality.**
  - **Overall:** the median site serves JPEGs at about quality 85. 23 of the 41 sites that
    serve JPEG have a median at or above 85, 16 at or above 90, and 10 at or below 75.
  - **Size:** the median over sites rises from about 82 for images up to 500 pixels wide to
    about 92 for images 2000 pixels and larger.
  - **Extremes:** some sites serve quality-100 thumbnails at 10–16 bits per pixel (Corriere
    della Sera, the University of Cape Town).
- **JPEG quality in ssimulacra2** (estimated two ways, see
  [What the served JPEGs score](#what-the-served-jpegs-score)):
  - **Median:** about 80, below the study's q85 tier (82.7).
  - **Quartiles:** about 73 and 87.
  - **By subsampling:** 4:2:0 files (median quality 80) score about 77, and 4:4:4 files
    (median quality 94) about 89.
- **WebP quality.** Most sites use `cwebp`'s default quality, 80 (the median over 34 sites
  is 80; the range is 55–100).
- **Bits per pixel fall with image size**, as expected:
  - **JPEG:** about 3 bits per pixel for thumbnails and about 1.5 for images 1000 pixels and
    larger.
  - **WebP and AVIF:** about 2 bits per pixel for thumbnails, falling to about 0.6 (WebP) and
    0.4 (AVIF) for the largest images.
- **AVIF as served is mostly 8-bit 4:2:0.**

  | | 8-bit | 10-bit | 4:2:0 | 4:4:4 | 4:2:2 |
  |---|---|---|---|---|---|
  | AVIF images | 858 | 89 | 612 | 250 | 85 |

  This is the configuration that the main study found unable to reach q85 on HDR PQ
  content. It is adequate for the SDR images these sites serve.
- **JPEG details.**
  - **Chroma subsampling:** 4:2:0 for 639 JPEGs, 4:4:4 for 347.
  - **Quantisation tables:** 75% of JPEGs use libjpeg's standard tables (scaled), so the
    quality estimate is exact for them.
  - **Progressive coding:** about a third of the JPEGs on the average site are progressive,
    and most of those use 10 scans (libjpeg's default progression).
- **Relation to the main study.** The main study covers quality 85–98. That range is about
  where the median site's JPEGs sit (85), and where its larger images go (around 90).
  Thumbnails and lower-quality sites sit below it; for those, see
  [low-quality.md](low-quality.md).

## What the served JPEGs score

A served image has no original, so its ssimulacra2 can only be estimated. Each JPEG was
matched against the libjpeg-turbo encodes of the 50-image [SDR corpus](sdr.md), using
the curves with the same chroma subsampling, in two independent ways
(`scripts/estimate_web_jpeg_ssim2.py`):

- **From quality:** the quality read from the file's quantisation tables, looked up on
  each corpus image's ssimulacra2-against-quality curve.
- **From bits per pixel:** the file size without EXIF, XMP, ICC profiles and comments,
  looked up on each corpus image's ssimulacra2-against-bpp curve.

The estimate for a file is the median over the 50 corpus images.

| | files | median quality | from quality | from bpp | site median, from quality | site median, from bpp |
|---|---|---|---|---|---|---|
| all JPEGs | 1020 | 85 | 79.9 | 82.3 | 79.9 | 80.9 |
| 4:2:0 | 653 | 80 | 76.7 | 77.8 | 79.9 | 78.7 |
| 4:4:4 | 358 | 94 | 89.3 | 89.3 | 91.4 | 88.5 |

**Agreement.** The two methods agree within 2.5 points over all files and within each
subsampling group. By image size they agree only at 500–999 px, the corpus's own size.

| longest side | from quality | from bpp |
|---|---|---|
| 32–199 px | 79.9 | 90.0 |
| 200–499 px | 79.9 | 82.8 |
| 500–999 px | 79.9 | 79.7 |
| 1000–1999 px | 79.9 | 71.2 |
| 2000 px and up | 84.9 | 68.2 |

Thumbnails have more detail per pixel, so they need more bits for the same quality, and
the bpp method overrates them. Large images have less detail per pixel, so it underrates
them. The quality-based estimate is the more reliable one by size.

**Single files.** For one file the two methods differ by about ±10 (p10 −9.9, p90 +11.1),
so only the medians are solid.

**Percentiles over files.** These are the estimates from quality; the bpp method gives
70.4 / 82.3 / 88.5.

| percentile | ssimulacra2 | libjpeg setting with that corpus median | how common on the web |
|---|---|---|---|
| 10th | 63 | | |
| 25th | 73 | q75 4:2:0 | the most common setting (107 files) |
| median | 80 | q85 4:2:0 | 72 files |
| 75th | 87 | q95 4:2:0, or q92 4:4:4 | q94, 4:2:0 or 4:4:4: 61 files |
| 90th | 93 | | |

**Relation to the study's tiers.**
- The median web JPEG (about 80) sits below the study's q85 tier (82.7).
- The 75th percentile (about 87) sits between the q90 and q95 tiers.
- Roughly the top third of served JPEGs falls inside the 85–98 range the study covers.

**What the levels look like.** Each sheet below shows a 192×192 region, enlarged 2×: the
original, then q75 / q85 / q95 at 4:2:0, then q92 at 4:4:4
(`scripts/show_web_jpeg_quality.py`). The region is the part of each image that the
median setting changes most, so it shows the defects more than a random area would.

![kodim04 at the web's quality percentiles](img/web-jpeg-quality/kodim04.png)
![kodim23 at the web's quality percentiles](img/web-jpeg-quality/kodim23.png)
![ic_cathedral at the web's quality percentiles](img/web-jpeg-quality/ic_cathedral.png)
![syn_photo_caption at the web's quality percentiles](img/web-jpeg-quality/syn_photo_caption.png)

## Method

- **Sites:** 100 sites in `web/sites.json`, chosen to cover e-commerce, news, social media,
  education, culture (museums, magazines) and government/travel, on six continents.
- **Pages:** for each site, the home page and up to two internal pages linked from it,
  picked at random among long same-site links (xoshiro256**, fixed seed). The pages are
  rendered in headless Chrome so that images added by scripts are seen too.
- **Images:** all image URLs the rendered pages refer to:
  - `img` `src` and `srcset`, and `picture` sources
  - common lazy-loading attributes (`data-src`, `data-srcset`)
  - `og:image`

  From each `srcset`, the smallest, middle and largest candidates are taken, so the sizes a
  site prepares for different screens are all represented. At most 40 images per page and 90
  per site are fetched, each once.
- **Fetching:**
  - **Request:** sent with Chrome's image `Accept` header (`image/avif,image/webp,…`), so a
    site that negotiates the format serves what a current Chrome gets. Chrome does not
    advertise JPEG XL, so no site was asked for it.
  - **Politeness:** one request at a time with a pause between them, robots.txt honoured for
    pages and images, and cookies cleared between sites.
  - **Storage:** files are measured and deleted; only the measurements are kept
    (`results/web_images.jsonl`).
- **What is recorded per image:** file name, URL, format, width and height, bytes, bits
  per pixel, progressive or not, and for JPEG the number of scans and the chroma
  subsampling.
- **Quality without an original.** There is no reference image, so butteraugli and
  ssimulacra2 cannot be used. Instead the encoder setting is read from the file:
  - **JPEG:** the libjpeg (IJG) quality whose luminance quantisation table has the same
    geometric-mean step size as the file's. For files made with libjpeg's standard tables
    this is exactly the `-quality` used. Other encoders (mozjpeg, jpegli, camera and
    CDN-specific tables) scale their tables differently, and the result is then the
    libjpeg quality with the same average quantiser strength. For example, Amazon's URLs
    ask for `QL80` and the estimate is 76.
  - **WebP (lossy):** the VP8 base quantiser index, converted to the `cwebp -q` that
    produces it. The table is in `web/webp_q_calibration.json`; it is the same on every test
    image.
  - **AVIF:** bit depth and chroma format only. The AV1 quantiser is not parsed.
- Images smaller than 32 pixels on either side (tracking pixels, icons) are left out.

Code: `scripts/web_survey.py` (collection), `scripts/web_analyze.py` (tables and charts).

## Coverage

43 of the 100 sites gave no measurable images:
- **robots.txt disallows the page** (respected): Facebook, Pinterest, Reddit, Flickr,
  Weibo, El Universal.
- **The images are disallowed** for crawlers by the image server's robots.txt: Instagram.
- **No page within four minutes, twice** (probably bot protection that never answers):
  Zalando, The Washington Post, Trendyol, noon, News24, CBC, IIT Bombay.
- **A challenge page or an access-denied page** instead of the site, which is how sites
  treat a browser that says it is headless:
  - e-commerce: eBay, Etsy, ASOS, H&M, Zara, Coupang, Magazine Luiza, Mercado Libre,
    Allegro, bol, Catch, Jumia, Takealot
  - news: The New York Times, El País, Al-Ahram, Nation Africa
  - other: Unsplash, Tripadvisor, and the University of Oxford, Jornal da USP and UNAM
  - museums: MoMA, the British Museum, the Prado, the National Palace Museum, the Art
    Institute of Chicago, the National Museum of Australia, the Museo Nacional de Bellas
    Artes

  No attempt was made to get around these checks. Of the six sites named in the request,
  Amazon and Alibaba were measured; Zalando, Facebook, Instagram and The Washington Post
  were not.

The measured sample therefore leans towards sites that do not block automated browsers:
news and reference sites more than large retailers and social networks.

<!-- BEGIN coverage -->
- Sites: 100; sites with at least one measured image: 57.
- Image URLs requested: 3721; HTTP status: 200 3489, robots 168, error: SSLError 28, 404 12, 403 6, 204 6.
- Measured raster images (at least 32 px on each side, one copy per URL and site): 3356.
<!-- END coverage -->

## Quality against image size

![Estimated JPEG quality against image size](img/web-jpeg-quality-vs-size.svg)

![Bits per pixel against image size](img/web-bpp-vs-size.svg)

<!-- BEGIN by-size -->
| longest side | sites | images | JPEG | WebP | AVIF | PNG | GIF | JPEG quality | sites with median JPEG ≥ q85 | WebP quality | bits/pixel (JPEG / WebP / AVIF) | progressive JPEG |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 32–199 px | 43 | 668 | 20% | 33% | 26% | 21% | 0% | 82 | 9 of 19 | 80 | 3.25 / 1.95 / 1.83 | 35% |
| 200–499 px | 55 | 1041 | 25% | 29% | 27% | 19% | 0% | 82 | 12 of 27 | 80 | 1.93 / 1.27 / 0.96 | 35% |
| 500–999 px | 53 | 835 | 33% | 31% | 25% | 11% | 0% | 85 | 17 of 31 | 80 | 1.75 / 0.99 / 0.64 | 35% |
| 1000–1999 px | 51 | 588 | 36% | 30% | 25% | 7% | 0% | 87 | 21 of 33 | 81 | 1.41 / 0.84 / 0.42 | 23% |
| 2000 px and up | 37 | 224 | 44% | 35% | 16% | 5% | 0% | 92 | 14 of 19 | 80 | 1.53 / 0.57 / 0.44 | 17% |
<!-- END by-size -->

![Formats by image size](img/web-formats-by-size.svg)

## By kind of site

![Formats by category](img/web-formats-by-category.svg)

<!-- BEGIN by-category -->
| category | sites | images | JPEG | WebP | AVIF | PNG | GIF | JPEG quality | sites with median JPEG ≥ q85 | WebP quality | bits/pixel (JPEG / WebP / AVIF) | progressive JPEG |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e-commerce | 11 | 701 | 16% | 30% | 45% | 9% | 0% | 76 | 2 of 5 | 75 | 1.16 / 0.98 / 0.90 | 44% |
| news | 20 | 1319 | 25% | 35% | 29% | 11% | 0% | 85 | 10 of 15 | 83 | 1.93 / 1.14 / 0.73 | 28% |
| social | 2 | 86 | 37% | 50% | 0% | 10% | 2% | 70 | 0 of 1 | 100 | 3.20 / 0.36 / – | 79% |
| education | 11 | 524 | 54% | 25% | 0% | 21% | 0% | 92 | 6 of 9 | 80 | 2.85 / 1.06 / – | 18% |
| culture | 8 | 433 | 21% | 32% | 36% | 11% | 0% | 85 | 4 of 7 | 80 | 1.50 / 1.12 / 0.87 | 14% |
| government & travel | 5 | 293 | 35% | 20% | 17% | 28% | 0% | 75 | 1 of 4 | 80 | 1.66 / 2.10 / 0.91 | 30% |
<!-- END by-category -->

## By continent

<!-- BEGIN by-continent -->
| continent | sites | images | JPEG | WebP | AVIF | PNG | GIF | JPEG quality | sites with median JPEG ≥ q85 | WebP quality | bits/pixel (JPEG / WebP / AVIF) | progressive JPEG |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Africa | 4 | 142 | 24% | 34% | 0% | 41% | 0% | 90 | 2 of 3 | 80 | 5.50 / 1.06 / – | 24% |
| Asia | 16 | 796 | 30% | 28% | 21% | 21% | 0% | 88 | 8 of 10 | 80 | 2.24 / 1.04 / 0.68 | 15% |
| Europe | 19 | 1196 | 25% | 35% | 29% | 10% | 0% | 80 | 4 of 12 | 82 | 1.43 / 1.15 / 0.80 | 35% |
| North America | 11 | 692 | 30% | 30% | 34% | 6% | 0% | 80 | 4 of 9 | 80 | 1.96 / 1.26 / 0.91 | 32% |
| Oceania | 3 | 231 | 34% | 1% | 61% | 3% | 0% | 85 | 2 of 3 | 88 | 2.28 / 1.24 / 1.44 | 34% |
| South America | 4 | 299 | 49% | 45% | 0% | 6% | 0% | 91 | 3 of 4 | 76 | 2.12 / 1.23 / – | 20% |
<!-- END by-continent -->

## Progressive JPEG

<!-- BEGIN scans -->
| scans in a progressive JPEG | images | share of progressive JPEGs |
|---|---|---|
| 4 | 2 | 1% |
| 5 | 1 | 0% |
| 6 | 9 | 4% |
| 7 | 23 | 10% |
| 8 | 1 | 0% |
| 9 | 38 | 17% |
| 10 | 148 | 65% |
| 11 | 3 | 1% |
| 14 | 1 | 0% |
<!-- END scans -->

## Per site

<!-- BEGIN sites -->
| site | category | country | images | formats | JPEG quality, median | bits/pixel, median | largest image (px) |
|---|---|---|---|---|---|---|---|
| zalando.de | e-commerce | Germany | 0 | – | – | – | – |
| amazon.com | e-commerce | USA | 85 | jpeg 42, avif 26, webp 12, png 5 | 76 | 1.15 | 855×1368 |
| alibaba.com | e-commerce | China | 41 | avif 36, webp 4, png 1 | – | 0.71 | 2508×627 |
| aliexpress.com | e-commerce | China | 75 | avif 73, gif 1, png 1 | – | 0.43 | 2068×3075 |
| ebay.com | e-commerce | USA | 0 | – | – | – | – |
| etsy.com | e-commerce | USA | 0 | – | – | – | – |
| ikea.com | e-commerce | Sweden | 89 | avif 89 | – | 0.90 | 1600×2133 |
| rakuten.co.jp | e-commerce | Japan | 15 | png 8, webp 7 | – | 11.90 | 524×930 |
| mercadolibre.com.mx | e-commerce | Mexico | 0 | – | – | – | – |
| flipkart.com | e-commerce | India | 88 | webp 88 | – | 0.65 | 1577×2380 |
| jumia.com.ng | e-commerce | Nigeria | 0 | – | – | – | – |
| takealot.com | e-commerce | South Africa | 0 | – | – | – | – |
| otto.de | e-commerce | Germany | 39 | avif 24, jpeg 13, webp 2 | 60 | 0.92 | 1600×600 |
| asos.com | e-commerce | UK | 0 | – | – | – | – |
| www2.hm.com | e-commerce | Sweden | 0 | – | – | – | – |
| zara.com | e-commerce | Spain | 0 | – | – | – | – |
| bol.com | e-commerce | Netherlands | 0 | – | – | – | – |
| allegro.pl | e-commerce | Poland | 0 | – | – | – | – |
| trendyol.com | e-commerce | Turkey | 0 | – | – | – | – |
| noon.com | e-commerce | UAE | 0 | – | – | – | – |
| walmart.com | e-commerce | USA | 23 | avif 14, webp 8, png 1 | – | 0.35 | 444×591 |
| coupang.com | e-commerce | South Korea | 0 | – | – | – | – |
| magazineluiza.com.br | e-commerce | Brazil | 0 | – | – | – | – |
| falabella.com | e-commerce | Chile | 90 | webp 83, png 4, jpeg 3 | 100 | 0.57 | 960×1236 |
| catch.com.au | e-commerce | Australia | 0 | – | – | – | – |
| apple.com | e-commerce | USA | 79 | jpeg 51, webp 18, png 10 | 93 | 1.84 | 6016×1384 |
| samsung.com | e-commerce | South Korea | 77 | avif 40, jpeg 20, png 12, webp 5 | 76 | 2.24 | 3840×1620 |
| facebook.com | social | USA | 0 | – | – | – | – |
| instagram.com | social | USA | 0 | – | – | – | – |
| pinterest.com | social | USA | 0 | – | – | – | – |
| reddit.com | social | USA | 0 | – | – | – | – |
| flickr.com | social | USA | 0 | – | – | – | – |
| unsplash.com | social | Canada | 0 | – | – | – | – |
| vk.com | social | Russia | 3 | webp 3 | – | 0.36 | 480×480 |
| deviantart.com | social | USA | 83 | jpeg 62, png 17, gif 4 | 70 | 4.06 | 2492×1246 |
| weibo.com | social | China | 0 | – | – | – | – |
| washingtonpost.com | news | USA | 0 | – | – | – | – |
| nytimes.com | news | USA | 0 | – | – | – | – |
| theguardian.com | news | UK | 88 | avif 85, webp 3 | – | 0.76 | 1400×1120 |
| bbc.com | news | UK | 88 | webp 80, png 7, jpeg 1 | 83 | 1.27 | 2560×1440 |
| spiegel.de | news | Germany | 80 | webp 47, jpeg 27, png 6 | 80 | 1.35 | 1920×1080 |
| lemonde.fr | news | France | 41 | avif 40, png 1 | – | 0.53 | 2301×2301 |
| elpais.com | news | Spain | 0 | – | – | – | – |
| corriere.it | news | Italy | 68 | jpeg 59, png 9 | 100 | 7.58 | 2100×1181 |
| asahi.com | news | Japan | 63 | jpeg 60, webp 2, png 1 | 85 | 3.19 | 1020×817 |
| scmp.com | news | Hong Kong | 38 | webp 36, jpeg 2 | 90 | 0.95 | 4095×3068 |
| timesofindia.indiatimes.com | news | India | 57 | avif 53, webp 3, png 1 | – | 0.68 | 4032×2688 |
| aljazeera.com | news | Qatar | 64 | webp 61, jpeg 3 | 85 | 1.25 | 1620×1080 |
| www1.folha.uol.com.br | news | Brazil | 55 | jpeg 53, png 1, gif 1 | 70 | 1.69 | 2400×1600 |
| clarin.com | news | Argentina | 81 | jpeg 73, png 8 | 90 | 2.66 | 2000×1500 |
| eluniversal.com.mx | news | Mexico | 0 | – | – | – | – |
| news24.com | news | South Africa | 0 | – | – | – | – |
| nation.africa | news | Kenya | 0 | – | – | – | – |
| abc.net.au | news | Australia | 77 | avif 74, jpeg 2, webp 1 | 90 | 1.40 | 862×1149 |
| nzherald.co.nz | news | New Zealand | 67 | avif 59, png 3, jpeg 3, webp 2 | 85 | 1.51 | 1440×810 |
| cbc.ca | news | Canada | 0 | – | – | – | – |
| yle.fi | news | Finland | 79 | avif 79 | – | 0.46 | 1920×1920 |
| nos.nl | news | Netherlands | 86 | webp 76, jpeg 10 | 80 | 1.78 | 3840×2160 |
| straitstimes.com | news | Singapore | 89 | webp 75, jpeg 11, png 3 | 85 | 1.20 | 1140×1140 |
| kompas.com | news | Indonesia | 40 | png 22, jpeg 18 | 80 | 1.93 | 8000×4500 |
| dawn.com | news | Pakistan | 1 | png 1 | – | 1.46 | 96×96 |
| premiumtimesng.com | news | Nigeria | 84 | webp 76, png 4, jpeg 3, gif 1 | 90 | 1.49 | 3840×3840 |
| ahram.org.eg | news | Egypt | 0 | – | – | – | – |
| eltiempo.com | news | Colombia | 73 | webp 64, png 5, jpeg 4 | 92 | 2.00 | 1200×675 |
| mit.edu | education | USA | 21 | jpeg 21 | 99 | 5.36 | 5786×3172 |
| ox.ac.uk | education | UK | 0 | – | – | – | – |
| ethz.ch | education | Switzerland | 79 | jpeg 74, png 5 | 50 | 0.62 | 3000×1687 |
| u-tokyo.ac.jp | education | Japan | 49 | jpeg 27, png 20, gif 2 | 99 | 3.88 | 4000×2667 |
| tsinghua.edu.cn | education | China | 22 | jpeg 17, png 5 | 92 | 2.83 | 2331×1433 |
| nus.edu.sg | education | Singapore | 45 | jpeg 37, png 8 | 97 | 2.76 | 2000×1875 |
| uct.ac.za | education | South Africa | 31 | jpeg 22, webp 6, png 3 | 99 | 42.59 | 1920×1080 |
| uonbi.ac.ke | education | Kenya | 1 | png 1 | – | 2.31 | 342×32 |
| jornal.usp.br | education | Brazil | 0 | – | – | – | – |
| unam.mx | education | Mexico | 0 | – | – | – | – |
| sydney.edu.au | education | Australia | 87 | jpeg 83, png 4 | 55 | 1.05 | 18133×8694 |
| iitb.ac.in | education | India | 0 | – | – | – | – |
| helsinki.fi | education | Finland | 77 | webp 67, jpeg 7, png 3 | 75 | 1.06 | 2400×1500 |
| khanacademy.org | education | USA | 28 | webp 25, png 3 | – | 0.73 | 2880×734 |
| en.wikipedia.org | education | USA | 84 | webp 64, png 10, jpeg 10 | 87 | 4.06 | 1920×1282 |
| metmuseum.org | culture | USA | 57 | avif 56, jpeg 1 | 80 | 0.89 | 3840×5120 |
| louvre.fr | culture | France | 84 | webp 74, jpeg 7, png 3 | 87 | 0.67 | 6000×4000 |
| britishmuseum.org | culture | UK | 0 | – | – | – | – |
| rijksmuseum.nl | culture | Netherlands | 58 | webp 31, jpeg 21, png 6 | 85 | 1.36 | 1920×1080 |
| moma.org | culture | USA | 0 | – | – | – | – |
| museodelprado.es | culture | Spain | 0 | – | – | – | – |
| uffizi.it | culture | Italy | 61 | avif 59, webp 2 | – | 0.84 | 1365×2048 |
| npm.gov.tw | culture | Taiwan | 0 | – | – | – | – |
| tnm.jp | culture | Japan | 32 | jpeg 26, png 6 | 99 | 7.82 | 2400×1600 |
| artic.edu | culture | USA | 0 | – | – | – | – |
| europeana.eu | culture | EU | 38 | webp 33, jpeg 5 | 75 | 1.25 | 2791×2046 |
| zeitzmocaa.museum | culture | South Africa | 26 | png 13, webp 7, jpeg 6 | 82 | 1.38 | 2560×2048 |
| nationalgeographic.com | culture | USA | 77 | avif 74, png 2, jpeg 1 | 99 | 1.53 | 2520×3748 |
| nma.gov.au | culture | Australia | 0 | – | – | – | – |
| mnba.gob.ar | culture | Argentina | 0 | – | – | – | – |
| gov.uk | government | UK | 5 | png 5 | – | 0.41 | 1200×630 |
| nasa.gov | government | USA | 76 | webp 65, jpeg 10, png 1 | 75 | 1.39 | 8000×4501 |
| who.int | government | International | 48 | jpeg 35, png 13 | 94 | 2.04 | 1920×1440 |
| booking.com | travel | Netherlands | 85 | jpeg 69, png 9, webp 7 | 75 | 1.71 | 1200×630 |
| airbnb.com | travel | USA | 79 | avif 66, jpeg 7, webp 6 | 72 | 1.01 | 1440×1847 |
| tripadvisor.com | travel | USA | 0 | – | – | – | – |
<!-- END sites -->
