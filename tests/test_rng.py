#!/usr/bin/env python3
"""Checks bench/rng.py against src/rng.h (compiled on the fly) and known reference values."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.rng import Rng  # noqa: E402

CPP = r"""
#include <cstdio>
#include <initializer_list>
#include "rng.h"
int main() {
  for (unsigned long long seed : {0ull, 1ull, 12345ull, 0xffffffffffffffffull}) {
    aoj::Rng r(seed);
    for (int i = 0; i < 4; ++i) printf("%llu\n", (unsigned long long)r.Next());
    for (int i = 0; i < 4; ++i) printf("%llu\n", (unsigned long long)r.Below(24));
    for (int i = 0; i < 2; ++i) printf("%.17g\n", r.Uniform());
  }
}
"""


def python_values():
    out = []
    for seed in (0, 1, 12345, (1 << 64) - 1):
        r = Rng(seed)
        out += [str(r.next()) for _ in range(4)]
        out += [str(r.below(24)) for _ in range(4)]
        out += [repr(r.uniform()) for _ in range(2)]
    return out


def main():
    # splitmix64 reference: first output for state 0 is 0xe220a8397b1dcdaf.
    r = Rng(0)
    assert r.s[0] == 0xE220A8397B1DCDAF, hex(r.s[0])
    (ROOT / "work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "work") as d:
        (Path(d) / "t.cc").write_text(CPP)
        exe = Path(d) / "t"
        subprocess.run(["g++", "-O2", "-std=c++17", "-I", str(ROOT / "src"), "-o", str(exe), str(Path(d) / "t.cc")], check=True)
        cpp = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split()
    py = python_values()
    cpp_norm = [repr(float(c)) if "." in c or "e" in c else c for c in cpp]
    assert cpp_norm == py, list(zip(cpp_norm, py))
    print(f"rng OK ({len(py)} values match C++)")


if __name__ == "__main__":
    main()
