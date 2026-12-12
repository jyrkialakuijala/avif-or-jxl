#!/usr/bin/env python3
"""One-time, deterministic selection of CC0 Poly Haven HDRIs for the corpus.

Picks the most-downloaded not-yet-chosen HDRI from each of a list of content
buckets, so the corpus spans urban/nature/indoor/night/sky/studio content.
Writes corpus/polyhaven_manifest.json (committed), which fetch_corpus.py reads.
"""
import json
import sys
import urllib.request

UA = {"User-Agent": "avif-or-jxl-benchmark/0.1"}
# (bucket name, required categories). Two picks per bucket.
BUCKETS = [
    ("urban", {"urban", "outdoor"}),
    ("nature", {"nature", "outdoor"}),
    ("indoor", {"indoor"}),
    ("night", {"night"}),
    ("sunset", {"sunrise-sunset"}),
    ("overcast", {"overcast"}),
    ("skies", {"pure skies"}),
    ("studio", {"studio"}),
    ("artificial", {"artificial light", "indoor"}),
    ("highcontrast", {"high contrast", "outdoor"}),
    ("midday", {"midday", "clear"}),
    ("lowcontrast", {"low contrast", "nature"}),
]
PER_BUCKET = 2
# The first pick of these buckets is also used at native 8192x4096 (tiling study).
LARGE_BUCKETS = {"urban", "nature", "indoor", "night", "sunset", "skies"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA)) as r:
        return json.load(r)


def main():
    assets = get("https://api.polyhaven.com/assets?t=hdris")
    ranked = sorted(assets.items(), key=lambda kv: (-kv[1].get("download_count", 0), kv[0]))
    chosen = []
    for bucket, cats in BUCKETS:
        n = 0
        for aid, a in ranked:
            if n == PER_BUCKET:
                break
            ids = [c["id"] for c in chosen]
            # Skip already-chosen assets and near-duplicates (e.g. foo vs foo_no_lamps).
            if any(aid.startswith(c) or c.startswith(aid) for c in ids):
                continue
            if not cats <= set(a["categories"]):
                continue
            files = get(f"https://api.polyhaven.com/files/{aid}")
            hdri = files["hdri"]
            if "8k" not in hdri or "exr" not in hdri["8k"]:
                continue
            chosen.append({
                "id": aid, "bucket": bucket, "name": a["name"],
                "license": "CC0-1.0", "source": f"https://polyhaven.com/a/{aid}",
                "exr_2k": hdri["2k"]["exr"], "exr_8k": hdri["8k"]["exr"],
                "large": bucket in LARGE_BUCKETS and n == 0,
            })
            n += 1
    json.dump(chosen, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
