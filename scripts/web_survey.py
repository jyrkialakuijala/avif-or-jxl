#!/usr/bin/env python3
"""Survey of the images that 100 websites serve: format, size, bits per pixel and the
encoder quality setting where it can be read from the file.

For each site in web/sites.json: render the home page and up to two internal pages (picked
with xoshiro256**) in headless Chrome, collect the image URLs the rendered page refers to
(img src/srcset, picture sources, lazy-loading attributes, og:image), download a sample of
them with Chrome's image Accept header, measure them, and throw the files away. Only the
measurements are kept (results/web_images.jsonl, results/web_pages.jsonl).

Politeness: one request at a time, a pause between requests, robots.txt honoured for pages
and images, a cap on images per site. No login, no cookies kept between sites.

The quality measures need no original image:
- JPEG: the IJG quality (libjpeg -quality) whose luma quantisation table has the same
  geometric-mean step size as the file's table, plus how well the IJG table shape fits.
- WebP lossy: the VP8 base quantiser index (0-127), lossless WebP flagged.
- AVIF: AV1 bit depth and subsampling (the quantiser is not parsed).
- Everything: bits per pixel.

  scripts/web_survey.py [--sites web/sites.json] [--limit N]
"""
import argparse
import html
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.robotparser
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.rng import Rng  # noqa: E402

SEED = 20261214
AVIFDEC = ROOT / "third_party/install/bin/avifdec"
ACCEPT_IMG = "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"
MAX_PER_PAGE = 40
MAX_PER_SITE = 90
MAX_BYTES = 30 << 20
PAUSE = 0.6
IMG_EXT = re.compile(r"\.(jpe?g|png|webp|avif|gif|jxl)(\?|$)", re.I)
SKIP_LINK = re.compile(r"login|signin|sign-in|account|cart|basket|checkout|register|privacy|cookie|terms|help|"
                       r"javascript:|mailto:|tel:|#", re.I)


def chrome():
    for b in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(b):
            return b
    sys.exit("needs Chrome or Chromium")


def chrome_ua(browser):
    v = subprocess.run([browser, "--version"], capture_output=True, text=True).stdout
    major = re.search(r"(\d+)\.", v).group(1)
    return f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/{major}.0.0.0 Safari/537.36"


# ------------------------------------------------------------------------------- page side
class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []    # (url, origin) origin: src | srcset | source | og
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        # CSS background images and any lazy-loading attribute that holds an image URL
        for k, v in a.items():
            if not v:
                continue
            if k == "style" and "url(" in v:
                self.imgs += [(u, "css") for u in re.findall(r"url\(['\"]?([^'\")]+)['\"]?\)", v)]
            elif k.startswith("data-") and IMG_EXT.search(v) and " " not in v.strip():
                self.imgs.append((v, "data-attr"))
        if tag == "img":
            for k in ("src", "data-src", "data-lazy-src", "data-original"):
                if a.get(k):
                    self.imgs.append((a[k], "src"))
            for k in ("srcset", "data-srcset", "data-lazy-srcset"):
                if a.get(k):
                    self.imgs += [(u, "srcset") for u in pick_srcset(a[k])]
        elif tag == "source" and (a.get("srcset") or a.get("data-srcset")):
            self.imgs += [(u, "source") for u in pick_srcset(a.get("srcset") or a.get("data-srcset"))]
        elif tag == "meta" and a.get("property") in ("og:image", "og:image:url") and a.get("content"):
            self.imgs.append((a["content"], "og"))
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])


def pick_srcset(s):
    """Smallest, middle and largest candidate of a srcset: the sizes a site prepares."""
    cands = []
    for part in re.split(r",\s+(?=\S)", s.strip()):
        bits = part.strip().split()
        if not bits:
            continue
        w = 0.0
        if len(bits) > 1:
            m = re.match(r"([\d.]+)([wx])", bits[1])
            if m:
                w = float(m.group(1)) * (1000 if m.group(2) == "x" else 1)
        cands.append((w, bits[0]))
    cands.sort()
    if len(cands) <= 3:
        return [u for _, u in cands]
    return [cands[0][1], cands[len(cands) // 2][1], cands[-1][1]]


def render(browser, url, ua, timeout=90, budget=10000):
    """Rendered DOM of `url`; a fresh profile per page, and the whole Chrome process group is
    killed if it does not finish in time."""
    import os
    import signal
    (ROOT / "work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "work", prefix="chrome-", ignore_cleanup_errors=True) as prof:
        p = subprocess.Popen([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                              f"--user-data-dir={prof}", "--window-size=1920,1080", f"--virtual-time-budget={budget}",
                              f"--user-agent={ua}", "--dump-dom", url],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            out = b""
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
    return out.decode("utf-8", "replace")


class Robots:
    def __init__(self, session, ua):
        self.s, self.ua, self.cache = session, ua, {}

    def ok(self, url):
        p = urlparse(url)
        key = f"{p.scheme}://{p.netloc}"
        if key not in self.cache:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.s.get(key + "/robots.txt", timeout=15)
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except requests.RequestException:
                rp.parse([])
            self.cache[key] = rp
        return self.cache[key].can_fetch(self.ua, url)


def same_site(a, b):
    ha, hb = urlparse(a).netloc.lower(), urlparse(b).netloc.lower()
    base = ".".join(hb.split(".")[-2:])
    return ha == hb or ha.endswith("." + base)


def internal_pages(home, links, rng, n=2):
    seen, cands = set(), []
    for h in links:
        u = urljoin(home, html.unescape(h)).split("#")[0]
        if not u.startswith("http") or SKIP_LINK.search(u) or not same_site(u, home) or u in seen:
            continue
        seen.add(u)
        path = urlparse(u).path.strip("/")
        if len(path) < 8:
            continue
        cands.append((len(path), u))
    cands.sort(reverse=True)
    pool = [u for _, u in cands[:30]]
    out = []
    while pool and len(out) < n:
        out.append(pool.pop(rng.below(len(pool))))
    return out


# ------------------------------------------------------------------------------- image side
ZIGZAG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14,
          21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60,
          61, 54, 47, 55, 62, 63]
STD_LUMA = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22,
            29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103,
            121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]


def ijg_table(q):
    s = 5000 / q if q < 50 else 200 - 2 * q
    return [min(255, max(1, (v * s + 50) // 100)) for v in STD_LUMA]


IJG = {q: ijg_table(q) for q in range(1, 101)}
IJG_LOGMEAN = {q: sum(math.log(v) for v in t) / 64 for q, t in IJG.items()}


def jpeg_info(b):
    """Quantisation tables, sampling factors and progressive flag from the JPEG markers."""
    tables, comps, progressive, i = {}, [], False, 2
    while i + 4 <= len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        ln = struct.unpack(">H", b[i + 2:i + 4])[0]
        seg = b[i + 4:i + 2 + ln]
        if m == 0xDB:
            j = 0
            while j < len(seg):
                pq, tq = seg[j] >> 4, seg[j] & 15
                n = 128 if pq else 64
                vals = (struct.unpack(">64H", seg[j + 1:j + 1 + n]) if pq else tuple(seg[j + 1:j + 65]))
                nat = [0] * 64
                for k, v in enumerate(vals):
                    nat[ZIGZAG[k]] = v
                tables[tq] = nat
                j += 1 + n
        elif m in (0xC0, 0xC1, 0xC2, 0xC3):
            progressive = m == 0xC2
            nc = seg[5]
            comps = [(seg[6 + 3 * c + 1] >> 4, seg[6 + 3 * c + 1] & 15, seg[6 + 3 * c + 2]) for c in range(nc)]
        elif m == 0xDA:
            break
        i += 2 + ln
    # Scans: every start-of-scan marker. Inside entropy-coded data 0xFF is always followed by
    # 0x00 or a restart marker, so FF DA only occurs as a real marker.
    out = {"progressive": progressive, "scans": b.count(b"\xff\xda")}
    if comps:
        h0, v0, tq0 = comps[0]
        out["components"] = len(comps)
        if len(comps) == 3:
            out["subsampling"] = {(1, 1): "4:4:4", (2, 1): "4:2:2", (2, 2): "4:2:0", (1, 2): "4:4:0"}.get((h0, v0), f"{h0}x{v0}")
        luma = tables.get(tq0)
        if luma:
            lm = sum(math.log(max(1, v)) for v in luma) / 64
            q = min(IJG_LOGMEAN, key=lambda k: abs(IJG_LOGMEAN[k] - lm))
            # shape: mean |log(table / IJG table at that q)|; ~0 for libjpeg defaults
            fit = sum(abs(math.log(max(1, a) / b)) for a, b in zip(luma, IJG[q])) / 64
            out.update(jpeg_q=q, jpeg_table_fit=round(fit, 3), luma_q_mean=round(math.exp(lm), 2))
    return out


class BoolDecoder:
    """RFC 6386 boolean entropy decoder, for reading the VP8 frame header."""

    def __init__(self, data):
        self.d, self.pos = data, 0
        self.value = (self._byte() << 8) | self._byte()
        self.range, self.bit_count = 255, 0

    def _byte(self):
        v = self.d[self.pos] if self.pos < len(self.d) else 0
        self.pos += 1
        return v

    def bool(self, prob=128):
        split = 1 + (((self.range - 1) * prob) >> 8)
        big = split << 8
        if self.value >= big:
            ret, self.range, self.value = 1, self.range - split, self.value - big
        else:
            ret, self.range = 0, split
        while self.range < 128:
            self.value <<= 1
            self.range <<= 1
            self.bit_count += 1
            if self.bit_count == 8:
                self.bit_count = 0
                self.value |= self._byte()
        return ret

    def lit(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | self.bool()
        return v

    def signed(self, n):
        v = self.lit(n)
        return -v if self.bool() else v


def vp8_quant(frame):
    """Base quantiser index (y_ac_qi) of a VP8 key frame, and segment quantisers if present."""
    if len(frame) < 10 or frame[3:6] != b"\x9d\x01\x2a" or frame[0] & 1:
        return None
    bd = BoolDecoder(frame[10:])
    bd.lit(1), bd.lit(1)  # colour space, clamping
    seg_q = None
    if bd.lit(1):  # segmentation enabled
        upd_map, upd_data = bd.lit(1), bd.lit(1)
        if upd_data:
            absolute = bd.lit(1)
            qs = [bd.signed(7) if bd.lit(1) else 0 for _ in range(4)]
            for _ in range(4):
                if bd.lit(1):
                    bd.signed(6)
            seg_q = {"absolute": bool(absolute), "values": qs}
        if upd_map:
            for _ in range(3):
                if bd.lit(1):
                    bd.lit(8)
    bd.lit(1), bd.lit(6), bd.lit(3)  # filter type, level, sharpness
    if bd.lit(1) and bd.lit(1):  # lf adjustments enabled, updated
        for _ in range(8):
            if bd.lit(1):
                bd.signed(6)
    bd.lit(2)  # partitions
    yac = bd.lit(7)
    out = {"vp8_qindex": yac}
    if seg_q:
        vals = seg_q["values"]
        eff = vals if seg_q["absolute"] else [min(127, max(0, yac + v)) for v in vals]
        out["vp8_segment_qindex"] = eff
    return out


def webp_info(b):
    out, i = {}, 12
    while i + 8 <= len(b):
        tag, ln = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        body = b[i + 8:i + 8 + ln]
        if tag == b"VP8 ":
            out["webp"] = "lossy"
            q = vp8_quant(body)
            if q:
                out.update(q)
        elif tag == b"VP8L":
            out["webp"] = "lossless"
        elif tag == b"ALPH":
            out["alpha"] = True
        elif tag == b"ANIM":
            out["animated"] = True
        i += 8 + ln + (ln & 1)
    return out


def avif_info(b):
    with tempfile.NamedTemporaryFile(suffix=".avif") as f:
        f.write(b)
        f.flush()
        r = subprocess.run([str(AVIFDEC), "-j", "1", "--info", f.name], capture_output=True, text=True, timeout=60)
    t = r.stdout + r.stderr
    out = {}
    m = re.search(r"Resolution\s*:\s*(\d+)x(\d+)", t)
    if m:
        out["w"], out["h"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"Bit Depth\s*:\s*(\d+)", t)
    if m:
        out["bit_depth"] = int(m.group(1))
    m = re.search(r"Format\s*:\s*(\S+)", t)
    if m:
        out["yuv_format"] = m.group(1)
    m = re.search(r"Progressive\s*:\s*(\S+)", t)
    out["progressive"] = bool(m and m.group(1).lower() not in ("unavailable", "no", "false"))
    return out


def _gif_interlaced(b):
    """Interlace flag of the first image descriptor."""
    i = 13 + (3 * (2 << (b[10] & 7)) if b[10] & 0x80 else 0)
    while i < len(b):
        if b[i] == 0x2C:
            return bool(b[i + 9] & 0x40)
        if b[i] == 0x21:  # extension: skip sub-blocks
            i += 2
            while i < len(b) and b[i]:
                i += b[i] + 1
            i += 1
        else:
            return False
    return False


def sniff(b):
    if b[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    if b[4:8] == b"ftyp" and b[8:12] in (b"avif", b"avis"):
        return "avif"
    if b[:2] == b"\xff\x0a" or b[:12] == b"\x00\x00\x00\x0cJXL \r\n\x87\n":
        return "jxl"
    head = b[:512].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in b[:2048].lower()):
        return "svg"
    return "other"


def measure(b):
    fmt = sniff(b)
    out = {"format": fmt, "bytes": len(b)}
    if fmt in ("jpeg", "png", "gif", "webp"):
        try:
            from PIL import Image
            Image.MAX_IMAGE_PIXELS = None  # only the header is read, nothing is decoded
            im = Image.open(BytesIO(b))
            out["w"], out["h"] = im.size
            out["mode"] = im.mode
            if fmt == "gif":
                out["animated"] = getattr(im, "is_animated", False)
            if fmt == "png":
                out["progressive"] = bool(im.info.get("interlace"))
            elif fmt == "gif":
                out["progressive"] = _gif_interlaced(b)
        except Exception:
            pass
    if fmt == "jpeg":
        out.update(jpeg_info(b))
    elif fmt == "webp":
        out.update(webp_info(b))
    elif fmt == "avif":
        out.update(avif_info(b))
    if fmt == "webp":
        out["progressive"] = False  # WebP has no progressive mode
    if out.get("w") and out.get("h"):
        out["bpp"] = 8 * len(b) / (out["w"] * out["h"])
    return out


# ------------------------------------------------------------------------------- driver
def survey_site(site, browser, ua, sess, robots, rng, out_img, out_page, attempt=1):
    home = site["url"]
    pages = [home]
    page_rows = []
    urls = []  # (img url, page url, origin)
    for k, page in enumerate(pages):
        if not robots.ok(page):
            page_rows.append({"page": page, "status": "robots"})
            continue
        dom = render(browser, page, ua)
        if not dom:  # timed out: one more try with more time
            dom = render(browser, page, ua, timeout=240, budget=20000)
        c = Collector()
        try:
            c.feed(dom)
        except Exception:
            pass
        page_rows.append({"page": page, "status": "ok" if dom else "no-dom", "html_bytes": len(dom),
                          "img_refs": len(c.imgs)})
        if k == 0:
            pages += internal_pages(home, c.links, rng)
        refs, seen = [], set()
        for u, origin in c.imgs:
            u = urljoin(page, html.unescape(u.strip()))
            if not u.startswith("http") or u in seen or u.lower().split("?")[0].endswith(".svg"):
                continue
            seen.add(u)
            refs.append((u, origin))
        while len(refs) > MAX_PER_PAGE:
            refs.pop(rng.below(len(refs)))
        urls += [(u, page, o) for u, o in refs]
        time.sleep(PAUSE)
    done = set()
    n = 0
    for u, page, origin in urls:
        if n >= MAX_PER_SITE or u in done:
            continue
        done.add(u)
        row = {"site": home, "category": site["category"], "country": site["country"],
               "continent": site["continent"], "page": page, "url": u, "origin": origin,
               "host": urlparse(u).netloc, "file": Path(urlparse(u).path).name}
        if not robots.ok(u):
            row["status"] = "robots"
        else:
            try:
                r = sess.get(u, headers={"Accept": ACCEPT_IMG, "Referer": page}, timeout=30, stream=True)
                b = r.raw.read(MAX_BYTES + 1, decode_content=True)
                row["status"] = r.status_code
                row["content_type"] = r.headers.get("Content-Type", "")
                if r.status_code == 200 and len(b) <= MAX_BYTES:
                    row.update(measure(b))
            except Exception as e:  # network errors, broken files
                row["status"] = f"error: {type(e).__name__}"
            time.sleep(PAUSE)
        out_img.write(json.dumps(row) + "\n")
        out_img.flush()
        n += 1
    for p in page_rows:
        out_page.write(json.dumps({"site": home, **p, "images_fetched": n, "attempt": attempt}) + "\n")
    out_page.flush()
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", default=str(ROOT / "web/sites.json"))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    sites = json.loads(Path(args.sites).read_text())
    if args.limit:
        sites = sites[:args.limit]
    browser = chrome()
    ua = chrome_ua(browser)
    sess = requests.Session()
    sess.headers.update({"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"})
    robots = Robots(sess, ua)
    img_path, page_path = ROOT / "results/web_images.jsonl", ROOT / "results/web_pages.jsonl"
    # A site is finished when it gave images, when robots.txt excludes it, or after two
    # attempts; an empty first attempt is retried once (timeouts, slow pages).
    attempts, finished = {}, set()
    if page_path.exists():
        for r in map(json.loads, filter(str.strip, page_path.read_text().splitlines())):
            attempts[r["site"]] = max(attempts.get(r["site"], 0), r.get("attempt", 1))
            if r.get("images_fetched", 0) > 0 or r.get("status") == "robots":
                finished.add(r["site"])
    done = finished | {s for s, a in attempts.items() if a >= 2}
    with open(img_path, "a") as fi, open(page_path, "a") as fp:
        for k, site in enumerate(sites):
            if site["url"] in done:
                continue
            sess.cookies.clear()
            # one stream per site, so a site's sample does not depend on which sites ran before
            rng = Rng(SEED + k)
            n = survey_site(site, browser, ua, sess, robots, rng, fi, fp, attempt=attempts.get(site["url"], 0) + 1)
            print(f"{k + 1}/{len(sites)} {site['url']}: {n} images", flush=True)


if __name__ == "__main__":
    main()
