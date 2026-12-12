#!/usr/bin/env bash
# Builds pinned versions of every codec and metric used by the benchmark into
# third_party/install. Nothing is installed system-wide; no root needed.
#
#   scripts/build_deps.sh            # build everything
#   JOBS=8 scripts/build_deps.sh     # limit parallelism
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TP="$ROOT/third_party"
SRC="$TP/src"
PREFIX="$TP/install"
JOBS="${JOBS:-$(nproc)}"

# ---- Pinned versions (update deliberately; they are recorded in the report) ----
NASM_VER=2.16.03
AOM_TAG=v3.15.3
DAV1D_TAG=1.5.5
LIBAVIF_TAG=v1.4.2
LIBJXL_TAG=v0.13.0
LIBWEBP_TAG=v1.6.0
JPEGLI_COMMIT=c7d342c25d3587ac0110c915989ad94f414b6c8d  # google/jpegli has no release tags

mkdir -p "$SRC" "$PREFIX"
export PATH="$PREFIX/bin:$ROOT/.venv/bin:$PATH"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig:$PREFIX/lib/x86_64-linux-gnu/pkgconfig:${PKG_CONFIG_PATH:-}"
export CC="${CC:-gcc}" CXX="${CXX:-g++}"
OPT_FLAGS="-O2"

log() { printf '\n=== %s ===\n' "$*"; }

# ---- Python venv (meson for dav1d; numpy/opencv come from the system) ----
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  log "python venv"
  python3 -m venv --system-site-packages "$ROOT/.venv"
fi
"$ROOT/.venv/bin/pip" install -q meson

# ---- nasm (assembly for aom and dav1d; without it they fall back to slow C) ----
if [ ! -x "$PREFIX/bin/nasm" ]; then
  log "nasm $NASM_VER"
  cd "$SRC"
  curl -sSLO "https://www.nasm.us/pub/nasm/releasebuilds/$NASM_VER/nasm-$NASM_VER.tar.xz"
  tar xf "nasm-$NASM_VER.tar.xz"
  cd "nasm-$NASM_VER" && ./configure -q --prefix="$PREFIX" && make -s -j"$JOBS" && make -s install
fi

clone() {  # clone <url> <tag> <dir>
  if [ ! -d "$SRC/$3" ]; then
    git -c advice.detachedHead=false clone -q --depth 1 --branch "$2" "$1" "$SRC/$3"
  fi
}

# ---- aom (AV1 encoder used by libavif) ----
if [ ! -f "$PREFIX/lib/libaom.a" ]; then
  log "aom $AOM_TAG"
  clone https://aomedia.googlesource.com/aom "$AOM_TAG" aom
  cmake -S "$SRC/aom" -B "$SRC/aom/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib \
    -DENABLE_DOCS=0 -DENABLE_EXAMPLES=0 -DENABLE_TESTS=0 -DENABLE_TOOLS=0 \
    -DBUILD_SHARED_LIBS=0 -DCONFIG_AV1_HIGHBITDEPTH=1
  cmake --build "$SRC/aom/build" -j"$JOBS" && cmake --install "$SRC/aom/build"
fi

# ---- dav1d (fast AV1 decoder; what browsers use) ----
if [ ! -f "$PREFIX/lib/libdav1d.a" ]; then
  log "dav1d $DAV1D_TAG"
  clone https://code.videolan.org/videolan/dav1d.git "$DAV1D_TAG" dav1d
  meson setup "$SRC/dav1d/build" "$SRC/dav1d" --buildtype=release --default-library=static \
    --prefix="$PREFIX" --libdir=lib -Denable_tools=false -Denable_tests=false
  ninja -C "$SRC/dav1d/build" && ninja -C "$SRC/dav1d/build" install
fi

# ---- libavif (avifenc / avifdec) ----
if [ ! -x "$PREFIX/bin/avifenc" ]; then
  log "libavif $LIBAVIF_TAG"
  clone https://github.com/AOMediaCodec/libavif.git "$LIBAVIF_TAG" libavif
  cmake -S "$SRC/libavif" -B "$SRC/libavif/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_PREFIX_PATH="$PREFIX" \
    -DBUILD_SHARED_LIBS=OFF -DAVIF_BUILD_APPS=ON \
    -DAVIF_CODEC_AOM=SYSTEM -DAVIF_CODEC_DAV1D=SYSTEM \
    -DAVIF_LIBYUV=LOCAL -DAVIF_JPEG=LOCAL -DAVIF_ZLIBPNG=SYSTEM -DAVIF_LIBXML2=OFF
  cmake --build "$SRC/libavif/build" -j"$JOBS" && cmake --install "$SRC/libavif/build"
fi

# ---- libjxl (cjxl / djxl, plus butteraugli_main and ssimulacra2 devtools) ----
if [ ! -x "$PREFIX/bin/ssimulacra2" ]; then
  log "libjxl $LIBJXL_TAG"
  if [ ! -d "$SRC/libjxl" ]; then
    git -c advice.detachedHead=false clone -q --depth 1 --branch "$LIBJXL_TAG" \
      --recurse-submodules --shallow-submodules https://github.com/libjxl/libjxl.git "$SRC/libjxl"
  fi
  cmake -S "$SRC/libjxl" -B "$SRC/libjxl/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
    -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF \
    -DJPEGXL_ENABLE_DEVTOOLS=ON -DJPEGXL_ENABLE_TOOLS=ON \
    -DJPEGXL_ENABLE_BENCHMARK=OFF -DJPEGXL_ENABLE_EXAMPLES=OFF -DJPEGXL_ENABLE_DOXYGEN=OFF \
    -DJPEGXL_ENABLE_MANPAGES=OFF -DJPEGXL_ENABLE_JPEGLI=OFF -DJPEGXL_ENABLE_OPENEXR=OFF \
    -DJPEGXL_ENABLE_SJPEG=OFF -DJPEGXL_ENABLE_PLUGINS=OFF -DJPEGXL_FORCE_SYSTEM_BROTLI=OFF \
    -DJPEGXL_FORCE_SYSTEM_HWY=OFF \
    -DJPEGXL_ENABLE_HWY_AVX3=ON -DJPEGXL_ENABLE_HWY_AVX3_ZEN4=ON -DJPEGXL_ENABLE_HWY_AVX3_SPR=ON
  cmake --build "$SRC/libjxl/build" -j"$JOBS" --target cjxl djxl butteraugli_main ssimulacra2
  for t in cjxl djxl butteraugli_main ssimulacra2; do
    install -m755 "$(find "$SRC/libjxl/build/tools" -maxdepth 1 -name $t -type f)" "$PREFIX/bin/$t"
  done
fi

# ---- jpegli (second JPEG quality anchor: cjpegli) ----
if [ ! -x "$PREFIX/bin/cjpegli" ]; then
  log "jpegli $JPEGLI_COMMIT"
  if [ ! -d "$SRC/jpegli" ]; then
    git init -q "$SRC/jpegli"
    git -C "$SRC/jpegli" remote add origin https://github.com/google/jpegli.git
    git -C "$SRC/jpegli" fetch -q --depth 1 origin "$JPEGLI_COMMIT"
    git -C "$SRC/jpegli" -c advice.detachedHead=false checkout -q FETCH_HEAD
    git -C "$SRC/jpegli" submodule update -q --init --depth 1 --recursive
  fi
  cmake -S "$SRC/jpegli" -B "$SRC/jpegli/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF \
    -DJPEGLI_ENABLE_BENCHMARK=OFF -DJPEGLI_ENABLE_DOXYGEN=OFF -DJPEGLI_ENABLE_MANPAGES=OFF \
    -DJPEGLI_ENABLE_JNI=OFF -DJPEGLI_ENABLE_SJPEG=OFF -DJPEGLI_ENABLE_OPENEXR=OFF \
    -DJPEGLI_ENABLE_FUZZERS=OFF -DJPEGLI_ENABLE_TCMALLOC=OFF \
    -DJPEGLI_ENABLE_HWY_AVX3=ON -DJPEGLI_ENABLE_HWY_AVX3_ZEN4=ON
  cmake --build "$SRC/jpegli/build" -j"$JOBS" --target cjpegli
  install -m755 "$(find "$SRC/jpegli/build/tools" -maxdepth 1 -name cjpegli -type f)" "$PREFIX/bin/cjpegli"
fi

# ---- libwebp (third quality anchor: cwebp / dwebp) ----
if [ ! -x "$PREFIX/bin/cwebp" ]; then
  log "libwebp $LIBWEBP_TAG"
  clone https://chromium.googlesource.com/webm/libwebp "$LIBWEBP_TAG" libwebp
  cmake -S "$SRC/libwebp" -B "$SRC/libwebp/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DBUILD_SHARED_LIBS=OFF \
    -DWEBP_BUILD_CWEBP=ON -DWEBP_BUILD_DWEBP=ON -DWEBP_BUILD_GIF2WEBP=OFF -DWEBP_BUILD_IMG2WEBP=OFF \
    -DWEBP_BUILD_VWEBP=OFF -DWEBP_BUILD_WEBPINFO=OFF -DWEBP_BUILD_WEBPMUX=OFF -DWEBP_BUILD_EXTRAS=OFF \
    -DWEBP_BUILD_ANIM_UTILS=OFF
  cmake --build "$SRC/libwebp/build" -j"$JOBS" --target cwebp dwebp
  install -m755 "$SRC/libwebp/build/cwebp" "$SRC/libwebp/build/dwebp" "$PREFIX/bin/"
fi

log "versions"
{
  echo "nasm $NASM_VER"; echo "aom $AOM_TAG"; echo "dav1d $DAV1D_TAG"
  echo "libavif $LIBAVIF_TAG"; echo "libjxl $LIBJXL_TAG"; echo "jpegli ${JPEGLI_COMMIT:0:7}"; echo "libwebp $LIBWEBP_TAG"
  "$PREFIX/bin/avifenc" --version 2>&1 | head -3
  "$PREFIX/bin/cjxl" --version 2>&1 | head -1
} | tee "$TP/VERSIONS.txt"
