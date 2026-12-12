// decode_bench: times decoding of a .jxl or .avif file from memory into an interleaved
// 16-bit RGB buffer (what an HDR-capable application asks for), excluding file I/O.
//
//   decode_bench <file.jxl|file.avif> <threads> <reps>
//
// Prints one JSON line: {"file":..., "threads":N, "reps":R, "median_s":..., "min_s":...,
// and for AVIF also "yuv_median_s" (AV1 decode only, before YUV->RGB conversion)}.
#include <avif/avif.h>
#include <jxl/decode.h>
#include <jxl/decode_cxx.h>
#include <jxl/thread_parallel_runner.h>
#include <jxl/thread_parallel_runner_cxx.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

namespace {

double Now() {
  return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

double Median(std::vector<double> v) {
  std::sort(v.begin(), v.end());
  return v.size() % 2 ? v[v.size() / 2] : 0.5 * (v[v.size() / 2 - 1] + v[v.size() / 2]);
}

[[noreturn]] void Die(const char* msg) {
  fprintf(stderr, "decode_bench: %s\n", msg);
  exit(1);
}

// Decodes once; returns seconds. Fills w/h.
double DecodeJxl(const std::vector<uint8_t>& data, int threads, std::vector<uint16_t>* pixels,
                 uint32_t* w, uint32_t* h) {
  const double t0 = Now();
  auto dec = JxlDecoderMake(nullptr);
  JxlThreadParallelRunnerPtr runner;
  if (threads > 1) {
    runner = JxlThreadParallelRunnerMake(nullptr, threads);
    if (JxlDecoderSetParallelRunner(dec.get(), JxlThreadParallelRunner, runner.get()) != JXL_DEC_SUCCESS)
      Die("JxlDecoderSetParallelRunner");
  }
  if (JxlDecoderSubscribeEvents(dec.get(), JXL_DEC_BASIC_INFO | JXL_DEC_FULL_IMAGE) != JXL_DEC_SUCCESS)
    Die("JxlDecoderSubscribeEvents");
  JxlDecoderSetInput(dec.get(), data.data(), data.size());
  JxlDecoderCloseInput(dec.get());
  const JxlPixelFormat format = {3, JXL_TYPE_UINT16, JXL_NATIVE_ENDIAN, 0};
  for (;;) {
    JxlDecoderStatus s = JxlDecoderProcessInput(dec.get());
    if (s == JXL_DEC_ERROR || s == JXL_DEC_NEED_MORE_INPUT) Die("jxl decode error");
    if (s == JXL_DEC_BASIC_INFO) {
      JxlBasicInfo info;
      JxlDecoderGetBasicInfo(dec.get(), &info);
      *w = info.xsize;
      *h = info.ysize;
    } else if (s == JXL_DEC_NEED_IMAGE_OUT_BUFFER) {
      size_t size;
      JxlDecoderImageOutBufferSize(dec.get(), &format, &size);
      pixels->resize(size / 2);
      JxlDecoderSetImageOutBuffer(dec.get(), &format, pixels->data(), size);
    } else if (s == JXL_DEC_FULL_IMAGE) {
      // keep going until SUCCESS
    } else if (s == JXL_DEC_SUCCESS) {
      break;
    }
  }
  return Now() - t0;
}

// Decodes once; returns total seconds, sets *yuv_s to the AV1-decode-only part.
double DecodeAvif(const std::vector<uint8_t>& data, int threads, std::vector<uint16_t>* pixels,
                  uint32_t* w, uint32_t* h, double* yuv_s) {
  const double t0 = Now();
  avifDecoder* dec = avifDecoderCreate();
  dec->maxThreads = threads;
  dec->codecChoice = AVIF_CODEC_CHOICE_DAV1D;
  if (avifDecoderSetIOMemory(dec, data.data(), data.size()) != AVIF_RESULT_OK) Die("avif io");
  avifResult pr = avifDecoderParse(dec);
  if (pr != AVIF_RESULT_OK) {
    fprintf(stderr, "%s: %s\n", avifResultToString(pr), dec->diag.error);
    Die("avif parse");
  }
  if (avifDecoderNextImage(dec) != AVIF_RESULT_OK) Die("avif decode");
  *yuv_s = Now() - t0;
  avifRGBImage rgb;
  avifRGBImageSetDefaults(&rgb, dec->image);
  rgb.depth = 16;
  rgb.format = AVIF_RGB_FORMAT_RGB;
  rgb.maxThreads = threads;
  *w = rgb.width;
  *h = rgb.height;
  pixels->resize(size_t(rgb.width) * rgb.height * 3);
  rgb.pixels = reinterpret_cast<uint8_t*>(pixels->data());
  rgb.rowBytes = rgb.width * 3 * 2;
  if (avifImageYUVToRGB(dec->image, &rgb) != AVIF_RESULT_OK) Die("avif yuv->rgb");
  avifDecoderDestroy(dec);
  return Now() - t0;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 4) {
    fprintf(stderr, "usage: %s <file.jxl|file.avif> <threads> <reps>\n", argv[0]);
    return 1;
  }
  const std::string path = argv[1];
  const int threads = std::max(1, atoi(argv[2]));
  const int reps = std::max(1, atoi(argv[3]));
  std::ifstream f(path, std::ios::binary);
  std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
  if (data.empty()) Die("cannot read input");
  const bool is_jxl = path.size() > 4 && path.compare(path.size() - 4, 4, ".jxl") == 0;

  std::vector<uint16_t> pixels;
  uint32_t w = 0, h = 0;
  std::vector<double> total, yuv;
  for (int i = 0; i <= reps; ++i) {  // first iteration is a warm-up and is discarded
    double y = 0, t;
    if (is_jxl) {
      t = DecodeJxl(data, threads, &pixels, &w, &h);
    } else {
      t = DecodeAvif(data, threads, &pixels, &w, &h, &y);
    }
    if (i == 0) continue;
    total.push_back(t);
    yuv.push_back(y);
  }
  printf("{\"file\": \"%s\", \"w\": %u, \"h\": %u, \"threads\": %d, \"reps\": %d, "
         "\"median_s\": %.6f, \"min_s\": %.6f",
         path.c_str(), w, h, threads, reps, Median(total), *std::min_element(total.begin(), total.end()));
  if (!is_jxl) printf(", \"yuv_median_s\": %.6f", Median(yuv));
  printf("}\n");
  return 0;
}
