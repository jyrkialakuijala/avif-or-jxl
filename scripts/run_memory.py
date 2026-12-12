#!/usr/bin/env python3
"""Peak encoder memory (RSS), measured separately from the timing study.

The first timing run measured RSS with os.wait4 on a direct child of Python, which on Linux
reports at least the parent's own peak RSS (ru_maxrss survives execve). Those RSS values are
not used; this script re-measures with bench.tools.timed_rss (now via /usr/bin/time) at q90,
reusing the q values chosen by run_timing.py. Output: results/memory.jsonl."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import tools  # noqa: E402

PLAN = [("8k", 16, ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4"]),
        ("8k", 1, ["jxl-e7", "avif-s6"]),
        ("2k", 16, ["jxl-e5", "jxl-e7", "jxl-e9", "avif-s8", "avif-s6", "avif-s4"]),
        ("2k", 1, ["jxl-e7", "avif-s6"])]
TIER = 90


def main():
    timing = [json.loads(l) for l in open(ROOT / "results/timing.jsonl")]
    qs = {(r["image"], r["config"], r["tier"]): r["q"] for r in timing}
    images = sorted({r["image"] for r in timing})
    wd = ROOT / "work/timing"
    out = open(ROOT / "results/memory.jsonl", "w")
    for size, threads, cfgs in PLAN:
        for c in cfgs:
            cfg = tools.CONFIGS[c]
            for im in images:
                src = wd / f"{im}_{size}.png"
                dst = wd / f"mem.{'jxl' if cfg.codec == 'jxl' else 'avif'}"
                wall, cpu, rss = tools.timed_rss(cfg.encode_cmd(src, dst, qs[(im, c, TIER)], threads=threads))
                rec = {"image": im, "size": size, "threads": threads, "config": c, "tier": TIER,
                       "q": qs[(im, c, TIER)], "enc_rss_mib": rss, "enc_wall": wall}
                out.write(json.dumps(rec) + "\n")
                out.flush()
                print(f"{size} t{threads} {c} {im}: {rss:.0f} MiB {wall:.1f}s", flush=True)


if __name__ == "__main__":
    main()
