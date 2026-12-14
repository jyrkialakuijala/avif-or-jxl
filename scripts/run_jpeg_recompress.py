#!/usr/bin/env python3
"""Existing JPEGs moved to JPEG XL or AVIF (docs/jpeg-recompression.md).

JPEG XL can store a JPEG file losslessly: cjxl recodes its DCT coefficients, and djxl gives
back the original JPEG file bit for bit. AVIF has no such mode: the JPEG must be decoded to
pixels and encoded again, which adds a second generation of loss.

Two sets of JPEGs:
- web: the JPEGs measured by the web survey (results/web_images.jsonl), fetched again with the
  survey's settings, respecting robots.txt. Kept in work/jpeg-web, not committed.
- camera: 12 camera images from the imagecompression.info 8-bit set at full resolution
  (the two of 28 and 39 megapixels are left out), saved by libjpeg-turbo as a camera would:
  quality 92 4:2:0 and quality 97 4:2:2. Their originals allow measuring the total loss.

For each JPEG:
- JPEG XL: cjxl lossless JPEG transcoding at effort 7 and 9; djxl reconstruction is compared
  byte for byte with the input.
- AVIF: the decoded JPEG (djpeg) encoded with avifenc -s 6, 8-bit, chroma subsampling as in
  the JPEG (4:2:0 stays 4:2:0, otherwise 4:4:4), at -q 60, 70, 80, 90, 95; ssimulacra2 and
  butteraugli (203 nits) against the decoded JPEG, and for the camera set also against the
  original.
Writes results/jpeg_recompress.jsonl. One job at a time; resumable.

  scripts/run_jpeg_recompress.py --fetch     # network only
  scripts/run_jpeg_recompress.py --run
"""
import argparse
import hashlib
import io
import json
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bench import tools  # noqa: E402

WEB = ROOT / "work/jpeg-web"
CAM = ROOT / "work/jpeg-camera"
OUT = ROOT / "results/jpeg_recompress.jsonl"
AVIF_Q = [60, 70, 80, 90, 95]
CAMERA_SKIP = {"big_building", "big_tree"}
CAMERA_SETTINGS = {"q92-420": ["-quality", "92", "-sample", "2x2"], "q97-422": ["-quality", "97", "-sample", "2x1"]}


def fetch():
    import requests
    import web_survey as ws
    WEB.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in open(ROOT / "results/web_images.jsonl")]
    rows = [r for r in rows if r.get("format") == "jpeg" and r.get("status") == 200]
    ua = ws.chrome_ua(ws.chrome())
    sess = requests.Session()
    sess.headers.update({"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"})
    robots = ws.Robots(sess, ua)
    manifest = WEB / "manifest.jsonl"
    have = {json.loads(l)["url"] for l in manifest.read_text().splitlines()} if manifest.exists() else set()
    with open(manifest, "a") as m:
        for k, r in enumerate(rows):
            if r["url"] in have:
                continue
            rec = dict(url=r["url"], site=r["site"], category=r["category"], continent=r["continent"],
                       survey_bytes=r["bytes"])
            if not robots.ok(r["url"]):
                rec["status"] = "robots"
            else:
                try:
                    resp = sess.get(r["url"], headers={"Accept": ws.ACCEPT_IMG, "Referer": r["page"]}, timeout=30)
                    b = resp.content
                    rec.update(status=resp.status_code, bytes=len(b), format=ws.sniff(b))
                    if resp.status_code == 200 and rec["format"] == "jpeg":
                        name = hashlib.sha1(r["url"].encode()).hexdigest()[:16] + ".jpg"
                        (WEB / name).write_bytes(b)
                        rec["file"] = name
                except requests.RequestException as e:
                    rec["status"] = f"error: {type(e).__name__}"
            m.write(json.dumps(rec) + "\n")
            m.flush()
            time.sleep(ws.PAUSE)
            if k % 100 == 0:
                print(f"{k}/{len(rows)} {rec.get('status')}", flush=True)


def make_camera():
    from PIL import Image
    CAM.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ROOT / "work/sdr-download/rgb8bit.zip") as z:
        for n in sorted(z.namelist()):
            stem = Path(n).stem
            if not n.endswith(".ppm") or stem in CAMERA_SKIP:
                continue
            ppm = CAM / f"{stem}.ppm"
            if not ppm.exists():
                ppm.write_bytes(z.read(n))
            png = CAM / f"{stem}.png"
            if not png.exists():
                Image.open(ppm).convert("RGB").save(png, compress_level=1)
            for s, args in CAMERA_SETTINGS.items():
                jpg = CAM / f"{stem}_{s}.jpg"
                if not jpg.exists():
                    tools.run(["cjpeg", *args, "-outfile", str(jpg), str(ppm)])


def metrics(ref, dist):
    out = tools.run([tools.tool("butteraugli_main"), str(ref), str(dist), "--pnorm", "3",
                     "--intensity_target", "203"]).stdout
    return dict(ba_max=float(out.split()[0]), ba_p3=float(out.split("3-norm:")[1].split()[0]),
                ssim2=tools.ssimulacra2(ref, dist))


def one(jpg: Path, kind: str, original: Path | None):
    import web_survey as ws
    from PIL import Image
    info = ws.jpeg_info(jpg.read_bytes())
    im = Image.open(jpg)
    w, h = im.size
    rec = dict(file=jpg.name, set=kind, w=w, h=h, jpeg_bytes=jpg.stat().st_size, mode=im.mode,
               subsampling=info.get("subsampling"), progressive=info.get("progressive"), jpeg_q=info.get("jpeg_q"))
    d = Path(tempfile.mkdtemp(dir=ROOT / "work"))
    try:
        for e in (7, 9):
            jxl = d / f"e{e}.jxl"
            try:
                wall, cpu = tools.timed([tools.tool("cjxl"), str(jpg), str(jxl), "-e", str(e), "--lossless_jpeg=1",
                                         "--num_threads=0", "--quiet"])
                back = d / "back.jpg"
                tools.run([tools.tool("djxl"), str(jxl), str(back), "--num_threads=0", "--quiet"])
                rec[f"jxl_e{e}_bytes"] = jxl.stat().st_size
                rec[f"jxl_e{e}_cpu"] = cpu
                rec[f"jxl_e{e}_exact"] = back.read_bytes() == jpg.read_bytes()
            except RuntimeError as ex:
                rec[f"jxl_e{e}_error"] = str(ex).splitlines()[-1][:200]
        dec = d / "dec.png"
        # A plain PNG (no colour chunks): ImageMagick writes cHRM without gAMA, which makes
        # avifenc signal an unspecified transfer function that butteraugli then refuses.
        tools.run(["djpeg", "-outfile", str(d / "dec.ppm"), str(jpg)])
        Image.open(d / "dec.ppm").save(dec)
        if original:
            rec["jpeg_vs_orig"] = metrics(original, dec)
        yuv = "420" if rec["subsampling"] == "4:2:0" else "444"
        rec["avif_yuv"] = yuv
        rec["avif"] = []
        for q in AVIF_Q:
            avif, out = d / "x.avif", d / "x.png"
            wall, cpu = tools.timed([tools.tool("avifenc"), "-q", str(q), "-s", "6", "-d", "8", "-y", yuv, "-j", "1",
                                     str(dec), str(avif)])
            tools.run([tools.tool("avifdec"), "-d", "8", "-j", "1", "--codec", "dav1d", str(avif), str(out)])
            a = dict(q=q, bytes=avif.stat().st_size, cpu=cpu, vs_jpeg=metrics(dec, out))
            if original:
                a["vs_orig"] = metrics(original, out)
            rec["avif"].append(a)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return rec


def run():
    make_camera()
    done = {json.loads(l)["file"] for l in OUT.read_text().splitlines()} if OUT.exists() else set()
    jobs = [(p, "camera", CAM / (p.stem.rsplit("_", 1)[0] + ".png")) for p in sorted(CAM.glob("*.jpg"))]
    man = WEB / "manifest.jsonl"
    meta = {}
    if man.exists():
        for l in man.read_text().splitlines():
            r = json.loads(l)
            if r.get("file"):
                meta[r["file"]] = r
                jobs.append((WEB / r["file"], "web", None))
    todo = [j for j in jobs if j[0].name not in done]
    print(f"{len(todo)} JPEGs to do ({len(done)} done)", flush=True)
    with open(OUT, "a") as f:
        for k, (p, kind, orig) in enumerate(todo, 1):
            try:
                rec = one(p, kind, orig)
            except Exception as e:
                print(f"FAILED {p.name}: {str(e).splitlines()[0][:200]}", flush=True)
                continue
            if kind == "web":
                m = meta[p.name]
                rec.update(site=m["site"], category=m["category"], continent=m["continent"], url=m["url"])
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 50 == 0 or kind == "camera":
                print(f"{k}/{len(todo)} {p.name} jpeg {rec['jpeg_bytes']} jxl {rec.get('jxl_e7_bytes')} "
                      f"exact {rec.get('jxl_e7_exact')}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.fetch:
        fetch()
    if a.run:
        run()


if __name__ == "__main__":
    main()
