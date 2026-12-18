"""Throwaway prototype for the wayfinder ticket "Prototype the AAC-grid variant".

Measures an AAC-grid contrast on decoded PCM: the AAC long-block MDCT (2048-point, hop 1024,
sine or KBD alpha=4 window) at every offset 0..1023. For each offset it counts the coefficients
above k x the 16-bit rounding-noise floor (min of the L/R and M/S counts per frame), then scores
each offset as a robust z against its +-16 neighbours, like core/mp3_grid.py. The MLT is an
orthogonal lapped transform, so at the encoder's phase the decoded audio re-analyses into the
quantised spectrum, and every coefficient the encoder zeroed comes back as rounding noise.

Not part of the app. Usage:
  .venv/Scripts/python.exe tests/proto_aac_grid.py --file path/to/track.flac
  .venv/Scripts/python.exe tests/proto_aac_grid.py corpus corpus_holdout [--jobs 8] [--only aac]
Writes tests/test_samples/<corpus>/aac_grid_results[_suffix].csv.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SAMPLES = ROOT / "tests" / "test_samples"

from core.decoder import decode_audio  # noqa: E402
from core.mp3_grid import grid_contrast  # noqa: E402

N = 1024            # hop; frame = 2N
FRAME = 2 * N
NEIGH = 16
CLIP_LEVEL = 32766.0 / 32768.0
_NOISE16 = 2.0 ** -15 / np.sqrt(12)
KS = tuple(float(v) for v in os.environ.get("AAC_KS", "2").split(","))
SEARCH_S = float(os.environ.get("AAC_SEARCH_S", "0.25"))
WINDOWS = os.environ.get("AAC_WINDOWS", "sine,kbd").split(",")


def sine_window() -> np.ndarray:
    n = np.arange(FRAME)
    return np.sin(np.pi / FRAME * (n + 0.5))


def kbd_window(alpha: float = 4.0) -> np.ndarray:
    k = np.kaiser(N + 1, np.pi * alpha)
    c = np.cumsum(k)
    half = np.sqrt(c[:N] / c[N])
    return np.r_[half, half[::-1]]


WIN = {"sine": sine_window(), "kbd": kbd_window()}
_n = np.arange(FRAME)
_PRE = np.exp(-1j * np.pi * _n / FRAME)                                   # e^{-i pi n / 2N}
_POST = np.exp(-1j * np.pi * (0.5 + N / 2) * (np.arange(N) + 0.5) / N)    # phase of n0


def mdct_frames_slow(frames: np.ndarray, win: np.ndarray) -> np.ndarray:
    """frames (..., 2N) -> MDCT coefficients (..., N): X[k] = sum x[n] w[n] cos(pi/N (n + 1/2 +
    N/2)(k + 1/2)). Scaled so white noise of std s gives coefficients of std ~ s (orthonormal)."""
    z = frames * (win * _PRE).astype(np.complex64)
    f = np.fft.fft(z, axis=-1)[..., :N]
    return (np.real(f * _POST) * np.sqrt(2.0 / N)).astype(np.float32)


import scipy.fft as _sf  # noqa: E402

_H = N // 2
_nn = np.arange(_H)
_D4_PRE = np.exp(-1j * np.pi * (4 * _nn + 1) / (4 * N)).astype(np.complex64)
_D4_POST = (np.exp(-1j * np.pi * _nn / N) * np.sqrt(2.0 / N)).astype(np.complex64)


def mdct_frames(frames: np.ndarray, win: np.ndarray) -> np.ndarray:
    """Same as mdct_frames_slow (to ~1e-6), via TDAC folding and an N/2-point complex FFT."""
    z = frames * win.astype(np.float32)
    a, b, c, d = z[..., :_H], z[..., _H:N], z[..., N:N + _H], z[..., N + _H:]
    v = np.concatenate([-c[..., ::-1] - d, a - b[..., ::-1]], axis=-1)
    t = (v[..., 0::2] + 1j * v[..., ::-1][..., 0::2]) * _D4_PRE
    y = _sf.fft(t, axis=-1, workers=1) * _D4_POST
    out = np.empty(v.shape, np.float32)
    out[..., 0::2] = y.real
    out[..., ::-1][..., 0::2] = -y.imag
    return out


_THR: dict = {}


def threshold(win_name: str, k: float) -> np.ndarray:
    """k x the 16-bit rounding-noise level of each MDCT line (measured on white noise)."""
    key = (win_name, k)
    if key not in _THR:
        rng = np.random.default_rng(0)
        x = rng.standard_normal(FRAME * 600).astype(np.float32)
        fr = x.reshape(-1, FRAME)
        y = mdct_frames(fr, WIN[win_name])
        _THR[key] = (k * _NOISE16 * y.std(axis=0)).astype(np.float32)
    return _THR[key]


def offset_counts(x: np.ndarray, win_name: str, ks=KS, wanted=None) -> dict:
    """x (2, n). Mean active-coefficient count per frame at each offset 0..1023 relative to x[0],
    keyed by k (and band name if bands given). NaN where no clip-free frame sits at that offset."""
    n = x.shape[1]
    win = WIN[win_name]
    starts = np.arange(0, n - FRAME + 1)
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0)
    cc = np.r_[0, np.cumsum(clipped)]
    ok = (cc[starts + FRAME] - cc[starts]) == 0
    starts = starts[ok]
    if wanted is not None:
        starts = starts[wanted[starts % N]]
    out = {}
    sums = {kk: np.zeros(N) for kk in ks}
    hits = np.zeros(N)
    x32 = x.astype(np.float32)
    views = [sliding_window_view(x32[c], FRAME) for c in range(2)]
    chunk = 1024
    for i in range(0, len(starts), chunk):
        s = starts[i:i + chunk]
        L = mdct_frames(views[0][s], win)
        R = mdct_frames(views[1][s], win)
        for kk in ks:
            thr = threshold(win_name, kk)
            thr_ms = thr * np.float32(np.sqrt(2))
            lr = (np.abs(L) > thr).sum(-1) + (np.abs(R) > thr).sum(-1)
            ms = (np.abs(L + R) > thr_ms).sum(-1) + (np.abs(L - R) > thr_ms).sum(-1)
            cnt = np.minimum(lr, ms)
            sums[kk] += np.bincount(s % N, weights=cnt, minlength=N)
        hits += np.bincount(s % N, minlength=N)
    for kk in ks:
        c = np.full(N, np.nan)
        m = hits > 0
        c[m] = sums[kk][m] / hits[m]
        out[kk] = c
    return out


# ---------------------------------------------------------------- fast block scan (budget mode)
# Fold + DCT-IV input as row gathers from a (FRAME, N) sliding view G[j, o] = x[base + j + o]:
# one block gives the MDCT of the frames starting at base + o for all offsets o at once.
_m = np.arange(N)
_iA = np.where(_m < _H, N + _H - 1 - _m, _m - _H)
_sA = np.where(_m < _H, -1.0, 1.0)
_iB = np.where(_m < _H, N + _H + _m, N - 1 - (_m - _H))
_re_m, _im_m = 2 * np.arange(_H), N - 1 - 2 * np.arange(_H)
_IDX = np.stack([_iA[_re_m], _iB[_re_m], _iA[_im_m], _iB[_im_m]])          # (4, H)
_SGN = np.stack([_sA[_re_m], -np.ones(_H), _sA[_im_m], -np.ones(_H)])
_WW = {k: (_SGN * v[_IDX]).astype(np.float32)[:, :, None] for k, v in WIN.items()}
_PREc = _D4_PRE[:, None]
_POSTc = _D4_POST[:, None]
_THR1 = np.float32(2 * _NOISE16)  # orthonormal MDCT: white noise keeps its std per line


def _block(xc: np.ndarray, base: int, shapes, cols=None) -> dict:
    """{shape: complex (H, n_cols)}: real part = X[2n], -imag = X[N-1-2n] of the frame starting
    at base + o, for o in cols (default all 0..N-1)."""
    G = sliding_window_view(xc[base:base + FRAME + N - 1], N)
    g = G[_IDX] if cols is None else G[:, cols][_IDX]
    out = {}
    for wn in shapes:
        W = _WW[wn]
        t = np.empty(g.shape[1:], np.complex64)
        t.real = g[0] * W[0] + g[1] * W[1]
        t.imag = g[2] * W[2] + g[3] * W[3]
        t *= _PREc
        out[wn] = _sf.fft(t, axis=0, workers=1) * _POSTc
    return out


def _cnt(y, th):
    return (np.abs(y.real) > th).sum(0) + (np.abs(y.imag) > th).sum(0)


def block_counts(seg: np.ndarray, frames: int, shapes, k: float = 2.0, cols=None) -> dict:
    """seg (2, n) float32, n >= frames*N + FRAME - 1. Mean min(LR, MS) active count at each
    offset in cols (relative to seg[0]) over `frames` frames; NaN where every frame clips."""
    th = np.float32(k / 2.0) * _THR1
    thm = th * np.float32(np.sqrt(2))
    clipped = (np.abs(seg) >= CLIP_LEVEL).any(axis=0)
    cc = np.r_[0, np.cumsum(clipped)]
    oc = np.arange(N) if cols is None else np.asarray(cols)
    sums = {wn: np.zeros(len(oc)) for wn in shapes}
    hits = np.zeros(len(oc))
    for f in range(frames):
        base = f * N
        if base + FRAME + N - 1 > seg.shape[1]:
            break
        st = base + oc
        ok = (cc[st + FRAME] - cc[st]) == 0
        if not ok.any():
            continue
        L = _block(seg[0], base, shapes, cols)
        R = _block(seg[1], base, shapes, cols)
        for wn in shapes:
            lr = _cnt(L[wn], th) + _cnt(R[wn], th)
            ms = _cnt(L[wn] + R[wn], thm) + _cnt(L[wn] - R[wn], thm)
            sums[wn] += np.where(ok, np.minimum(lr, ms), 0)
        hits += ok
    out = {}
    for wn in shapes:
        c = np.full(len(oc), np.nan)
        c[hits > 0] = sums[wn][hits > 0] / hits[hits > 0]
        out[wn] = c
    return out


def budget2(stereo, sr, search_frames: int, confirm_frames: int, n_cand: int = 3) -> dict:
    """Search both shapes at all offsets with search_frames frames on the loudest stretch; keep
    the n_cand best offsets per shape; count each candidate and its +-NEIGH neighbours on the
    other windows' loudest stretches with confirm_frames frames; z of the combined curve.
    One stretch of confirm length is picked per window; the search uses the start of the best."""
    need_s = search_frames * N + FRAME
    need_c = max(confirm_frames, search_frames) * N + FRAME
    picked = []
    for w in stereo:
        x = np.asarray(w.samples, dtype=np.float32)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + N:
            continue
        s, score = pick_stretch(x, need_c - FRAME)
        picked.append((score, w.start + s, x[:, s:s + need_c]))
    if not picked:
        return {}
    picked.sort(key=lambda t: -t[0])
    _, a0, seg0 = picked[0]
    curves = block_counts(seg0[:, :need_s], search_frames, WINDOWS)
    out = {}
    d = np.arange(-NEIGH, NEIGH + 1)
    cands = {}
    for wn in WINDOWS:
        c = curves[wn]
        if np.all(np.isnan(c)):
            continue
        c = np.roll(np.nan_to_num(c, nan=float(np.nanmedian(c))), a0 % N)
        z = robust_z(c)
        out[f"c_{wn}_z1"] = round(float(np.max(z)), 2)
        zz = z.copy()
        lst = []
        for _ in range(n_cand):
            o = int(np.argmax(zz))
            lst.append(o)
            zz[(o + d) % N] = -np.inf
        cands[wn] = (lst, c)
    combs = {wn: [c[(o + d) % N].copy() for o in lst] for wn, (lst, c) in cands.items()}
    used = 1
    for _, a, seg in picked[1:]:
        got = False
        for wn, (lst, c) in cands.items():
            offs = np.concatenate([(o + d) % N for o in lst])
            cc_ = block_counts(seg, confirm_frames, (wn,), cols=(offs - a) % N)[wn]
            if np.all(np.isnan(cc_)):
                continue
            got = True
            cc_ = np.nan_to_num(cc_, nan=float(np.nanmedian(cc_))).reshape(len(lst), -1)
            for i in range(len(lst)):
                combs[wn][i] += cc_[i]
        used += got
    best = None
    for wn, (lst, c) in cands.items():
        for o, comb in zip(lst, combs[wn]):
            nb = np.r_[comb[:NEIGH], comb[NEIGH + 1:]]
            med = np.median(nb)
            mad = np.median(np.abs(nb - med))
            scale = max(1.4826 * mad, 0.05 * max(med, 1.0) / 10 + 1e-3)
            zc = (med - comb[NEIGH]) / scale
            if best is None or zc > best[0]:
                best = (zc, wn, o, 1 - comb[NEIGH] / max(med, 1e-9))
    if best:
        out.update(c_z=round(float(best[0]), 2), c_shape=best[1], c_off=best[2], c_used=used,
                   c_drop=round(float(best[3]), 4))
    return out


def budget3(stereo, sr, search_frames: int, confirm_frames: int, n_cand: int = 3) -> dict:
    """Like budget2, but every window is searched (search_frames frames, both shapes, all
    offsets) and the curves are summed on absolute offsets. Candidates: the n_cand best of the
    summed curve per shape plus each window's best per shape. Each candidate and its +-NEIGH
    neighbours are then counted on frames search_frames..confirm_frames of every window."""
    need = max(confirm_frames, search_frames) * N + FRAME
    picked = []
    for w in stereo:
        x = np.asarray(w.samples, dtype=np.float32)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + N:
            continue
        s, score = pick_stretch(x, need - FRAME)
        picked.append((w.start + s, x[:, s:s + need]))
    if not picked:
        return {}
    d = np.arange(-NEIGH, NEIGH + 1)
    summed = {wn: np.zeros(N) for wn in WINDOWS}
    cand = {wn: set() for wn in WINDOWS}
    out = {}
    for a, seg in picked:
        cur = block_counts(seg[:, :search_frames * N + FRAME], search_frames, WINDOWS)
        for wn in WINDOWS:
            c = cur[wn]
            if np.all(np.isnan(c)):
                continue
            c = np.roll(np.nan_to_num(c, nan=float(np.nanmedian(c))), a % N)
            summed[wn] += c
            cand[wn].add(int(np.argmax(robust_z(c))))
    for wn in WINDOWS:
        z = robust_z(summed[wn])
        out[f"s_{wn}_z1"] = round(float(np.max(z)), 2)
        zz = z.copy()
        for _ in range(n_cand):
            o = int(np.argmax(zz))
            cand[wn].add(o)
            zz[(o + d) % N] = -np.inf
    best = None
    extra = confirm_frames - search_frames
    for wn in WINDOWS:
        lst = sorted(cand[wn])
        combs = [summed[wn][(o + d) % N].copy() for o in lst]
        if extra > 0:
            offs = np.concatenate([(o + d) % N for o in lst])
            for a, seg in picked:
                sub = seg[:, search_frames * N:]
                aa = a + search_frames * N
                cc_ = block_counts(sub, extra, (wn,), cols=(offs - aa) % N)[wn]
                if np.all(np.isnan(cc_)):
                    continue
                cc_ = np.nan_to_num(cc_, nan=float(np.nanmedian(cc_))).reshape(len(lst), -1)
                for i in range(len(lst)):
                    combs[i] += cc_[i]
        for o, comb in zip(lst, combs):
            nb = np.r_[comb[:NEIGH], comb[NEIGH + 1:]]
            med = np.median(nb)
            mad = np.median(np.abs(nb - med))
            scale = max(1.4826 * mad, 0.05 * max(med, 1.0) / 10 + 1e-3)
            zc = (med - comb[NEIGH]) / scale
            if best is None or zc > best[0]:
                best = (zc, wn, o, 1 - comb[NEIGH] / max(med, 1e-9))
    if best:
        out.update(c_z=round(float(best[0]), 2), c_shape=best[1], c_off=best[2], c_used=len(picked),
                   c_drop=round(float(best[3]), 4))
    return out


# ---------------------------------------------------------------- DCT-IV scan (budget4)
_WA = {k: (_sA * v[_iA]).astype(np.float32)[:, None] for k, v in WIN.items()}
_WB = {k: (-v[_iB]).astype(np.float32)[:, None] for k, v in WIN.items()}
_DSCALE = np.float32(np.sqrt(2.0 / N) / 2)  # scipy's unnormalised DCT-IV -> orthonormal MDCT
SEARCH = os.environ.get("AAC_SEARCH", "m")   # m: mid channel only; full: min(LR, MS)
CNEIGH = int(os.environ.get("AAC_CNEIGH", str(NEIGH)))


def _gather_rows(xc: np.ndarray, base: int):
    """(N, N) rows iA / iB of frames starting at base + o, o = 0..N-1 (contiguous columns)."""
    G = sliding_window_view(xc[base:base + FRAME + N - 1], N)
    return G[_iA], G[_iB]


def _gather_cols(xc: np.ndarray, starts: np.ndarray):
    return xc[starts[None, :] + _iA[:, None]], xc[starts[None, :] + _iB[:, None]]


def _mdct4(ga, gb, wn):
    v = ga * _WA[wn]
    v += gb * _WB[wn]
    return _sf.dct(v, type=4, axis=0, workers=1, overwrite_x=True) * _DSCALE


def _counts_lrms(L, R, th):
    thm = th * np.float32(np.sqrt(2))
    lr = np.count_nonzero(np.abs(L) > th, axis=0) + np.count_nonzero(np.abs(R) > th, axis=0)
    ms = (np.count_nonzero(np.abs(L + R) > thm, axis=0)
          + np.count_nonzero(np.abs(L - R) > thm, axis=0))
    return np.minimum(lr, ms)


def budget4(stereo, sr, search_frames: int, confirm_frames: int, n_cand: int = 3) -> dict:
    """Search every window's loudest clip-free stretch (search_frames frames at all 1024 offsets,
    both shapes; mid channel only unless AAC_SEARCH=full), sum the curves on absolute offsets and
    take candidates (n_cand best of the sum per shape + each window's best). If confirm_frames,
    re-count each candidate and its +-CNEIGH neighbours with min(LR, MS) on the next
    confirm_frames frames of every window (not the searched ones) and score z on those counts
    only; otherwise score z on the summed search curve."""
    th = _THR1
    need = (search_frames + confirm_frames) * N + FRAME
    picked = []
    for w in stereo:
        x = np.asarray(w.samples, dtype=np.float32)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + N:
            continue
        s, score = pick_stretch(x, need - FRAME)
        seg = x[:, s:s + need]
        clipped = (np.abs(seg) >= CLIP_LEVEL).any(axis=0)
        picked.append((score, w.start + s, seg, np.r_[0, np.cumsum(clipped)]))
    if not picked:
        return {}
    picked.sort(key=lambda t: -t[0])
    search_set = [p[1:] for p in picked[:int(os.environ.get("AAC_SEARCH_WIN", "99"))]]
    picked = [p[1:] for p in picked]
    summed = {wn: np.zeros(N) for wn in WINDOWS}
    cand = {wn: set() for wn in WINDOWS}
    out = {}
    for a, seg, cc in search_set:
        for f in range(search_frames):
            base = f * N
            if base + FRAME + N - 1 > seg.shape[1]:
                break
            st = base + np.arange(N)
            ok = (cc[st + FRAME] - cc[st]) == 0
            if not ok.any():
                continue
            if SEARCH == "m":
                ga, gb = _gather_rows(seg[0] + seg[1], base)
            else:
                la, lb = _gather_rows(seg[0], base)
                ra, rb = _gather_rows(seg[1], base)
            for wn in WINDOWS:
                if SEARCH == "m":
                    c = np.count_nonzero(np.abs(_mdct4(ga, gb, wn)) > th * np.float32(np.sqrt(2)), axis=0)
                else:
                    c = _counts_lrms(_mdct4(la, lb, wn), _mdct4(ra, rb, wn), th)
                c = np.where(ok, c, np.nan)
                c = np.roll(np.nan_to_num(c, nan=float(np.nanmedian(c))), a % N)
                summed[wn] += c
                cand[wn].add(int(np.argmax(robust_z(c))))
    d = np.arange(-CNEIGH, CNEIGH + 1)
    for wn in WINDOWS:
        z = robust_z(summed[wn])
        out[f"s_{wn}_z1"] = round(float(np.max(z)), 2)
        zz = z.copy()
        for _ in range(n_cand):
            o = int(np.argmax(zz))
            cand[wn].add(o)
            zz[(o + np.arange(-NEIGH, NEIGH + 1)) % N] = -np.inf
    best = None
    for wn in WINDOWS:
        lst = sorted(cand[wn])
        if confirm_frames:
            offs = np.concatenate([(o + d) % N for o in lst])
            tot = np.zeros(len(offs))
            hit = np.zeros(len(offs))
            for a, seg, cc in picked:
                cols = (offs - a) % N
                fr = search_frames + np.arange(confirm_frames)
                starts = (fr[:, None] * N + cols[None, :]).ravel()
                starts = starts[starts + FRAME <= seg.shape[1]]
                if not len(starts):
                    continue
                ok = (cc[starts + FRAME] - cc[starts]) == 0
                if not ok.any():
                    continue
                L = _mdct4(*_gather_cols(seg[0], starts), wn)
                R = _mdct4(*_gather_cols(seg[1], starts), wn)
                c = _counts_lrms(L, R, th)
                k = np.tile(np.arange(len(offs)), len(starts) // len(offs) + 1)[:len(starts)]
                tot += np.bincount(k[ok], weights=c[ok], minlength=len(offs))
                hit += np.bincount(k[ok], minlength=len(offs))
            curve = np.where(hit > 0, tot / np.maximum(hit, 1), np.nan)
            if np.all(np.isnan(curve)):
                continue
            curve = np.nan_to_num(curve, nan=float(np.nanmedian(curve)))
            combs = curve.reshape(len(lst), -1)
        else:
            combs = [summed[wn][(o + d) % N] for o in lst]
        for o, comb in zip(lst, combs):
            nb = np.r_[comb[:CNEIGH], comb[CNEIGH + 1:]]
            med = np.median(nb)
            mad = np.median(np.abs(nb - med))
            scale = max(1.4826 * mad, 0.05 * max(med, 1.0) / 10 + 1e-3)
            zc = (med - comb[CNEIGH]) / scale
            if best is None or zc > best[0]:
                best = (zc, wn, o, 1 - comb[CNEIGH] / max(med, 1e-9))
    if best:
        out.update(c_z=round(float(best[0]), 2), c_shape=best[1], c_off=best[2], c_used=len(picked),
                   c_drop=round(float(best[3]), 4))
    return out


def robust_z(c: np.ndarray) -> np.ndarray:
    d = np.r_[np.arange(-NEIGH, 0), np.arange(1, NEIGH + 1)]
    idx = (np.arange(len(c))[:, None] + d[None, :]) % len(c)
    nb = c[idx]
    med = np.nanmedian(nb, axis=1)
    mad = np.nanmedian(np.abs(nb - med[:, None]), axis=1)
    scale = np.maximum(1.4826 * mad, 0.05 * np.maximum(med, 1.0) / 10 + 1e-3)
    return (med - c) / scale


def best_two(z: np.ndarray):
    zz = np.nan_to_num(z, nan=-np.inf)
    o1 = int(np.argmax(zz))
    z2 = zz.copy()
    for d in range(-NEIGH, NEIGH + 1):
        z2[(o1 + d) % len(z)] = -np.inf
    o2 = int(np.argmax(z2))
    return o1, float(zz[o1]), o2, float(z2[o2])


CLEAN_POW = float(os.environ.get("AAC_CLEAN_POW", "4"))


def pick_stretch(x: np.ndarray, length: int):
    """Loudest stretch of `length` (+ FRAME) samples, weighted by (clip-free frame share)^4:
    a short search stretch must be nearly clip-free, or the grid offset may have no frame."""
    n = x.shape[1]
    span = length + FRAME
    energy = x[0].astype(np.float32) ** 2 + x[1].astype(np.float32) ** 2
    ecum = np.r_[0.0, np.cumsum(energy, dtype=np.float64)]
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0)
    cc = np.r_[0, np.cumsum(clipped)]
    hop = max(N, int(os.environ.get('AAC_HOP', '4410')))
    ss = np.arange(0, max(1, n - span + 1), hop)
    m = np.minimum(span, n - ss)
    e = (ecum[ss + m] - ecum[ss]) / m
    fs = ss[:, None] + np.arange(0, max(1, span - FRAME), 64)[None, :]
    valid = fs + FRAME <= n
    fs = np.minimum(fs, n - FRAME)
    cl = ((cc[fs + FRAME] - cc[fs]) == 0) & valid
    clean = cl.sum(1) / np.maximum(valid.sum(1), 1)
    score = e * clean ** CLEAN_POW
    j = int(np.argmax(score))
    return int(ss[j]), float(score[j])


CONFIRM = 48
BUDGET = os.environ.get("AAC_BUDGET")  # "search_s,confirm_s": full search on one stretch, confirm the rest


def _pick(stereo, length):
    picked = []
    for w in stereo:
        x = np.asarray(w.samples, dtype=np.float64)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + 64:
            continue
        s, score = pick_stretch(x, length)
        picked.append((score, w.start + s, x, s))
    picked.sort(key=lambda t: -t[0])
    return picked


def budget_scan(stereo, sr, search_s: float, confirm_s: float, k: float = 2.0) -> dict:
    """What a core/ version would do: both window shapes searched at all 1024 offsets on the
    loudest stretch only; the better shape is then counted on the other windows' stretches within
    +-CONFIRM offsets of the offset it found."""
    picked = _pick(stereo, int(search_s * sr))
    if not picked:
        return {}
    _, a0, x0, s0 = picked[0]
    seg0 = x0[:, s0:s0 + int(search_s * sr) + FRAME]
    best = None
    out = {}
    for wn in WINDOWS:
        c = offset_counts(seg0, wn, ks=(k,))[k]
        if np.all(np.isnan(c)):
            continue
        c = np.roll(np.nan_to_num(c, nan=float(np.nanmedian(c))), a0 % N)
        z = robust_z(c)
        o = int(np.argmax(z))
        out[f"b_{wn}_z1"] = round(float(z[o]), 2)
        if best is None or z[o] > best[0]:
            best = (float(z[o]), wn, o, c)
    if best is None:
        return out
    _, wn, o, comb = best
    region = (o + np.arange(-CONFIRM, CONFIRM + 1)) % N
    used = 1
    clen = int(confirm_s * sr)
    for _, a, x, _s in picked[1:]:
        s, _sc = pick_stretch(x, clen)
        seg = x[:, s:s + clen + FRAME]
        a = (a - _s + s)  # absolute start of seg
        wanted = np.zeros(N, bool)
        wanted[(region - a) % N] = True
        c = np.roll(offset_counts(seg, wn, ks=(k,), wanted=wanted)[k], a % N)[region]
        if np.all(np.isnan(c)):
            continue
        comb[region] += np.nan_to_num(c, nan=float(np.nanmedian(c)))
        used += 1
    inner = (o + np.arange(-(CONFIRM - NEIGH), CONFIRM - NEIGH + 1)) % N
    z = robust_z(comb)[inner]
    j = int(np.argmax(z))
    oo = int(inner[j])
    out.update(b_shape=wn, b_z=round(float(z[j]), 2), b_off=oo, b_used=used,
               b_drop=round(float(1 - comb[oo] / max(float(np.median(comb[region])), 1e-9)), 4))
    return out


def analyse(path: Path, mode: str = "fast", search_s: float = SEARCH_S) -> dict:
    t0 = time.perf_counter()
    stereo: list = []
    _, sr, _ = decode_audio(Path(path), mode=mode, stereo_out=stereo)
    t_dec = time.perf_counter() - t0
    res = {"sr": sr, "decode_s": round(t_dec, 3), "n_win": len(stereo)}
    length = int(search_s * sr)
    if os.environ.get("AAC_B2") or os.environ.get("AAC_B3") or os.environ.get("AAC_B4"):
        fn = budget4 if os.environ.get("AAC_B4") else budget3 if os.environ.get("AAC_B3") else budget2
        fs, fc, nc = (int(v) for v in (os.environ.get("AAC_B4") or os.environ.get("AAC_B3") or os.environ["AAC_B2"]).split(","))
        t1 = time.perf_counter()
        res.update(fn(stereo, sr, fs, fc, nc))
        res["scan_s"] = round(time.perf_counter() - t1, 3)
        if os.environ.get("AAC_MP3"):
            t2 = time.perf_counter()
            g = grid_contrast(stereo, sr)
            res["mp3_s"] = round(time.perf_counter() - t2, 3)
            res["mp3_z"] = round(g.z, 2) if g else None
        return res
    if BUDGET:
        ss, cs = (float(v) for v in BUDGET.split(","))
        t1 = time.perf_counter()
        res.update(budget_scan(stereo, sr, ss, cs))
        res["scan_s"] = round(time.perf_counter() - t1, 3)
        return res
    t1 = time.perf_counter()
    comb: dict = {}
    rms = []
    picked = []
    for w in stereo:
        x = np.asarray(w.samples, dtype=np.float64)
        if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < FRAME + 64:
            continue
        s, _ = pick_stretch(x, length)
        seg = x[:, s:s + length + FRAME]
        picked.append((w.start + s, seg))
        rms.append(20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12))
    for wn in WINDOWS:
        for a, seg in picked:
            for kk, c in offset_counts(seg, wn).items():
                if np.all(np.isnan(c)):
                    continue
                c = np.nan_to_num(c, nan=float(np.nanmedian(c)))
                comb[(wn, kk)] = comb.get((wn, kk), 0) + np.roll(c, a % N)
    res["scan_s"] = round(time.perf_counter() - t1, 3)
    res["used"] = len(picked)
    res["rms_db_min"] = round(min(rms), 1) if rms else None
    for (wn, kk), c in comb.items():
        z = robust_z(c)
        o1, z1, o2, z2 = best_two(z)
        tag = f"{wn}_k{kk:g}"
        res[f"{tag}_z"] = round(z1, 2)
        res[f"{tag}_off"] = o1
        res[f"{tag}_z2"] = round(z2, 2)
        res[f"{tag}_off2"] = o2
        res[f"{tag}_drop"] = round(float(1 - c[o1] / max(np.median(c), 1e-9)), 4)
    # the best of both window shapes: what a rule would use
    for kk in KS:
        zs = [res.get(f"{wn}_k{kk:g}_z") for wn in WINDOWS if f"{wn}_k{kk:g}_z" in res]
        if zs:
            res[f"best_k{kk:g}_z"] = max(zs)
    if os.environ.get("AAC_MP3"):
        t2 = time.perf_counter()
        g = grid_contrast(stereo, sr)
        res["mp3_s"] = round(time.perf_counter() - t2, 3)
        res["mp3_z"] = round(g.z, 2) if g else None
    return res


def _job(args):
    corpus, rel, mode = args
    try:
        r = analyse(SAMPLES / corpus / rel, mode=mode)
        r["error"] = ""
    except Exception as e:  # noqa: BLE001
        r = {"error": repr(e)}
    r["file"] = rel
    return corpus, r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpora", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--mode", default="fast")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument("--only", help="comma-separated substrings of the file path or chain")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    if a.file:
        res = analyse(Path(a.file), mode=a.mode)
        for k, v in res.items():
            print(f"{k:18s} {v}")
        return
    from multiprocessing import Pool
    jobs, meta = [], {}
    for corpus in a.corpora:
        rows = list(csv.DictReader(open(SAMPLES / corpus / "results.csv", encoding="utf-8")))
        rows = [r for r in rows if not r["file"].startswith("_sources/")]
        if a.only:
            keys = a.only.split(",")
            rows = [r for r in rows if any(k in r["file"] or k in r["chain"] for k in keys)]
        for r in rows:
            meta[(corpus, r["file"])] = r
            jobs.append((corpus, r["file"], a.mode))
    out: dict = {c: [] for c in a.corpora}
    t0 = time.time()
    with Pool(a.jobs) as pool:
        for i, (corpus, r) in enumerate(pool.imap_unordered(_job, jobs, chunksize=2), 1):
            m = meta[(corpus, r["file"])]
            p = "fast" if a.mode == "fast" else "deep"
            row = {"file": r["file"], "expected": m["expected"], "chain": m["chain"],
                   "cat": m[f"{p}_cat"], "score": m[f"{p}_score"], "cutoff": m[f"{p}_cutoff_khz"],
                   "mp3_grid_z": m.get(f"{p}_grid_z", ""),
                   **{k: v for k, v in r.items() if k != "file"}}
            out[corpus].append(row)
            if i % 25 == 0:
                print(f"{i}/{len(jobs)}  {time.time() - t0:.0f}s", flush=True)
    for corpus, rows in out.items():
        keys: list = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        rows.sort(key=lambda r: r["file"])
        name = f"aac_grid_results_{a.mode}{a.suffix}.csv"
        with open(SAMPLES / corpus / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(rows)
        print("wrote", SAMPLES / corpus / name)


if __name__ == "__main__":
    main()
