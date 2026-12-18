"""AAC Grid Contrast: finds the frame grid an earlier AAC encode leaves in decoded audio.

An AAC encoder quantises the coefficients of a 2048-point MDCT (hop 1024) on a fixed frame grid.
The MDCT is an orthogonal lapped transform, so decoded audio re-analysed with the same window at
the same phase comes back as the quantised spectrum: every coefficient the encoder zeroed is
nothing but 16-bit rounding noise. At any other phase it isn't. This module runs the long-block
MDCT at every offset 0..1023 with both window shapes AAC uses (sine, which iTunes uses, and KBD
alpha = 4, which FFmpeg uses; each misses the other's grid), counts the coefficients above
2 x the rounding-noise floor and scores each offset as a robust z against its +-16 neighbours.
A file that went through AAC shows one offset with far fewer active coefficients.

Decided in the wayfinder ticket "Prototype the AAC-grid variant" (see .scratch/analyzer-precision/,
the prototype's budget config): one loudest, nearly clip-free stretch per decoded window; 1 frame
searched at every offset on the mid channel; candidates confirmed with min(L+R, M+S) counts on the
next 2 frames of every window, and z taken from those confirm counts only (the search counts alone
let genuine short files reach z 5.9).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np
import scipy.fft as _sf
from numpy.lib.stride_tricks import sliding_window_view

from core.decoder import StereoWindow

N = 1024            # hop; one frame is 2N samples
FRAME = 2 * N
NEIGHBOURS = 16
SEARCH_FRAMES = 1   # frames searched at every offset, per window
CONFIRM_FRAMES = 2  # frames after those on which the candidates are counted
CANDIDATES = 3      # best offsets of the summed search curve, per shape
STRETCH_HOP = 4410  # samples between the candidate stretch starts
CLEAN_POWER = 4.0   # stretch score = energy x clip-free share ** CLEAN_POWER
CLIP_LEVEL = 32766.0 / 32768.0
_NOISE16 = 2.0 ** -15 / np.sqrt(12)
_THR = np.float32(2.0 * _NOISE16)  # k = 2; the orthonormal MDCT keeps white noise's std per line
_THR_MS = _THR * np.float32(np.sqrt(2))


def _sine_window() -> np.ndarray:
    n = np.arange(FRAME)
    return np.sin(np.pi / FRAME * (n + 0.5))


def _kbd_window(alpha: float = 4.0) -> np.ndarray:
    k = np.kaiser(N + 1, np.pi * alpha)
    c = np.cumsum(k)
    half = np.sqrt(c[:N] / c[N])
    return np.r_[half, half[::-1]]


SHAPES = ("sine", "kbd")
_WIN = {"sine": _sine_window(), "kbd": _kbd_window()}

# The MDCT as TDAC folding plus a DCT-IV: folded[m] = sA[m] w[iA[m]] x[iA[m]] - w[iB[m]] x[iB[m]].
_H = N // 2
_m = np.arange(N)
_iA = np.where(_m < _H, N + _H - 1 - _m, _m - _H)
_sA = np.where(_m < _H, -1.0, 1.0)
_iB = np.where(_m < _H, N + _H + _m, N - 1 - (_m - _H))
_WA = {k: (_sA * v[_iA]).astype(np.float32)[:, None] for k, v in _WIN.items()}
_WB = {k: (-v[_iB]).astype(np.float32)[:, None] for k, v in _WIN.items()}
_DSCALE = np.float32(np.sqrt(2.0 / N) / 2)  # scipy's unnormalised DCT-IV -> orthonormal MDCT


@dataclass
class AacGridResult:
    z: float        # robust z of the best frame offset against its +-16 neighbours
    offset: int     # absolute offset of the best frame phase, 0..1023
    shape: str      # window shape of that offset: "sine" or "kbd"
    drop: float     # 1 - active count at the best offset / median of its neighbours
    windows: int    # windows that had a stretch to measure


def _mdct(ga: np.ndarray, gb: np.ndarray, shape: str) -> np.ndarray:
    """Gathered rows iA / iB (N, frames) -> orthonormal MDCT coefficients (N, frames)."""
    v = ga * _WA[shape]
    v += gb * _WB[shape]
    return _sf.dct(v, type=4, axis=0, workers=1, overwrite_x=True) * _DSCALE


def _rows_all_offsets(xc: np.ndarray, base: int) -> Tuple[np.ndarray, np.ndarray]:
    """Rows iA / iB of the frames starting at base + o for o = 0..N-1, as (N, N) arrays."""
    g = sliding_window_view(xc[base:base + FRAME + N - 1], N)
    return g[_iA], g[_iB]


def _rows_at(xc: np.ndarray, starts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    return xc[starts[None, :] + _iA[:, None]], xc[starts[None, :] + _iB[:, None]]


def _counts_lrms(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    lr = np.count_nonzero(np.abs(left) > _THR, axis=0) + np.count_nonzero(np.abs(right) > _THR, axis=0)
    ms = (np.count_nonzero(np.abs(left + right) > _THR_MS, axis=0)
          + np.count_nonzero(np.abs(left - right) > _THR_MS, axis=0))
    return np.minimum(lr, ms)


def _robust_z(c: np.ndarray) -> np.ndarray:
    """Robust z of every c[o] against its +-NEIGHBOURS circular neighbours."""
    d = np.r_[np.arange(-NEIGHBOURS, 0), np.arange(1, NEIGHBOURS + 1)]
    nb = c[(np.arange(len(c))[:, None] + d[None, :]) % len(c)]
    med = np.median(nb, axis=1)
    mad = np.median(np.abs(nb - med[:, None]), axis=1)
    scale = np.maximum(1.4826 * mad, 0.05 * np.maximum(med, 1.0) / 10 + 1e-3)
    return (med - c) / scale


def _centre_z(comb: np.ndarray) -> Tuple[float, float]:
    """z and drop of the centre of a (2 NEIGHBOURS + 1) count curve against the rest."""
    nb = np.r_[comb[:NEIGHBOURS], comb[NEIGHBOURS + 1:]]
    med = float(np.median(nb))
    mad = float(np.median(np.abs(nb - med)))
    scale = max(1.4826 * mad, 0.05 * max(med, 1.0) / 10 + 1e-3)
    return (med - float(comb[NEIGHBOURS])) / scale, 1.0 - float(comb[NEIGHBOURS]) / max(med, 1e-9)


def _pick_stretch(x: np.ndarray, length: int) -> Tuple[int, float]:
    """Start and score of the loudest stretch of `length` (+ FRAME) samples, weighted by its
    clip-free frame share ** CLEAN_POWER: a short stretch must be nearly clip-free, or the grid
    offset may have no frame to measure."""
    n = x.shape[1]
    span = length + FRAME
    energy = x[0] * x[0] + x[1] * x[1]
    ecum = np.r_[0.0, np.cumsum(energy, dtype=np.float64)]
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0)
    cc = np.r_[0, np.cumsum(clipped)]
    ss = np.arange(0, max(1, n - span + 1), STRETCH_HOP)
    m = np.minimum(span, n - ss)
    e = (ecum[ss + m] - ecum[ss]) / m
    fs = ss[:, None] + np.arange(0, max(1, span - FRAME), 64)[None, :]
    valid = fs + FRAME <= n
    fs = np.minimum(fs, n - FRAME)
    clean_frames = ((cc[fs + FRAME] - cc[fs]) == 0) & valid
    clean = clean_frames.sum(1) / np.maximum(valid.sum(1), 1)
    score = e * clean ** CLEAN_POWER
    j = int(np.argmax(score))
    return int(ss[j]), float(score[j])


def aac_grid_contrast(
    windows: Sequence[StereoWindow],
    sample_rate: int,
    search_windows: Optional[int] = None,
) -> Optional[AacGridResult]:
    """AAC Grid Contrast over decoded stereo windows. None (Inconclusive) when no window has a
    clip-free frame to measure.

    Every window contributes its loudest, nearly clip-free stretch. The search_windows loudest of
    them (all when None) are searched on one frame at every offset with both window shapes, and
    the curves are summed on absolute offsets. The candidates, per shape, are the CANDIDATES best
    offsets of the sum plus each searched window's best. Each candidate and its +-NEIGHBOURS
    neighbours are then counted with min(L+R, M+S) on the next CONFIRM_FRAMES frames of every
    window, and z comes from those counts only. AAC frames are 1024 samples at every sample
    rate, so sample_rate is not needed; it is kept for symmetry with the MP3 scan."""
    del sample_rate
    need = (SEARCH_FRAMES + CONFIRM_FRAMES) * N + FRAME
    picked: List[Tuple[float, int, np.ndarray, np.ndarray]] = []
    for w in windows:
        x = np.asarray(w.samples, dtype=np.float32)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + N:
            continue
        s, score = _pick_stretch(x, need - FRAME)
        seg = np.ascontiguousarray(x[:, s:s + need])
        clipped = (np.abs(seg) >= CLIP_LEVEL).any(axis=0)
        picked.append((score, w.start + s, seg, np.r_[0, np.cumsum(clipped)]))
    if not picked:
        return None
    picked.sort(key=lambda t: -t[0])
    searched = picked if search_windows is None else picked[:search_windows]

    summed = {sh: np.zeros(N) for sh in SHAPES}
    cand = {sh: set() for sh in SHAPES}
    any_search = False
    for _, a, seg, cc in searched:
        mid = seg[0] + seg[1]
        for f in range(SEARCH_FRAMES):
            base = f * N
            if base + FRAME + N - 1 > seg.shape[1]:
                break
            st = base + np.arange(N)
            ok = (cc[st + FRAME] - cc[st]) == 0
            if not ok.any():
                continue
            any_search = True
            ga, gb = _rows_all_offsets(mid, base)
            for sh in SHAPES:
                c = np.count_nonzero(np.abs(_mdct(ga, gb, sh)) > _THR_MS, axis=0).astype(np.float64)
                c = np.where(ok, c, np.nan)
                c = np.roll(np.nan_to_num(c, nan=float(np.nanmedian(c))), a % N)
                summed[sh] += c
                cand[sh].add(int(np.argmax(_robust_z(c))))
    if not any_search:
        return None

    d = np.arange(-NEIGHBOURS, NEIGHBOURS + 1)
    for sh in SHAPES:
        z = _robust_z(summed[sh])
        for _ in range(CANDIDATES):
            o = int(np.argmax(z))
            cand[sh].add(o)
            z[(o + d) % N] = -np.inf

    frames = SEARCH_FRAMES + np.arange(CONFIRM_FRAMES)
    best: Optional[Tuple[float, str, int, float]] = None
    for sh in SHAPES:
        lst = sorted(cand[sh])
        offs = np.concatenate([(o + d) % N for o in lst])
        tot = np.zeros(len(offs))
        hit = np.zeros(len(offs))
        for _, a, seg, cc in picked:
            starts = (frames[:, None] * N + ((offs - a) % N)[None, :]).ravel()
            k = np.tile(np.arange(len(offs)), len(frames))
            keep = starts + FRAME <= seg.shape[1]
            starts, k = starts[keep], k[keep]
            if not len(starts):
                continue
            ok = (cc[starts + FRAME] - cc[starts]) == 0
            if not ok.any():
                continue
            starts, k = starts[ok], k[ok]
            c = _counts_lrms(_mdct(*_rows_at(seg[0], starts), sh), _mdct(*_rows_at(seg[1], starts), sh))
            tot += np.bincount(k, weights=c, minlength=len(offs))
            hit += np.bincount(k, minlength=len(offs))
        if not hit.any():
            continue
        curve = np.where(hit > 0, tot / np.maximum(hit, 1), np.nan)
        curve = np.nan_to_num(curve, nan=float(np.nanmedian(curve)))
        for o, comb in zip(lst, curve.reshape(len(lst), -1)):
            zc, drop = _centre_z(comb)
            if best is None or zc > best[0]:
                best = (zc, sh, o, drop)
    if best is None:
        return None
    return AacGridResult(z=float(best[0]), offset=best[2], shape=best[1], drop=float(best[3]),
                         windows=len(picked))
