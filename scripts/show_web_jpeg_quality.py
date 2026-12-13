#!/usr/bin/env python3
"""Show what the 25th, 50th and 75th percentile web JPEG looks like.

scripts/estimate_web_jpeg_ssim2.py puts the served JPEGs at about ssimulacra2 73 (25th
percentile), 80 (median) and 87 (75th percentile). On the SDR corpus, libjpeg-turbo with
4:2:0 chroma subsampling reaches those medians at quality 75, 85 and 95; quality 75 and 85
are also the first and fifth most common settings found on the web. Quality 92 at 4:4:4
(about 87.6) is shown as the other way sites reach the 75th percentile.

For a few corpus images this encodes each setting (cjpeg -optimize, as in run_sdr.py),
picks the 192x192 region where the median-quality encode changes the image most (the
largest mean absolute difference), and writes a sheet with that region enlarged 2x
(nearest neighbour): original, then the settings left to right. The region is the worst
area of each image, so it shows the artefacts more than a random area would.

Output: docs/img/web-jpeg-quality/<image>.png and results/web_jpeg_quality_sheet.json.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import tools  # noqa: E402

IMAGES = ["kodim04", "kodim23", "kodim08", "ic_cathedral", "syn_photo_caption", "syn_gradient_sky"]
SETTINGS = [("q75 4:2:0", "25th percentile", 75, "2x2"), ("q85 4:2:0", "median", 85, "2x2"),
            ("q95 4:2:0", "75th percentile", 95, "2x2"), ("q92 4:4:4", "75th pct., 4:4:4", 92, "1x1")]
CROP, ZOOM, PAD, HEAD = 192, 2, 8, 46
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def encode(png, q, sample, d):
    ppm, jpg = d / "in.ppm", d / f"q{q}_{sample}.jpg"
    Image.open(png).convert("RGB").save(ppm)
    subprocess.run(["cjpeg", "-quality", str(q), "-sample", sample, "-optimize", "-outfile", str(jpg), str(ppm)],
                   check=True)
    return jpg


def worst_window(a, b):
    diff = np.abs(a.astype(np.float64) - b.astype(np.float64)).mean(axis=2)
    ii = np.pad(diff, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s = ii[CROP:, CROP:] - ii[:-CROP, CROP:] - ii[CROP:, :-CROP] + ii[:-CROP, :-CROP]
    y, x = np.unravel_index(np.argmax(s[::16, ::16]), s[::16, ::16].shape)
    return int(y * 16), int(x * 16)


def main():
    out_dir = ROOT / "docs/img/web-jpeg-quality"
    out_dir.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(FONT, 15)
    meta = {}
    for name in IMAGES:
        png = ROOT / "corpus/sdr-photo" / f"{name}.png"
        orig = np.asarray(Image.open(png).convert("RGB"))
        with tempfile.TemporaryDirectory(dir=ROOT / "work") as td:
            d = Path(td)
            decoded, info = [], []
            for label, pct, q, sample in SETTINGS:
                jpg = encode(png, q, sample, d)
                dec = np.asarray(Image.open(jpg).convert("RGB"))
                dec_png = d / "dec.png"
                Image.fromarray(dec).save(dec_png)
                s2 = tools.ssimulacra2(png, dec_png)
                bpp = 8 * jpg.stat().st_size / (orig.shape[0] * orig.shape[1])
                decoded.append(dec)
                info.append(dict(setting=label, percentile=pct, ssim2=round(s2, 1), bpp=round(bpp, 2)))
        y, x = worst_window(orig, decoded[1])
        cells = [("original", "", orig)] + [(f"{i['setting']}  ({i['percentile']})",
                                             f"ssimulacra2 {i['ssim2']}, {i['bpp']} bpp", dec)
                                            for i, dec in zip(info, decoded)]
        side = CROP * ZOOM
        sheet = Image.new("RGB", (len(cells) * (side + PAD) + PAD, side + HEAD + PAD), "white")
        draw = ImageDraw.Draw(sheet)
        for k, (title, sub, img) in enumerate(cells):
            x0 = PAD + k * (side + PAD)
            crop = Image.fromarray(img[y:y + CROP, x:x + CROP]).resize((side, side), Image.NEAREST)
            sheet.paste(crop, (x0, HEAD))
            draw.text((x0, 4), title, fill="black", font=font)
            draw.text((x0, 23), sub, fill="black", font=font)
        sheet.save(out_dir / f"{name}.png", optimize=True)
        meta[name] = dict(crop_xy=[x, y], crop=CROP, settings=info)
        print(name, (x, y), [(i["setting"], i["ssim2"], i["bpp"]) for i in info], flush=True)
    (ROOT / "results/web_jpeg_quality_sheet.json").write_text(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    main()
