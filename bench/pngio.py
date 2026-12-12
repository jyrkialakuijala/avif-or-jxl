"""Minimal 8/16-bit RGB PNG I/O that preserves the cICP (coding-independent code points) chunk.

Writing is done by hand so that we control exactly which color metadata the encoders see.
Reading uses OpenCV (fast for 8192x4096x16-bit); cICP is parsed separately.
"""
import struct
import zlib

import cv2
import numpy as np

PNG_SIG = b"\x89PNG\r\n\x1a\n"

# cICP tuples: (colour primaries, transfer characteristics, matrix coefficients, full range)
CICP_BT2100_PQ = (9, 16, 0, 1)
CICP_SRGB = (1, 13, 0, 1)


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path, img: np.ndarray, cicp=None, level: int = 3) -> None:
    """img: HxWx3 uint8 or uint16 array in RGB order."""
    assert img.ndim == 3 and img.shape[2] == 3, img.shape
    h, w, _ = img.shape
    if img.dtype == np.uint16:
        depth, raw = 16, img.astype(">u2").view(np.uint8).reshape(h, w * 6)
    elif img.dtype == np.uint8:
        depth, raw = 8, img.reshape(h, w * 3)
    else:
        raise TypeError(img.dtype)
    rows = np.empty((h, raw.shape[1] + 1), np.uint8)
    rows[:, 0] = 0  # filter type None; files are intermediates, size does not matter much
    rows[:, 1:] = raw
    out = [PNG_SIG, _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, 2, 0, 0, 0))]
    if cicp is not None:
        out.append(_chunk(b"cICP", bytes(cicp)))
    out.append(_chunk(b"IDAT", zlib.compress(rows.tobytes(), level)))
    out.append(_chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(b"".join(out))


def read_cicp(path):
    """Returns the cICP tuple of a PNG file, or None."""
    with open(path, "rb") as f:
        if f.read(8) != PNG_SIG:
            raise ValueError(f"not a PNG: {path}")
        while True:
            hdr = f.read(8)
            if len(hdr) < 8:
                return None
            n, tag = struct.unpack(">I4s", hdr)
            if tag == b"cICP":
                return tuple(f.read(4))
            if tag == b"IDAT":
                return None
            f.seek(n + 4, 1)


def read_png(path) -> np.ndarray:
    """Returns HxWx3 RGB uint8/uint16 (alpha dropped)."""
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise IOError(f"cannot read {path}")
    if img.ndim == 2:
        img = np.repeat(img[:, :, None], 3, axis=2)
    return np.ascontiguousarray(img[:, :, 2::-1])
