#!/usr/bin/env bash
# Builds the project's own C++ helpers (src/) against the static libraries produced by
# scripts/build_deps.sh. Output: third_party/install/bin/decode_bench
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$ROOT/third_party"; J="$T/src/libjxl/build"; A="$T/src/libavif/build"; P="$T/install"
g++ -O2 -std=c++17 -o "$P/bin/decode_bench" "$ROOT/src/decode_bench.cc" \
  -I"$P/include" -I"$T/src/libjxl/lib/include" -I"$J/lib/include" -DJXL_STATIC_DEFINE -DJXL_THREADS_STATIC_DEFINE \
  "$A/libavif.a" "$A/_deps/libyuv-build/libyuv.a" "$P/lib/libdav1d.a" "$P/lib/libaom.a" \
  "$J/lib/libjxl.a" "$J/lib/libjxl_threads.a" "$J/lib/libjxl_cms.a" \
  "$J/third_party/brotli/libbrotlidec.a" "$J/third_party/brotli/libbrotlienc.a" "$J/third_party/brotli/libbrotlicommon.a" \
  "$J/third_party/highway/libhwy.a" -lpthread -lm -ldl
echo "built $P/bin/decode_bench"
