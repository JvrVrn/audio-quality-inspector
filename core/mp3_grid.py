"""MP3 Grid Contrast: finds the frame grid an earlier MP3 encode leaves in decoded audio.

An MP3 encoder quantises the coefficients of its hybrid filterbank (512-tap polyphase, 18-line
MDCT, alias butterflies) on a fixed 576-sample granule grid. Decoded to PCM and re-analysed with
the same filterbank at the same phase, most of those coefficients come back as nothing but 16-bit
rounding noise; at any other phase they don't. This module runs the exact layer III analysis
filterbank (long blocks) at every offset 0..575, counts the coefficients above 2 x the 16-bit
rounding-noise floor (the smaller of the L+R and M+S counts per granule), and scores each offset
as a robust z against its +-16 neighbours. A file that went through MP3 shows one offset with far
fewer active coefficients than its neighbours.

Decided in the wayfinder ticket "Prototype the MP3-grid quantisation feature" (see
.scratch/analyzer-precision/): one loudest clip-free stretch of SEARCH_SECONDS per decoded window,
count curves summed on absolute offsets across windows, k = 2, all bands.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from core.decoder import StereoWindow

GRANULE = 576
SEARCH_SECONDS = 0.25
NEIGHBOURS = 16
CONFIRM_SPAN = 48  # offsets counted around the first stretch's best offset in the others
FLOOR_K = 2.0
CLIP_LEVEL = 32766.0 / 32768.0
_NOISE16 = 2.0 ** -15 / np.sqrt(12)
_SUPPORT = 32 * 35 + 512  # input samples one granule's coefficients depend on

# FFmpeg's ff_mpa_enwindow: the ISO 11172-3 window D[0..256] x 65536 (the standard's values are
# exact multiples of 1/65536).
_ENWIN = np.array([
    0, -1, -1, -1, -1, -1, -1, -2, -2, -2, -2, -3, -3, -4, -4, -5, -5, -6, -7, -7, -8, -9, -10, -11,
    -13, -14, -16, -17, -19, -21, -24, -26, -29, -31, -35, -38, -41, -45, -49, -53, -58, -63, -68, -73,
    -79, -85, -91, -97, -104, -111, -117, -125, -132, -139, -147, -154, -161, -169, -176, -183, -190,
    -196, -202, -208, 213, 218, 222, 225, 227, 228, 228, 227, 224, 221, 215, 208, 200, 189, 177, 163,
    146, 127, 106, 83, 57, 29, -2, -36, -72, -111, -153, -197, -244, -294, -347, -401, -459, -519, -581,
    -645, -711, -779, -848, -919, -991, -1064, -1137, -1210, -1283, -1356, -1428, -1498, -1567, -1634,
    -1698, -1759, -1817, -1870, -1919, -1962, -2001, -2032, -2057, -2075, -2085, -2087, -2080, -2063,
    2037, 2000, 1952, 1893, 1822, 1739, 1644, 1535, 1414, 1280, 1131, 970, 794, 605, 402, 185, -45,
    -288, -545, -814, -1095, -1388, -1692, -2006, -2330, -2663, -3004, -3351, -3705, -4063, -4425,
    -4788, -5153, -5517, -5879, -6237, -6589, -6935, -7271, -7597, -7910, -8209, -8491, -8755, -8998,
    -9219, -9416, -9585, -9727, -9838, -9916, -9959, -9966, -9935, -9863, -9750, -9592, -9389, -9139,
    -8840, -8492, -8092, -7640, -7134, 6574, 5959, 5288, 4561, 3776, 2935, 2037, 1082, 70, -998, -2122,
    -3300, -4533, -5818, -7154, -8540, -9975, -11455, -12980, -14548, -16155, -17799, -19478, -21189,
    -22929, -24694, -26482, -28289, -30112, -31947, -33791, -35640, -37489, -39336, -41176, -43006,
    -44821, -46617, -48390, -50137, -51853, -53534, -55178, -56778, -58333, -59838, -61289, -62684,
    -64019, -65290, -66494, -67629, -68692, -69679, -70590, -71420, -72169, -72835, -73415, -73908,
    -74313, -74630, -74856, -74992, 75038,
], dtype=np.float64)


def _analysis_window() -> np.ndarray:
    d = np.zeros(512)
    for i in range(257):
        v = _ENWIN[i]
        d[i] = v
        if i & 63:
            v = -v
        if i:
            d[512 - i] = v
    return d / 65536.0 / 32.0  # C[i] = D[i] / 32


_C = _analysis_window()
_k = np.arange(64)
_i = np.arange(32)
_MPOLY = np.cos((2 * _i[:, None] + 1) * (_k[None, :] - 16) * np.pi / 64)  # (32, 64)
# window and cosine modulation in one (512, 32) matrix: sub[i] = sum_t x[-t] C[t] MPOLY[i, t mod 64]
_POLY = (_C[:, None] * _MPOLY.T[np.arange(512) % 64]).astype(np.float32)
_n = np.arange(36)
_kk = np.arange(18)
_MDCT_T = np.ascontiguousarray(
    (np.sin(np.pi / 36 * (_n + 0.5))[:, None]
     * np.cos(np.pi / 72 * (2 * _n[:, None] + 1 + 18) * (2 * _kk[None, :] + 1))).T
).astype(np.float32)  # (18 lines, 36 samples)
_ci = np.array([-0.6, -0.535, -0.33, -0.185, -0.095, -0.041, -0.0142, -0.0037])
_CS = (1 / np.sqrt(1 + _ci ** 2)).astype(np.float32)[:, None, None, None]
_CA = (_ci / np.sqrt(1 + _ci ** 2)).astype(np.float32)[:, None, None, None]
_ALIAS_SIGN = np.float32(-1.0)  # the encoder butterfly is the inverse of the decoder's (with granule-relative parity)


@dataclass
class GridResult:
    z: float        # robust z of the best offset against its +-16 neighbours
    offset: int     # absolute offset of the best granule phase, 0..575
    drop: float     # 1 - active count at the best offset / median count
    windows: int    # windows that contributed clip-free granules


def _subbands(x: np.ndarray, phase: int) -> np.ndarray:
    """x (ch, n) float32 -> polyphase subband samples (ch, frames, 32), one frame per 32 input
    samples, the newest sample of frame j being x[phase + 511 + 32 j]. Odd subbands are
    frequency-inverted on odd frames j; that matches the encoder only for granules that start on
    an odd frame, and _hybrid corrects the others."""
    w = sliding_window_view(x[:, phase:], 512, axis=1)[:, ::32, ::-1]
    sub = w @ _POLY
    sub[:, 1::2, 1::2] *= -1
    return sub


def _hybrid(sub: np.ndarray, starts: Optional[np.ndarray] = None,
            granule_parity: bool = True) -> np.ndarray:
    """Subband samples (ch, ns, 32) -> hybrid coefficients (long blocks) for every granule start
    n0 = 0..ns-36, or only the given starts, laid out lines-major: (18 lines, ch, g, 32 subbands).
    That layout keeps the alias butterflies on contiguous slices.

    The encoder inverts the odd samples of odd subbands within each granule, but _subbands
    inverts them on odd frames of the whole stretch. For a granule starting on an even frame the
    two disagree, so its odd-subband MDCT outputs are negated before the alias butterflies (the
    MDCT is linear, so this equals flipping the inversion parity). granule_parity=False skips that
    correction."""
    g = sub.shape[1] - 35
    if starts is None:
        v = np.stack([sub[:, j:j + g, :] for j in range(36)])
    else:
        v = np.stack([sub[:, starts + j, :] for j in range(36)])  # (36, ch, g, 32)
    y = (_MDCT_T @ v.reshape(36, -1)).reshape((18,) + v.shape[1:])
    if granule_parity:
        if starts is None:
            y[:, :, 0::2, 1::2] *= -1
        else:
            even = np.flatnonzero(np.asarray(starts) % 2 == 0)
            if len(even):
                y[:, :, even, 1::2] *= -1
    a = y[17:9:-1, ..., :-1].copy()  # line 17-i of band sb, i = 0..7
    b = y[0:8, ..., 1:].copy()       # line i of band sb+1
    y[17:9:-1, ..., :-1] = a * _CS + _ALIAS_SIGN * b * _CA
    y[0:8, ..., 1:] = b * _CS - _ALIAS_SIGN * a * _CA
    return y


def granule_coefficients(x: np.ndarray, offset: int, granules: np.ndarray) -> np.ndarray:
    """x (ch, n) float32 -> hybrid coefficients (ch, g, 576 lines in frequency order) of the
    granules whose coefficients start at x[offset + 576 k], for k in `granules`. Each granule must
    fit: offset + 576 k + _SUPPORT <= n. Only the subband frames those granules need are computed.

    The frames are laid out with granule i at position 38 i + (its real start frame's parity), so
    the inversion parity _subbands and _hybrid apply follows the real frame index."""
    phase = offset % 32
    real = offset // 32 + 18 * np.asarray(granules, dtype=np.int64)  # start frames of _subbands(x, phase)
    frames = (real[:, None] + np.arange(36)[None, :]).ravel()
    w = sliding_window_view(x[:, phase:], 512, axis=1)[:, ::32, ::-1]
    sub = w[:, frames] @ _POLY  # (ch, g * 36, 32)
    sub[:, frames % 2 == 1, 1::2] *= -1
    pos = 38 * np.arange(len(real)) + real % 2
    compact = np.zeros((x.shape[0], 38 * len(real) + 2, 32), dtype=sub.dtype)
    compact[:, (pos[:, None] + np.arange(36)[None, :]).ravel()] = sub
    y = _hybrid(compact, pos)  # (18, ch, g, 32)
    return np.transpose(y, (1, 2, 3, 0)).reshape(y.shape[1], y.shape[2], GRANULE)


_THRESHOLD: Optional[np.ndarray] = None


def _threshold() -> np.ndarray:
    """FLOOR_K x the 16-bit rounding-noise level of each hybrid line, shaped (18, 1, 32) to
    broadcast over (18, g, 32)."""
    global _THRESHOLD
    if _THRESHOLD is None:
        rng = np.random.default_rng(0)
        x = rng.standard_normal((1, 32 * 4000)).astype(np.float32)
        sub = _subbands(x, 0)
        # (18, 1, g, 32), one granule per 18; for white noise the inversion parity is statistically
        # irrelevant, and skipping the correction keeps the thresholds as tuned
        y = _hybrid(sub, np.arange(0, sub.shape[1] - 35, 18), granule_parity=False)
        std = y.astype(np.float64).std(axis=(1, 2))  # (18, 32)
        _THRESHOLD = (FLOOR_K * _NOISE16 * std).astype(np.float32)[:, None, :]
    return _THRESHOLD


def _offset_counts(x: np.ndarray, wanted: Optional[np.ndarray] = None) -> np.ndarray:
    """x (2, n). Mean active-coefficient count per granule at each offset 0..575 (relative to
    x[0]), NaN where no granule at that offset is clip-free or the offset isn't in `wanted`."""
    thr = _threshold()
    thr_ms = thr * np.float32(np.sqrt(2))  # |L+R| / sqrt(2) > thr
    x32 = np.ascontiguousarray(x, dtype=np.float32)
    out = np.full(GRANULE, np.nan)
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0)
    ccum = np.r_[0, np.cumsum(clipped)]
    n = x.shape[1]
    for p in range(32):
        qs = np.arange(18) if wanted is None else np.flatnonzero(wanted[p::32][:18])
        if len(qs) == 0:
            continue
        sub = _subbands(x32, p)
        g_all = sub.shape[1] - 35
        if g_all < 1:
            break
        n0 = np.arange(g_all)
        if wanted is not None:
            n0 = n0[np.isin(n0 % 18, qs)]
            if len(n0) == 0:
                continue
        y = _hybrid(sub, None if wanted is None else n0)  # (18, 2, g, 32)
        lr = (np.abs(y[:, 0]) > thr).sum(axis=(0, 2)) + (np.abs(y[:, 1]) > thr).sum(axis=(0, 2))
        ms = ((np.abs(y[:, 0] + y[:, 1]) > thr_ms).sum(axis=(0, 2))
              + (np.abs(y[:, 0] - y[:, 1]) > thr_ms).sum(axis=(0, 2)))
        cnt = np.minimum(lr, ms)
        lo = p + 32 * n0
        hi = np.minimum(p + 32 * (n0 + 35) + 512, n)
        ok = (ccum[hi] - ccum[lo]) == 0
        q = n0[ok] % 18
        sums = np.bincount(q, weights=cnt[ok], minlength=18)
        hits = np.bincount(q, minlength=18)
        for qq in qs:
            if hits[qq]:
                out[p + 32 * qq] = sums[qq] / hits[qq]
    return out


def _pick_stretch(x: np.ndarray, sample_rate: int, length: int) -> Tuple[int, float]:
    """Start and score of the loudest stretch of `length` samples (+ 1024) whose granule supports
    are mostly clip-free: loud masters clip after the MP3 decode, which erases the grid. The score
    is mean energy x clip-free share of granule supports."""
    n = x.shape[1]
    span = length + 1024
    energy = x[0].astype(np.float64) ** 2 + x[1].astype(np.float64) ** 2
    ecum = np.r_[0.0, np.cumsum(energy)]
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0)
    cc = np.r_[0, np.cumsum(clipped)]
    hop = int(0.25 * sample_rate)
    best, best_s = -1.0, 0
    for s in range(0, max(1, n - span + 1), hop):
        m = min(length, n - s)
        e = (ecum[s + m] - ecum[s]) / m
        gs = np.arange(s, s + m - _SUPPORT, GRANULE)
        clean = float(((cc[gs + _SUPPORT] - cc[gs]) == 0).mean()) if len(gs) else 0.0
        score = e * clean
        if score > best:
            best, best_s = score, s
    return best_s, best


def _z_at(c: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """Robust z of c[o] against its +-NEIGHBOURS circular neighbours, for the given offsets."""
    d = np.r_[np.arange(-NEIGHBOURS, 0), np.arange(1, NEIGHBOURS + 1)]
    nb = c[(offsets[:, None] + d[None, :]) % len(c)]
    med = np.median(nb, axis=1)
    mad = np.median(np.abs(nb - med[:, None]), axis=1)
    scale = np.maximum(1.4826 * mad, 0.05 * np.maximum(med, 1.0) / 10 + 1e-3)
    return (med - c[offsets]) / scale


def _filled(c: np.ndarray) -> np.ndarray:
    return np.nan_to_num(c, nan=float(np.nanmedian(c)))


def grid_contrast(
    windows: Sequence[StereoWindow],
    sample_rate: int,
    search_seconds: float = SEARCH_SECONDS,
    full_search_all: bool = False,
) -> Optional[GridResult]:
    """Grid Contrast over decoded stereo windows. None (Inconclusive) when no window has a
    clip-free granule to measure.

    Each window contributes its loudest clip-free stretch; the count curves are summed on
    absolute offsets. To fit the fast-mode budget only the best-scoring stretch is searched at
    all 576 offsets; the others are counted within +-CONFIRM_SPAN of the offset it finds, which
    covers every neighbour the z of the offsets near it needs. full_search_all searches every
    stretch at every offset (the prototype's method)."""
    length = int(search_seconds * sample_rate)
    stretches = []  # (score, absolute offset of seg[0] mod 576, seg)
    for w in windows:
        x = np.asarray(w.samples, dtype=np.float64)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < _SUPPORT + 32:
            continue
        s, score = _pick_stretch(x, sample_rate, length)
        stretches.append((score, (w.start + s) % GRANULE, x[:, s:s + length + 1024]))
    stretches.sort(key=lambda t: -t[0])

    if full_search_all:
        combined, used = np.zeros(GRANULE), 0
        for _, a, seg in stretches:
            c = _offset_counts(seg)
            if not np.all(np.isnan(c)):
                combined += np.roll(_filled(c), a)
                used += 1
        if not used:
            return None
        offsets = np.arange(GRANULE)
        z = _z_at(combined, offsets)
        o = int(np.argmax(z))
        drop = 1.0 - combined[o] / max(float(np.median(combined)), 1e-9)
        return GridResult(z=float(z[o]), offset=o, drop=float(drop), windows=used)

    first = None
    for i, (_, a, seg) in enumerate(stretches):
        c = _offset_counts(seg)
        if not np.all(np.isnan(c)):
            first = i
            combined = np.roll(_filled(c), a)
            break
    if first is None:
        return None
    o_star = int(np.argmax(_z_at(combined, np.arange(GRANULE))))
    region = (o_star + np.arange(-CONFIRM_SPAN, CONFIRM_SPAN + 1)) % GRANULE
    used = 1
    for _, a, seg in stretches[first + 1:]:
        wanted = np.zeros(GRANULE, bool)
        wanted[(region - a) % GRANULE] = True
        c = np.roll(_offset_counts(seg, wanted), a)[region]
        if np.all(np.isnan(c)):
            continue
        combined[region] += np.nan_to_num(c, nan=float(np.nanmedian(c)))
        used += 1
    # every +-NEIGHBOURS neighbour of these offsets lies inside the region
    inner = (o_star + np.arange(-(CONFIRM_SPAN - NEIGHBOURS), CONFIRM_SPAN - NEIGHBOURS + 1)) % GRANULE
    z = _z_at(combined, inner)
    j = int(np.argmax(z))
    o = int(inner[j])
    drop = 1.0 - combined[o] / max(float(np.median(combined[region])), 1e-9)
    return GridResult(z=float(z[j]), offset=o, drop=float(drop), windows=used)
