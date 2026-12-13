#!/usr/bin/env python3
"""Builds the 8-bit SDR corpus (corpus/sdr-photo/, 50 images) for docs/sdr.md.

Sources (both allow redistribution; the images are downloaded, not committed):
- Kodak lossless true colour suite, 24 PNG film scans at 768x512, "released by the Eastman
  Kodak Company for unrestricted usage" (https://r0k.us/graphics/kodak/).
- imagecompression.info 8-bit test set (rgb8bit.zip), 14 camera images of up to 7216x5412,
  "available without any prohibitive copyright restrictions"
  (http://imagecompression.info/test_images/). Each is downscaled to at most 1536x1024 with
  Lanczos in sRGB, as a web pipeline would; the two ISO 1600 images are also kept as 1:1
  1536x1024 centre crops, so that real sensor noise survives.
- 10 images generated here (text, CJK text, an app interface, code, a chart, gradients,
  line art, flat graphics, a photo with a caption), deterministic, under this project's licence.

  scripts/make_sdr_corpus.py   (expects work/sdr-download/kodak/*.png and rgb8bit.zip; see
                                the curl lines in docs/sdr.md)
"""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.rng import Rng  # noqa: E402

DL = ROOT / "work/sdr-download"
OUT = ROOT / "corpus/sdr-photo"
MAXW, MAXH = 1536, 1024
FONTS = "/usr/share/fonts/truetype"
SANS = f"{FONTS}/dejavu/DejaVuSans.ttf"
SANS_B = f"{FONTS}/dejavu/DejaVuSans-Bold.ttf"
SERIF = f"{FONTS}/dejavu/DejaVuSerif.ttf"
MONO = f"{FONTS}/dejavu/DejaVuSansMono.ttf"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

LOREM = ("Image codecs are judged by what people see. A comparison that only looks at averages can "
         "miss the one place where an encoder removes detail, softens an edge or shifts a colour. "
         "Text, interfaces and charts are hard cases: their edges are sharp, their colours are flat, "
         "and small errors around letters are easy to notice. ")
CJK_TEXT = ("画像の圧縮では、文字や線の周りの小さな誤差がとても目立ちます。图像压缩时，文字和细线周围的"
            "小误差非常显眼。이미지 압축에서는 글자 주변의 작은 오류가 잘 보입니다。")


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, f, width):
    lines, line = [], ""
    for word in text.split(" "):
        t = (line + " " + word).strip()
        if draw.textlength(t, font=f) > width and line:
            lines.append(line)
            line = word
        else:
            line = t
    return lines + [line]


def save(img, name, category, source, meta):
    img = img.convert("RGB")
    p = OUT / f"{name}.png"
    img.save(p, optimize=False, compress_level=6)
    meta[name] = dict(category=category, source=source, w=img.width, h=img.height,
                      sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def fit(img):
    s = min(MAXW / img.width, MAXH / img.height, 1.0)
    if s < 1.0:
        img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    return img.crop((0, 0, img.width // 2 * 2, img.height // 2 * 2))


def centre_crop(img, w=MAXW, h=MAXH):
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


# ---------------------------------------------------------------- generated images
def gen_article():
    im = Image.new("RGB", (1200, 900), "white")
    d = ImageDraw.Draw(im)
    y = 40
    d.text((60, y), "What is good image quality?", font=font(SANS_B, 34), fill=(20, 20, 20))
    y += 60
    for size, fpath, col in ((18, SERIF, (30, 30, 30)), (15, SANS, (60, 60, 60)), (12, SANS, (90, 90, 90)),
                             (22, SERIF, (10, 40, 110)), (11, MONO, (40, 40, 40))):
        f = font(fpath, size)
        for line in wrap(d, LOREM * 2, f, 1080):
            d.text((60, y), line, font=f, fill=col)
            y += int(size * 1.45)
        y += 18
    return im


def gen_cjk():
    im = Image.new("RGB", (1200, 800), (250, 248, 240))
    d = ImageDraw.Draw(im)
    y = 40
    for size in (36, 24, 18, 14):
        f = font(CJK, size)
        line, x = "", 60
        for ch in CJK_TEXT * 2:
            if d.textlength(line + ch, font=f) > 1080:
                d.text((x, y), line, font=f, fill=(25, 25, 25))
                y += int(size * 1.6)
                line = ""
            line += ch
        d.text((x, y), line, font=f, fill=(25, 25, 25))
        y += int(size * 2.2)
    return im


def gen_ui(rng):
    im = Image.new("RGB", (1280, 800), (245, 246, 248))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1280, 56), fill=(37, 125, 224))
    d.text((24, 16), "Dashboard", font=font(SANS_B, 22), fill="white")
    for i, label in enumerate(["Overview", "Orders", "Customers", "Reports", "Settings"]):
        d.text((260 + i * 130, 20), label, font=font(SANS, 15), fill=(230, 240, 255))
    d.rectangle((0, 56, 220, 800), fill=(255, 255, 255))
    for i in range(10):
        d.rounded_rectangle((16, 80 + i * 44, 204, 112 + i * 44), 6,
                            fill=(232, 241, 252) if i == 2 else (255, 255, 255))
        d.ellipse((26, 88 + i * 44, 42, 104 + i * 44), fill=[(244, 114, 48), (0, 184, 148), (242, 166, 0),
                                                             (238, 127, 172), (37, 125, 224)][i % 5])
        d.text((54, 86 + i * 44), f"Section {i + 1}", font=font(SANS, 14), fill=(50, 50, 60))
    f, fb = font(SANS, 13), font(SANS_B, 13)
    x0, y0 = 250, 90
    cols = ["Order", "Customer", "Status", "Items", "Total"]
    for j, c in enumerate(cols):
        d.text((x0 + j * 190, y0), c, font=fb, fill=(40, 40, 50))
    for i in range(18):
        y = y0 + 30 + i * 32
        d.line((x0, y - 6, x0 + 950, y - 6), fill=(225, 228, 232))
        status = ["Paid", "Shipped", "Refunded", "Pending"][rng.below(4)]
        colr = {"Paid": (0, 138, 23), "Shipped": (37, 125, 224), "Refunded": (200, 40, 40), "Pending": (180, 120, 0)}
        vals = [f"#{10000 + rng.below(90000)}", f"Customer {rng.below(1000)}", status, str(1 + rng.below(9)),
                f"{rng.below(100000) / 100:.2f} €"]
        for j, v in enumerate(vals):
            if j == 2:
                d.rounded_rectangle((x0 + j * 190 - 6, y - 2, x0 + j * 190 + 80, y + 18), 9,
                                    fill=tuple(int(255 - 0.15 * (255 - c)) for c in colr[v]))
                d.text((x0 + j * 190, y), v, font=f, fill=colr[v])
            else:
                d.text((x0 + j * 190, y), v, font=f, fill=(60, 60, 70))
    for k, lab in enumerate(["Export", "Filter", "New order"]):
        d.rounded_rectangle((900 + k * 120, 700, 1010 + k * 120, 740), 8,
                            fill=(37, 125, 224) if k == 2 else (255, 255, 255), outline=(37, 125, 224))
        d.text((925 + k * 120, 711), lab, font=font(SANS, 14), fill="white" if k == 2 else (37, 125, 224))
    return im


def gen_code():
    im = Image.new("RGB", (1200, 800), (30, 31, 34))
    d = ImageDraw.Draw(im)
    src = Path(__file__).read_text().splitlines()[60:110]
    f = font(MONO, 15)
    kw = {"def", "return", "for", "in", "if", "else", "import", "from", "with", "as", "while"}
    for i, line in enumerate(src):
        y = 16 + i * 20
        if y > 780:
            break
        d.text((12, y), f"{i + 61:4d}", font=f, fill=(110, 112, 120))
        x = 70
        for tok in line.replace("(", " ( ").replace(")", " ) ").split(" "):
            col = (198, 120, 221) if tok in kw else (152, 195, 121) if tok.startswith(("'", '"', 'f"')) else \
                (209, 154, 102) if tok.replace(".", "").isdigit() else (171, 178, 191)
            d.text((x, y), tok, font=f, fill=col)
            x += d.textlength(tok + " ", font=f)
    return im


def gen_chart(rng):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 8), dpi=100)
    x = np.arange(60)
    for k, c in enumerate(["#257de0", "#f47230", "#00b894", "#f2a600"]):
        y = np.cumsum([rng.uniform() - 0.48 for _ in x]) + 3 * k
        ax[0].plot(x, y, color=c, lw=2, label=f"series {k + 1}")
    ax[0].legend()
    ax[0].grid(alpha=0.3)
    ax[0].set_title("Weekly values")
    ax[1].bar(["A", "B", "C", "D", "E", "F"], [3 + 5 * rng.uniform() for _ in range(6)], color="#257de0")
    ax[1].set_title("Share by group")
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def gen_sky_gradient():
    h, w = 1024, 1536
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    top, bottom = np.array([38, 92, 170]), np.array([200, 222, 240])
    t = (y ** 0.8) + 0.04 * np.sin(2 * np.pi * x) * (1 - y)
    img = top[None, None, :] * (1 - t[..., None]) + bottom[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(np.round(img), 0, 255).astype(np.uint8))


def gen_dark_vignette():
    h, w = 1024, 1536
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w * 0.45) / w, (yy - h * 0.55) / h)
    v = np.clip(1 - 1.6 * r, 0, 1) ** 1.5
    img = np.stack([12 + 70 * v, 10 + 45 * v, 20 + 30 * v], axis=-1)
    return Image.fromarray(np.round(img).astype(np.uint8))


def gen_lineart(rng):
    S = 4
    im = Image.new("RGB", (1200 * S, 900 * S), (250, 246, 232))
    d = ImageDraw.Draw(im)
    for _ in range(140):
        pts = [(rng.below(1200 * S), rng.below(900 * S))]
        for _ in range(6):
            px, py = pts[-1]
            pts.append((px + int((rng.uniform() - 0.5) * 300 * S), py + int((rng.uniform() - 0.5) * 300 * S)))
        d.line(pts, fill=[(40, 40, 40), (37, 125, 224), (200, 60, 40)][rng.below(3)], width=S * (1 + rng.below(3)))
    for _ in range(40):
        x, y, r = rng.below(1200 * S), rng.below(900 * S), S * (4 + rng.below(30))
        d.ellipse((x - r, y - r, x + r, y + r), outline=(40, 40, 40), width=S)
    f = font(SANS, 13 * S)
    for i in range(30):
        d.text((rng.below(1100 * S), rng.below(880 * S)), f"Place {i + 1}", font=f, fill=(30, 30, 30))
    return im.resize((1200, 900), Image.LANCZOS)


def gen_flat(rng):
    im = Image.new("RGB", (1024, 1024), (255, 255, 255))
    d = ImageDraw.Draw(im)
    pal = [(220, 20, 60), (0, 70, 200), (255, 200, 0), (0, 150, 70), (120, 0, 160), (0, 0, 0), (255, 255, 255)]
    for _ in range(60):
        x, y, s = rng.below(1024), rng.below(1024), 8 * (2 + rng.below(16))
        c = pal[rng.below(len(pal))]
        if rng.below(2):
            d.rectangle((x, y, x + s, y + s // 2), fill=c)
        else:
            d.polygon([(x, y), (x + s, y + s // 3), (x + s // 3, y + s)], fill=c)
    for i in range(0, 1024, 8):  # pixel-art strip
        for j in range(0, 64, 8):
            d.rectangle((i, 960 + j, i + 7, 967 + j), fill=pal[(i // 8 + j // 8) % 6])
    return im


def gen_caption(kodak):
    im = Image.open(kodak).convert("RGB").resize((1152, 768), Image.LANCZOS)
    canvas = Image.new("RGB", (1152, 900), "white")
    canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.text((24, 790), "Two parrots, photographed for a colour test", font=font(SANS_B, 30), fill=(20, 20, 20))
    d.text((24, 840), "Price 0.00 € · Free shipping · In stock", font=font(SANS, 22), fill=(200, 30, 30))
    d.text((40, 30), "NEW", font=font(SANS_B, 48), fill="white", stroke_width=3, stroke_fill=(0, 0, 0))
    return canvas


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for p in sorted((DL / "kodak").glob("kodim*.png")):
        save(Image.open(p), p.stem, "photo (film scan)", "Kodak suite", meta)
    with zipfile.ZipFile(DL / "rgb8bit.zip") as z:
        for n in sorted(z.namelist()):
            if not n.endswith(".ppm"):
                continue
            img = Image.open(io.BytesIO(z.read(n))).convert("RGB")
            stem = "ic_" + Path(n).stem
            cat = "graphics (rendered)" if stem == "ic_artificial" else "photo (camera, downscaled)"
            save(fit(img), stem, cat, "imagecompression.info rgb8bit", meta)
            if "iso_1600" in stem:
                save(centre_crop(img), stem + "_crop", "noise (camera, 1:1 crop)", "imagecompression.info rgb8bit", meta)
    rng = Rng(20261213)
    gens = [("syn_text_article", "text", gen_article()), ("syn_text_cjk", "text", gen_cjk()),
            ("syn_ui", "interface", gen_ui(rng)), ("syn_code", "text", gen_code()),
            ("syn_chart", "chart", gen_chart(rng)), ("syn_gradient_sky", "gradient", gen_sky_gradient()),
            ("syn_gradient_dark", "gradient", gen_dark_vignette()), ("syn_lineart", "line art", gen_lineart(rng)),
            ("syn_flat", "flat graphics", gen_flat(rng)),
            ("syn_photo_caption", "photo with text", gen_caption(DL / "kodak/kodim23.png"))]
    for name, cat, img in gens:
        save(img, name, cat, "generated by scripts/make_sdr_corpus.py", meta)
    (OUT / "manifest.json").write_text(json.dumps(meta, indent=1))
    print(f"{len(meta)} images in {OUT}")


if __name__ == "__main__":
    main()
