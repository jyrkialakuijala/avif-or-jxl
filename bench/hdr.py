"""Scene-linear -> display-referred renditions (BT.2100 PQ for HDR, sRGB for the SDR anchor)."""
import numpy as np

# SMPTE ST 2084 constants
_M1, _M2 = 2610 / 16384, 2523 / 4096 * 128
_C1, _C2, _C3 = 3424 / 4096, 2413 / 4096 * 32, 2392 / 4096 * 32

REC709_TO_REC2020 = np.array([
    [0.6274040, 0.3292820, 0.0433136],
    [0.0690970, 0.9195400, 0.0113612],
    [0.0163916, 0.0880132, 0.8955950],
])
REC709_LUMA = np.array([0.2126, 0.7152, 0.0722])

DIFFUSE_WHITE_NITS = 203.0  # ITU-R BT.2408 reference white
PEAK_NITS = 1000.0  # typical HDR10 mastering peak
MIDDLE_GREY_NITS = 0.18 * DIFFUSE_WHITE_NITS


def pq_encode(nits):
    y = np.clip(np.asarray(nits, np.float64) / 10000.0, 0.0, 1.0) ** _M1
    return ((_C1 + _C2 * y) / (1.0 + _C3 * y)) ** _M2


def pq_decode(e):
    p = np.clip(np.asarray(e, np.float64), 0.0, 1.0) ** (1.0 / _M2)
    return 10000.0 * (np.maximum(p - _C1, 0.0) / (_C2 - _C3 * p)) ** (1.0 / _M1)


def srgb_oetf(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def bt2390_eetf(e, peak_nits=PEAK_NITS):
    """ITU-R BT.2390 EETF in the PQ domain, mapping a 10000-nit source range to `peak_nits`.
    Identity below the knee (~400 nits for a 1000-nit target), Hermite roll-off above."""
    max_lum = float(pq_encode(peak_nits))
    ks = 1.5 * max_lum - 0.5
    e = np.clip(e, 0.0, 1.0)
    t = (e - ks) / (1.0 - ks)
    t2, t3 = t * t, t * t * t
    p = (2 * t3 - 3 * t2 + 1) * ks + (t3 - 2 * t2 + t) * (1.0 - ks) + (-2 * t3 + 3 * t2) * max_lum
    return np.where(e < ks, e, p)


def exposure_scale(lin709: np.ndarray) -> float:
    """Scale factor (scene units -> nits) mapping the log-average luminance to middle grey."""
    y = lin709 @ REC709_LUMA
    y = y[np.isfinite(y) & (y > 0)]
    key = float(np.exp(np.mean(np.log(np.maximum(y, 1e-6)))))
    return MIDDLE_GREY_NITS / key


def render_pq(lin709: np.ndarray, scale: float) -> np.ndarray:
    """Scene-linear Rec.709 -> BT.2100 PQ (Rec.2020 primaries), 16-bit. Hue-preserving roll-off on max(RGB)."""
    nits = np.maximum(np.nan_to_num(lin709.astype(np.float32) * np.float32(scale)) @ REC709_TO_REC2020.T.astype(np.float32), 0)
    m = np.max(nits, axis=2)
    pq_m = pq_encode(np.minimum(m, 10000.0))
    mapped = pq_decode(bt2390_eetf(pq_m))
    gain = np.where(m > 1e-9, mapped / np.maximum(m, 1e-9), 1.0).astype(np.float32)
    out = pq_encode(nits * gain[:, :, None])
    return np.round(out * 65535.0).astype(np.uint16)


def render_sdr(lin709: np.ndarray, scale: float, bits: int = 8) -> np.ndarray:
    """Scene-linear Rec.709 -> sRGB, diffuse white = 1.0, soft shoulder above 0.8 (hue preserving)."""
    rel = np.maximum(np.nan_to_num(lin709.astype(np.float32) * np.float32(scale / DIFFUSE_WHITE_NITS)), 0)
    m = np.max(rel, axis=2)
    knee = 0.8
    over = np.maximum(m - knee, 0)
    mapped = np.where(m <= knee, m, knee + (1 - knee) * over / (over + (1 - knee)))
    gain = np.where(m > 1e-9, mapped / np.maximum(m, 1e-9), 1.0)
    out = srgb_oetf(rel * gain[:, :, None])
    maxv = (1 << bits) - 1
    return np.round(out * maxv).astype(np.uint8 if bits == 8 else np.uint16)
