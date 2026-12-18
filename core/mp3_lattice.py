"""Requantisation lattice: tells an MP3 Upscale from a genuine MP3 by the last encode's values.

An MP3 decoder outputs t * q^(4/3) per hybrid coefficient (t a scalefactor/global-gain step on the
codec's 2^(1/4) ladder, q an integer), so on the container's own granule grid each band's values,
taken to the power 3/4, sit on a lattice t * integer. When the input was itself decoded from a
coarser MP3 aligned on the same grid, the band's nonzero values also sit, within the second
encode's rounding, on that earlier encode's coarser lattice. The share of eligible bands where
they do is the **hit**: genuine encodes score 0.00-0.03, Upscales 0.18-0.55 (median).

Decided in the wayfinder ticket "Prototype the requantisation lattice test for Upscales" (see
.scratch/analyzer-precision/): bands >= sfb 6, L/R or M/S per granule, a granule counts only if
>= 90 % of its bands fit, eligible bands have >= 6 nonzero values and max |q| >= 3, an earlier
lattice >= 2^(12/16) = 1.68x coarser. MPEG-1 sample rates only (32/44.1/48 kHz).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from core.decoder import StereoWindow
from core.mp3_grid import _SUPPORT, GRANULE, grid_contrast, granule_coefficients

# Scalefactor band edges of MPEG-1 layer III long blocks (ISO 11172-3 table B.8).
SFB_LONG = {
    44100: np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 52, 62, 74, 90, 110, 134, 162, 196, 238, 288, 342, 418, 576]),
    48000: np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 42, 50, 60, 72, 88, 106, 128, 156, 190, 230, 276, 330, 384, 576]),
    32000: np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 54, 66, 82, 102, 126, 156, 194, 240, 296, 364, 448, 550, 576]),
}

GRANULES = 150          # granules spread over the decoded windows (fast mode's budget)
# The container grid's phase in the decoder's pts-based window positions (48 when counted from the
# first output sample). Every MP3 of the tuning corpora sits there, LAME, FhG, Blade and untagged
# alike, so it is tried first and kept when its granules fit; at any other offset none fit.
DEFAULT_OFFSET = 1
PRIOR_MIN_GRANULES = 2
SEARCH_SECONDS = 0.1    # the container's own grid is strong (z 25-70): a short stretch finds it
SKIP_GRANULES = 2       # granules skipped at a window start (decoder start-up after a seek)
PHASE = 0.664           # the codec's steps are 2^((j + PHASE) * 3/16) in |coefficient|^(3/4) units
TOL = 0.08              # max residual of a band on its last-encode lattice
LADDER = 64             # ladder steps tried below a band's peak
PRUNE_VALUES = 3        # largest values of a band checked before the whole band
MAX_Q = 3000
FIRST_BAND = 6          # bands below ~1 kHz don't recover precisely enough
MAX_UNFIT = 0.1         # share of a granule's bands that may fail to fit (short blocks fail most)
MIN_NNZ = 6
MIN_QMAX = 3
MIN_DELTA, MAX_DELTA = 4, 48  # earlier step 2^(3 D / 16) x the last one
_SILENT = 1e-7


@dataclass
class LatticeResult:
    hit: float      # share of eligible bands whose values also sit on an earlier, coarser lattice
    eligible: int   # eligible bands (>= MIN_NNZ nonzero values, max |q| >= MIN_QMAX)
    granules: int   # granules whose bands fit the last encode's lattice
    offset: int     # absolute granule offset scanned, 0..575


def _fit(u: np.ndarray):
    """u (N, w) >= 0, one band per row. The ladder step t whose lattice t * integer holds every value
    of the row with max residual < TOL and, among those, the smallest RMS residual (the last
    encode's own lattice: an earlier coarser one fits only to ~0.5/ratio, exact sub-lattices with 8x
    the residual). Returns (ok (N,), t (N,), q (N, w)); t and q are 0 where not ok."""
    n_rows, w = u.shape
    big = -np.partition(-u, min(PRUNE_VALUES, w) - 1, axis=1)[:, :PRUNE_VALUES]  # largest values
    top = big.max(axis=1)
    j0 = np.floor(np.log2(np.maximum(top, 1e-30)) * 16 / 3 - PHASE) + 1
    t = 2.0 ** ((j0[:, None] - np.arange(LADDER)[None, :] + PHASE) * 3 / 16)  # (N, LADDER)
    cand = top[:, None] / t <= MAX_Q
    # Any lattice that holds the whole band holds its largest values: prune on those first.
    for v in big.T:
        rv = v[:, None] / t
        cand &= np.abs(rv - np.round(rv)) < TOL
    rows, cols = np.nonzero(cand)
    rms = np.full((n_rows, LADDER), np.inf)
    if len(rows):
        r = u[rows] / t[rows, cols][:, None]
        e = np.abs(r - np.round(r))
        good = e.max(axis=1) < TOL
        rms[rows[good], cols[good]] = np.sqrt((e[good] ** 2).mean(axis=1))
    k = np.argmin(rms, axis=1)
    ok = np.isfinite(rms[np.arange(n_rows), k])
    tb = np.where(ok, t[np.arange(n_rows), k], 0.0)
    q = np.where(ok[:, None], np.round(u / np.where(ok, tb, 1.0)[:, None]), 0.0)
    return ok, tb, q


_RHO = 2.0 ** (3 * np.arange(MIN_DELTA, MAX_DELTA + 1) / 16)


def _on_coarser_lattice(u: np.ndarray, t: np.ndarray, q: np.ndarray) -> np.ndarray:
    """u, q (E, w), t (E,). Whether some earlier step t * rho (rho >= 2^(12/16)) holds every nonzero
    value within the second encode's rounding (0.5 / rho + 0.02) with a nonzero multiple."""
    lim = 0.5 / _RHO + 0.02
    # The band's peak is nonzero, so it must fit too: prune the (band, step) pairs on it first.
    rt = u.max(axis=1)[:, None] / (t[:, None] * _RHO[None, :])  # (E, D)
    nt = np.round(rt)
    rows, cols = np.nonzero((nt >= 1) & (np.abs(rt - nt) <= lim[None, :]))
    out = np.zeros(u.shape[0], bool)
    if len(rows):
        r = u[rows] / (t[rows] * _RHO[cols])[:, None]
        n = np.round(r)
        good = ((n >= 1) & (np.abs(r - n) <= lim[cols][:, None])) | ~(q[rows] > 0)
        out[rows[good.all(axis=1)]] = True
    return out


def _granule_picks(windows: Sequence[StereoWindow], offset: int, granules: int):
    """(window index, relative offset, granule indices) spread evenly over the windows' granules."""
    avail = []
    for i, w in enumerate(windows):
        x = w.samples
        if x.ndim != 2 or x.shape[0] != 2:
            continue
        rel = (offset - w.start) % GRANULE
        n = (x.shape[1] - rel - _SUPPORT) // GRANULE + 1  # granules that fit
        if n > SKIP_GRANULES:
            avail.append((i, rel, np.arange(SKIP_GRANULES, n)))
    total = sum(len(a[2]) for a in avail)
    if total == 0:
        return []
    picks = []
    for i, rel, ks in avail:
        m = max(1, int(round(granules * len(ks) / total))) if total > granules else len(ks)
        idx = np.unique(np.linspace(0, len(ks) - 1, min(m, len(ks))).round().astype(int))
        picks.append((i, rel, ks[idx]))
    return picks


def _container_offset(windows: Sequence[StereoWindow], sample_rate: int) -> int:
    """The container's granule offset from the Grid Contrast's zero-count search on one short
    stretch of the first window that has a clip-free one; None when none has."""
    for w in windows:
        g = grid_contrast([w], sample_rate, search_seconds=SEARCH_SECONDS)
        if g is not None:
            return g.offset
    return None


def lattice_scan(
    windows: Sequence[StereoWindow],
    sample_rate: int,
    granules: int = GRANULES,
    offset: Optional[int] = None,
) -> Optional[LatticeResult]:
    """The lattice hit of decoded MP3 audio, scanned on its own granule grid: `offset` when given,
    else DEFAULT_OFFSET when at least PRIOR_MIN_GRANULES of its granules fit, else the offset
    _container_offset finds. None when the sample rate has no long-block table here or no window
    holds a granule."""
    sfb = SFB_LONG.get(int(sample_rate))
    if sfb is None:
        return None
    if offset is not None:
        return _scan(windows, sfb, offset, granules)
    prior = _scan(windows, sfb, DEFAULT_OFFSET, granules)
    if prior is not None and prior.granules >= PRIOR_MIN_GRANULES:
        return prior
    found = _container_offset(windows, sample_rate)
    if found is None or found == DEFAULT_OFFSET:
        return prior
    return _scan(windows, sfb, found, granules)


def _scan(windows: Sequence[StereoWindow], sfb: np.ndarray, offset: int, granules: int) -> Optional[LatticeResult]:
    picks = _granule_picks(windows, offset, granules)
    if not picks:
        return None
    h = np.concatenate(
        [granule_coefficients(np.ascontiguousarray(windows[i].samples, dtype=np.float32), rel, ks)
         for i, rel, ks in picks], axis=1,
    ).astype(np.float64)  # (2, G, 576)
    n_gran = h.shape[1]
    dom = np.stack([np.abs(h), np.abs(np.stack([h[0] + h[1], h[0] - h[1]]) / np.sqrt(2))]) ** 0.75  # (2 dom, 2 ch, G, 576)

    bands = range(FIRST_BAND, len(sfb) - 1)
    present = np.zeros((2, 2, n_gran, len(bands)), bool)
    fits = np.zeros_like(present)
    fitted = []  # per band: (u, fits, t, q) over rows (dom, ch, G)
    for b_i, b in enumerate(bands):
        u = dom[..., sfb[b]:sfb[b + 1]].reshape(-1, sfb[b + 1] - sfb[b])
        ok, t, q = _fit(u)
        pres = u.max(axis=1) > _SILENT
        present[..., b_i] = pres.reshape(2, 2, n_gran)
        fits[..., b_i] = (ok & pres).reshape(2, 2, n_gran)
        fitted.append((u, ok & pres, t, q))

    n_fit = fits.sum(axis=(1, 3))                       # (dom, G)
    n_fail = (present & ~fits).sum(axis=(1, 3))
    score = n_fit - 2 * n_fail
    use_ms = score[1] > score[0]                        # L/R wins ties, as in the prototype
    chosen = np.where(use_ms, 1, 0)
    g_idx = np.arange(n_gran)
    fail_c = n_fail[chosen, g_idx]
    pres_c = (n_fit + n_fail)[chosen, g_idx]
    granule_ok = (pres_c > 0) & (fail_c <= MAX_UNFIT * pres_c)

    eligible = hits = 0
    for u, ok, t, q in fitted:
        w = u.shape[1]
        u4, ok4 = u.reshape(2, 2, n_gran, w), ok.reshape(2, 2, n_gran)
        t4, q4 = t.reshape(2, 2, n_gran), q.reshape(2, 2, n_gran, w)
        sel = ok4[chosen, :, g_idx] & granule_ok[:, None]  # (G, ch)
        uu, tt, qq = u4[chosen, :, g_idx][sel], t4[chosen, :, g_idx][sel], q4[chosen, :, g_idx][sel]
        elig = ((qq > 0).sum(axis=1) >= MIN_NNZ) & (qq.max(axis=1, initial=0) >= MIN_QMAX)
        if elig.any():
            eligible += int(elig.sum())
            hits += int(_on_coarser_lattice(uu[elig], tt[elig], qq[elig]).sum())
    return LatticeResult(hit=hits / eligible if eligible else 0.0, eligible=eligible,
                         granules=int(granule_ok.sum()), offset=int(offset))
