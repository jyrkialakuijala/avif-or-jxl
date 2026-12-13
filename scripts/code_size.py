#!/usr/bin/env python3
"""Checklist item 29: implementation size of the pinned libraries (third_party/src).

Counts non-blank source lines (tests, benchmarks and fuzzers excluded) and compiled code
size (`size`, text section, of the built static libraries), split into decoder and encoder
where the sources allow it:
- libjxl: files named enc_*, encode.cc and the butteraugli directory are encoder-side; the
  rest of lib/jxl is decoder or shared. Dependencies a decoder needs: Highway (portable
  SIMD), Brotli decoder (compressed metadata boxes).
- AVIF: libavif (container, YUV conversion) and an AV1 decoder, here dav1d (C plus
  hand-written assembly per CPU family). libaom's decoder and encoder directories are
  counted for comparison. The libavif archive built here also contains libyuv; its own
  objects are counted separately.
Writes results/code_size.json.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "third_party/src"
SKIP = re.compile(r"(_test|test_|_gbench|fuzzer|/tests?/|/testdata/|/testing/|/examples?/|/tools/|/googletest/)")


def lines(paths):
    n = 0
    for p in paths:
        if SKIP.search(str(p)):
            continue
        try:
            n += sum(1 for l in p.read_text(errors="replace").splitlines() if l.strip())
        except IsADirectoryError:
            pass
    return n


def files(d, exts):
    return [p for p in (SRC / d).rglob("*") if p.is_file() and p.suffix in exts]


def text_size(archive, keep=lambda name: True):
    out = subprocess.run(["size", "-t", str(archive)], capture_output=True, text=True).stdout.splitlines()[1:]
    total = 0
    for l in out:
        f = l.split()
        if len(f) >= 6 and f[5] != "(TOTALS)" and keep(f[5]):
            total += int(f[0])
    return total


def main():
    C = {".c", ".cc", ".cpp", ".h"}
    jxl = files("libjxl/lib/jxl", C)
    enc = lambda p: p.name.startswith("enc_") or p.name == "encode.cc" or "butteraugli" in str(p)  # noqa: E731
    asm = {a: lines(files(f"dav1d/src/{a}", {".asm", ".S"})) for a in ("x86", "arm", "loongarch", "riscv")}
    yuv = re.compile(r"^(row_|scale|convert|planar|rotate|compare|cpu_id|video_common|mjpeg)")
    lib = ROOT / "third_party/src/libjxl/build"
    res = {
        "source_lines": {
            "libjxl decoder and shared": lines([p for p in jxl if not enc(p)]),
            "libjxl encoder (incl. butteraugli)": lines([p for p in jxl if enc(p)]),
            "highway (SIMD library, used by libjxl)": lines(files("libjxl/third_party/highway/hwy", C)),
            "brotli decoder + common": lines(files("libjxl/third_party/brotli/c/dec", C) + files("libjxl/third_party/brotli/c/common", C)),
            "libavif": lines(files("libavif/src", C) + files("libavif/include", C)),
            "dav1d C": lines(files("dav1d/src", {".c", ".h"}) + files("dav1d/include", {".c", ".h"})),
            **{f"dav1d assembly, {a}": n for a, n in asm.items()},
            "libaom av1/decoder": lines(files("aom/av1/decoder", C)),
            "libaom av1/common": lines(files("aom/av1/common", C)),
            "libaom av1/encoder": lines(files("aom/av1/encoder", C)),
            "libaom aom_dsp": lines(files("aom/aom_dsp", C)),
        },
        "text_bytes_x86_64": {
            "libjxl decoder-side objects": text_size(lib / "lib/libjxl.a", lambda n: not re.match(r"(enc_|encode\.cc|butteraugli)", n)),
            "libjxl encoder-side objects": text_size(lib / "lib/libjxl.a", lambda n: bool(re.match(r"(enc_|encode\.cc|butteraugli)", n))),
            "highway": text_size(lib / "third_party/highway/libhwy.a"),
            "brotli decoder + common": text_size(lib / "third_party/brotli/libbrotlidec.a") + text_size(lib / "third_party/brotli/libbrotlicommon.a"),
            "libjxl colour management (optional for decoding)": text_size(lib / "lib/libjxl_cms.a"),
            "dav1d": text_size(ROOT / "third_party/install/lib/libdav1d.a"),
            "libavif own objects": text_size(ROOT / "third_party/install/lib/libavif.a", lambda n: not yuv.match(n)),
            "libyuv inside libavif.a": text_size(ROOT / "third_party/install/lib/libavif.a", lambda n: bool(yuv.match(n))),
            "libaom (encoder and decoder)": text_size(ROOT / "third_party/install/lib/libaom.a"),
        },
    }
    (ROOT / "results/code_size.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
