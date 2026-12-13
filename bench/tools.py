"""Command-line wrappers for the pinned encoders, decoders and metrics in third_party/install."""
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "third_party/install/bin"


def tool(name: str) -> str:
    p = BIN / name
    if not p.exists():
        raise FileNotFoundError(f"{p} missing: run scripts/build_deps.sh")
    return str(p)


def run(cmd, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def timed_rss(cmd):
    """Runs cmd; returns (wall s, user+sys CPU s, peak RSS MiB) for that child alone.

    The command is started under /usr/bin/time, which forks it from a small process. Measuring
    peak RSS of a direct child of Python with os.wait4 is wrong on Linux: ru_maxrss survives
    execve, so the child inherits the Python parent's resident size as a floor."""
    with tempfile.TemporaryFile() as err, tempfile.NamedTemporaryFile("r") as tf:
        t0 = time.perf_counter()
        p = subprocess.Popen(["/usr/bin/time", "-f", "%e %U %S %M", "-o", tf.name, *map(str, cmd)],
                             stdout=subprocess.DEVNULL, stderr=err)
        p.wait()
        wall = time.perf_counter() - t0
        if p.returncode != 0:
            err.seek(0)
            raise RuntimeError(f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n"
                               f"{err.read().decode(errors='replace')[-2000:]}")
        _, user, sys_, maxrss_kib = tf.read().split()[-4:]
    return wall, float(user) + float(sys_), int(maxrss_kib) / 1024.0


def timed(cmd):
    """Runs cmd, returns (wall seconds, user+sys CPU seconds of the child)."""
    wall, cpu, _ = timed_rss(cmd)
    return wall, cpu


# --------------------------------------------------------------------------------------------
# Encoder configurations. "q" is always the encoder's own user-facing quality knob
# (cjxl -q, avifenc -q), so results can also be read as "what you get when you type -q 90".
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Config:
    name: str
    codec: str  # "jxl" or "avif"
    speed: int  # cjxl effort or avifenc speed
    depth: int = 10  # AVIF coded bit depth (JXL ignores; it codes in float XYB)
    yuv: str = "444"  # AVIF chroma subsampling: 444 or 420
    extra: tuple = field(default_factory=tuple)
    rd: bool = True  # part of the rate-distortion sweep (False: large-image study only)

    def encode_cmd(self, src, dst, q, threads=1):
        if self.codec == "jxl":
            return [tool("cjxl"), str(src), str(dst), "-q", f"{q:g}", "-e", str(self.speed),
                    f"--num_threads={threads if threads > 1 else 0}", "--quiet", *self.extra]
        return [tool("avifenc"), "-q", f"{q:g}", "-s", str(self.speed), "-d", str(self.depth),
                "-y", self.yuv, "--cicp", "9/16/9", "-r", "full", "-j", str(threads),
                *self.extra, str(src), str(dst)]

    def decode_cmd(self, src, dst_png, threads=1):
        if self.codec == "jxl":
            return [tool("djxl"), str(src), str(dst_png), "--bits_per_sample=16",
                    f"--num_threads={threads if threads > 1 else 0}", "--quiet"]
        return [tool("avifdec"), "-d", "16", "-j", str(threads), "--codec", "dav1d", str(src), str(dst_png)]


CONFIGS = {c.name: c for c in [
    Config("jxl-e5", "jxl", 5),
    Config("jxl-e7", "jxl", 7),  # cjxl default
    Config("jxl-e9", "jxl", 9),
    Config("avif-s8", "avif", 8),
    Config("avif-s6", "avif", 6),  # avifenc default
    Config("avif-s4", "avif", 4),
    Config("avif-s6-12bit", "avif", 6, depth=12),
    # Bit depth x chroma subsampling grid at the default speed. 8- and 10-bit 4:2:0 are AV1 Main
    # profile (the most widely decodable AVIF); 4:4:4 at 8/10 bits needs High; 12-bit needs Professional.
    Config("avif-s6-8bit", "avif", 6, depth=8),
    Config("avif-s6-8bit-420", "avif", 6, depth=8, yuv="420"),
    Config("avif-s6-420", "avif", 6, yuv="420"),
    Config("avif-s6-12bit-420", "avif", 6, depth=12, yuv="420"),
    # libavif's thread-count-driven tiling (about one AV1 tile per thread); large-image study only.
    Config("avif-s6-autotile", "avif", 6, extra=("--autotiling",), rd=False),
    # AVIF grid of independently coded 2048x2048 cells: positive control for the seam detector
    # (and how some encoders store very large images).
    Config("avif-s6-grid", "avif", 6, extra=("-g", "4x2"), rd=False),
    # aom's metric-specific tune: optimizes for one of our two metrics; reported separately.
    Config("avif-s6-tssim2", "avif", 6, extra=("-a", "tune=ssimulacra2")),
]}

# Quality grids, chosen so every config brackets ssimulacra2 ~75..95 on the corpus.
Q_GRID = {
    "jxl": [20, 30, 40, 50, 60, 65, 70, 75, 80, 83, 85, 87, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 99.5],
    "avif": [50, 55, 60, 64, 68, 72, 75, 78, 81, 84, 85, 87, 90, 92, 94, 95, 96, 98, 99, 100],
}


# --------------------------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------------------------
def butteraugli(orig, dist, rawdistmap=None):
    """Returns (max-norm, 3-norm). Uses the libjxl butteraugli_main tool; for PQ inputs its
    intensity target is taken from the image (10000 nits), i.e. absolute luminance."""
    cmd = [tool("butteraugli_main"), str(orig), str(dist), "--pnorm", "3"]
    if rawdistmap:
        cmd += ["--rawdistmap", str(rawdistmap)]
    out = run(cmd).stdout
    mx = float(out.split()[0])
    p3 = float(re.search(r"3-norm:\s*([0-9.eE+-]+)", out).group(1))
    return mx, p3


def ssimulacra2(orig, dist):
    return float(run([tool("ssimulacra2"), str(orig), str(dist)]).stdout.strip())
