"""Throwaway prototype for the wayfinder ticket "Prototype the MP3-grid quantisation feature".

Measures an MP3-grid contrast on decoded PCM: the exact MPEG-1 layer III analysis filterbank
(512-tap polyphase, 18-line MDCT with sine window, alias butterflies; long blocks only), run at
every offset 0..575. For each offset it counts the hybrid coefficients above k x the 16-bit
rounding-noise floor (min of L/R and M/S counts per granule), then scores each offset as a robust z
against the median of its +-16 neighbours. A file that went through MP3 shows one offset with far
fewer active coefficients than its neighbours.

Not part of the app. Usage:
  .venv/Scripts/python.exe tests/proto_mp3_grid.py corpus corpus_holdout [--jobs 12] [--limit N]
  .venv/Scripts/python.exe tests/proto_mp3_grid.py --file path/to/track.flac
Writes tests/test_samples/<corpus>/grid_results.csv.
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

import av
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SAMPLES = Path(__file__).resolve().parent / "test_samples"

# FFmpeg's ff_mpa_enwindow: the ISO 11172-3 synthesis window D[0..256] x 65536 (exact: the
# standard's 9-digit table values are multiples of 1/65536). Extracted from PyAV's avcodec DLL.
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
-74313, -74630, -74856, -74992, 75038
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


C = _analysis_window()
_k = np.arange(64)
_i = np.arange(32)
MPOLY = np.cos((2 * _i[:, None] + 1) * (_k[None, :] - 16) * np.pi / 64)  # (32, 64)
_n = np.arange(36)
_kk = np.arange(18)
MDCT = (np.sin(np.pi / 36 * (_n + 0.5))[:, None]
        * np.cos(np.pi / 72 * (2 * _n[:, None] + 1 + 18) * (2 * _kk[None, :] + 1)))  # (36, 18)
_ci = np.array([-0.6, -0.535, -0.33, -0.185, -0.095, -0.041, -0.0142, -0.0037])
CS = 1 / np.sqrt(1 + _ci ** 2)
CA = _ci / np.sqrt(1 + _ci ** 2)
ALIAS_SIGN = -1  # encoder butterfly = inverse of the decoder's; -1 measured best (z 29 vs 16 for +1 or none)

NOISE16 = 2.0 ** -15 / np.sqrt(12)
KS = (1.0, 2.0, 4.0)
BAND_EDGES_HZ = (6000.0, 16000.0)  # bands: low < 6 kHz, mid 6-16 kHz, high > 16 kHz
NEIGH = 16


def polyphase(x: np.ndarray, phase: int) -> np.ndarray:
    """x (ch, n) float64 -> subband samples (ch, frames, 32), one frame per 32 input samples,
    the newest sample of frame j being x[phase + 511 + 32 j]."""
    w = sliding_window_view(x[:, phase:], 512, axis=1)[:, ::32, ::-1]  # X[i] = x[t - i]
    z = w * C
    y = z.reshape(z.shape[0], z.shape[1], 8, 64).sum(axis=2)
    return y @ MPOLY.T


def hybrid(s: np.ndarray, alias_sign: int = ALIAS_SIGN) -> np.ndarray:
    """Subband samples (ch, ns, 32) -> hybrid coefficients for every granule start n0 = 0..ns-36,
    shape (ch, ns-35, 32, 18) (long blocks)."""
    s = s.copy()
    s[:, 1::2, 1::2] *= -1  # frequency inversion of odd subbands
    v = sliding_window_view(s, 36, axis=1)  # (ch, ns-35, 32, 36)
    xr = v @ MDCT
    a = xr[..., :-1, ::-1][..., :8].copy()  # line 17-i of band sb
    b = xr[..., 1:, :8].copy()              # line i of band sb+1
    xr[..., :-1, 17 - np.arange(8)] = a * CS + alias_sign * b * CA
    xr[..., 1:, :8] = b * CS - alias_sign * a * CA
    return xr


_NOISE_STD = None


def noise_std() -> np.ndarray:
    """Std of each hybrid line (32, 18) for unit white noise at the input."""
    global _NOISE_STD
    if _NOISE_STD is None:
        rng = np.random.default_rng(0)
        x = rng.standard_normal((1, 32 * 4000))
        h = hybrid(polyphase(x, 0))[:, ::18]
        _NOISE_STD = h.std(axis=(0, 1))
    return _NOISE_STD


BAND_NAMES = ("all", "low", "mid", "high")


def _band_matrix(sr: int) -> np.ndarray:
    lines = np.arange(576)
    freq = (lines + 0.5) * sr / 1152.0
    m = np.zeros((576, 4), dtype=np.float32)
    m[:, 0] = 1
    m[:, 1] = freq < BAND_EDGES_HZ[0]
    m[:, 2] = (freq >= BAND_EDGES_HZ[0]) & (freq < BAND_EDGES_HZ[1])
    m[:, 3] = freq >= BAND_EDGES_HZ[1]
    return m


CLIP_MASK = os.environ.get("GRID_CLIP_MASK", "1") == "1"
CLIP_LEVEL = 32766.0 / 32768.0


def offset_counts(x: np.ndarray, sr: int) -> dict:
    """x (2, n). Returns {(k, band): mean active count per granule over L+R or M+S (whichever is
    smaller per granule), shape (576,)}, offset o = phase + 32 * (n0 mod 18)."""
    bm = _band_matrix(sr)
    thr = {k: (k * NOISE16 * noise_std()).reshape(576).astype(np.float32) for k in KS}
    out = {(k, b): np.full(576, np.nan) for k in KS for b in BAND_NAMES}
    mdct32 = MDCT.astype(np.float32)
    # granules whose analysis support touches a clipped sample are dropped: clipping after the
    # MP3 decode (loud masters written to 16-bit) spreads broadband error over that support.
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0) if CLIP_MASK else np.zeros(x.shape[1], bool)
    ccum = np.r_[0, np.cumsum(clipped)]
    for p in range(32):
        sub = polyphase(x, p).astype(np.float32)  # (2, ns, 32)
        sub[:, 1::2, 1::2] *= -1
        v = sliding_window_view(sub, 36, axis=1)  # (2, g, 32, 36)
        g = v.shape[1]
        xr = (np.ascontiguousarray(v).reshape(-1, 36) @ mdct32).reshape(2, g, 32, 18)
        a = xr[..., :-1, ::-1][..., :8].copy()
        b = xr[..., 1:, :8].copy()
        xr[..., :-1, 17 - np.arange(8)] = a * CS + ALIAS_SIGN * b * CA
        xr[..., 1:, :8] = b * CS - ALIAS_SIGN * a * CA
        xr = xr.reshape(2, g, 576)
        h = np.empty((4, g, 576), dtype=np.float32)
        h[0] = np.abs(xr[0])
        h[1] = np.abs(xr[1])
        h[2] = np.abs(xr[0] + xr[1]) * np.float32(1 / np.sqrt(2))
        h[3] = np.abs(xr[0] - xr[1]) * np.float32(1 / np.sqrt(2))
        for k in KS:
            c = (h > thr[k]).astype(np.float32) @ bm  # (4, g, 4 bands)
            cnt = np.minimum(c[0] + c[1], c[2] + c[3])  # (g, 4)
            n0 = np.arange(g)
            lo = p + 32 * n0
            hi = np.minimum(p + 32 * (n0 + 35) + 512, x.shape[1])
            ok = (ccum[hi] - ccum[lo]) == 0
            for q in range(min(18, g)):
                sel = cnt[q::18][ok[q::18]]
                if len(sel) == 0:
                    continue
                m = sel.mean(axis=0)
                for bi, bname in enumerate(BAND_NAMES):
                    out[(k, bname)][p + 32 * q] = m[bi]
    return out


def robust_z(c: np.ndarray) -> np.ndarray:
    n = len(c)
    idx = (np.arange(n)[:, None] + np.r_[np.arange(-NEIGH, 0), np.arange(1, NEIGH + 1)][None, :]) % n
    nb = c[idx]
    med = np.median(nb, axis=1)
    mad = np.median(np.abs(nb - med[:, None]), axis=1)
    scale = np.maximum(1.4826 * mad, 0.05 * np.maximum(med, 1.0) / 10 + 1e-3)
    return (med - c) / scale


def best_two(z: np.ndarray) -> tuple[int, float, int, float]:
    if np.all(np.isnan(z)):
        return 0, float("nan"), 0, float("nan")
    o1 = int(np.nanargmax(z))
    zz = z.copy()
    for d in range(-NEIGH, NEIGH + 1):
        zz[(o1 + d) % len(z)] = -np.inf
    o2 = int(np.nanargmax(zz))
    return o1, float(z[o1]), o2, float(zz[o2])


# --------------------------------------------------------------------------- decoding / windows
def load_stereo(path: Path) -> tuple[np.ndarray, int]:
    with av.open(str(path)) as c:
        st = c.streams.audio[0]
        sr = st.rate
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=sr)
        chunks = []
        for fr in c.decode(st):
            for r in rs.resample(fr):
                chunks.append(r.to_ndarray())
        for r in rs.resample(None):
            chunks.append(r.to_ndarray())
    return np.concatenate(chunks, axis=1).astype(np.float64), sr


def pick_stretches(x: np.ndarray, sr: int, search_s: float, n_windows: int = 3) -> list[int]:
    """Start sample of the loudest search_s stretch inside each ~10 s window at 20/50/75 % (the
    app's fast-mode windows); a whole short file is one window."""
    n = x.shape[1]
    L = int(search_s * sr)
    if n <= L + 1024:
        return [0]
    fracs = (0.20, 0.50, 0.75) if n_windows == 3 else tuple(np.linspace(0.05, 0.95, n_windows))
    win = int(10 * sr)
    starts = []
    if n < 45 * sr:
        spans = [(0, n)]
    else:
        spans = []
        for f in fracs:
            a = int(max(0, min(n - win, f * n - win / 2)))
            spans.append((a, a + win))
    mono2 = (x[0] ** 2 + x[1] ** 2)
    hop = int(0.25 * sr)
    # score = energy x share of clip-free granule supports (loud masters clip after the decode)
    clipped = (np.abs(x) >= CLIP_LEVEL).any(axis=0) if CLIP_MASK else np.zeros(n, bool)
    cc = np.r_[0, np.cumsum(clipped)]
    sup = 32 * 35 + 512
    for a, b in spans:
        best, bs = -1.0, a
        for s in range(a, max(a + 1, b - L), hop):
            e = mono2[s:s + L].mean()
            gs = np.arange(s, s + L - sup, 576)
            clean = ((cc[gs + sup] - cc[gs]) == 0).mean() if len(gs) else 1.0
            score = e * clean
            if score > best:
                best, bs = score, s
        starts.append(bs)
    return sorted(set(starts))


def analyse(path: Path, search_s: float = 1.0, n_windows: int = 3) -> dict:
    t0 = time.perf_counter()
    x, sr = load_stereo(path)
    t_dec = time.perf_counter() - t0
    res = {"sr": sr, "dur_s": round(x.shape[1] / sr, 2), "decode_s": round(t_dec, 3)}
    wins = []
    comb: dict = {}
    for s in pick_stretches(x, sr, search_s, n_windows):
        seg = x[:, s:s + int(search_s * sr) + 1024]
        rms = float(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        t1 = time.perf_counter()
        counts = offset_counts(seg, sr)
        dt = time.perf_counter() - t1
        w = {"start": s, "rms_db": 20 * np.log10(rms), "scan_s": dt}
        for key, c in counts.items():
            if not np.all(np.isnan(c)):
                comb[key] = comb.get(key, 0) + np.nan_to_num(np.roll(c, s % 576), nan=np.nanmedian(c))
            z = robust_z(c)
            o1, z1, o2, z2 = best_two(z)
            w[key] = dict(o1=(s + o1) % 576, z1=z1, o2=(s + o2) % 576, z2=z2,
                          c_best=float(c[o1]), c_med=float(np.median(c)))
        wins.append(w)
    res["windows"] = wins
    res["comb"] = {}
    for key in wins[0]:
        if isinstance(key, tuple) and key not in comb:
            comb[key] = np.full(576, np.nan)
    for key, c in comb.items():
        z = robust_z(c)
        o1, z1, o2, z2 = best_two(z)
        res["comb"][key] = dict(o1=o1, z1=z1, o2=o2, z2=z2, drop=float(1 - c[o1] / max(np.median(c), 1e-9)))
    return res


def summarise(res: dict) -> dict:
    """Flatten to one CSV row: per (k, band) the median z over windows, the number of windows whose
    best offset agrees with the most common one, and the second-best z."""
    wins = res["windows"]
    row = {"sr": res["sr"], "dur_s": res["dur_s"], "decode_s": res["decode_s"],
           "n_win": len(wins), "scan_s": round(sum(w["scan_s"] for w in wins), 3),
           "rms_db_min": round(min(w["rms_db"] for w in wins), 1)}
    keys = [(k, b) for k in KS for b in BAND_NAMES]
    for key in keys:
        if True:
            k, b = key
            tag = f"k{int(k)}_{b}"
            cm = res["comb"][key]
            row[f"{tag}_cz"] = round(cm["z1"], 2)
            row[f"{tag}_coff"] = cm["o1"]
            row[f"{tag}_cz2"] = round(cm["z2"], 2)
            row[f"{tag}_coff2"] = cm["o2"]
            row[f"{tag}_cdrop"] = round(cm["drop"], 4)
            ws = [w[(k, b)] for w in wins]
            offs = [w["o1"] for w in ws]
            mode = max(set(offs), key=offs.count)
            row[f"{tag}_z"] = round(float(np.median([w["z1"] for w in ws])), 2)
            row[f"{tag}_zmin"] = round(float(min(w["z1"] for w in ws)), 2)
            row[f"{tag}_agree"] = offs.count(mode)
            row[f"{tag}_off"] = mode
            row[f"{tag}_z2"] = round(float(np.median([w["z2"] for w in ws])), 2)
            row[f"{tag}_off2"] = ws[0]["o2"]
            row[f"{tag}_drop"] = round(float(np.median([1 - w["c_best"] / max(w["c_med"], 1e-9) for w in ws])), 3)
    return row


SEARCH_S = float(os.environ.get("GRID_SEARCH_S", "1.0"))
if os.environ.get("GRID_KS"):
    KS = tuple(float(v) for v in os.environ["GRID_KS"].split(","))


def _job(args):
    corpus, rel = args
    try:
        r = summarise(analyse(SAMPLES / corpus / rel, search_s=SEARCH_S))
        r["error"] = ""
    except Exception as e:  # noqa: BLE001
        r = {"error": repr(e)}
    r["file"] = rel
    return corpus, r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpora", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--only", help="substring filter on the file path")
    a = ap.parse_args()
    if a.file:
        res = analyse(Path(a.file))
        for w in res["windows"]:
            print(f"start {w['start']}  rms {w['rms_db']:.1f} dB  scan {w['scan_s']:.2f}s")
            for key in sorted((k for k in w if isinstance(k, tuple)), key=str):
                d = w[key]
                print(f"  k={key[0]} {key[1]:5s} best {d['o1']:3d} z={d['z1']:7.1f}  2nd {d['o2']:3d} "
                      f"z={d['z2']:6.1f}  count {d['c_best']:.1f} vs med {d['c_med']:.1f}")
        print("combined over windows:")
        for key, d in sorted(res["comb"].items(), key=lambda kv: str(kv[0])):
            print(f"  {key[0]} {key[1]:5s} best {d['o1']:3d} z={d['z1']:7.1f}  2nd {d['o2']:3d} z={d['z2']:6.1f}  drop {d['drop']:.4f}")
        return
    from multiprocessing import Pool
    jobs = []
    meta = {}
    for corpus in a.corpora:
        rows = list(csv.DictReader(open(SAMPLES / corpus / "results.csv", encoding="utf-8")))
        if a.only:
            rows = [r for r in rows if a.only in r["file"]]
        rows = rows[: a.limit] if a.limit else rows
        for r in rows:
            meta[(corpus, r["file"])] = r
            jobs.append((corpus, r["file"]))
    out: dict[str, list] = {c: [] for c in a.corpora}
    t0 = time.time()
    with Pool(a.jobs) as pool:
        for i, (corpus, r) in enumerate(pool.imap_unordered(_job, jobs, chunksize=2), 1):
            m = meta[(corpus, r["file"])]
            r = {"file": r["file"], "expected": m["expected"], "chain": m["chain"],
                 "fast_cat": m["fast_cat"], "fast_verdict": m["fast_verdict"],
                 "fast_cutoff_khz": m["fast_cutoff_khz"], "fast_score": m["fast_score"],
                 "deep_score": m["deep_score"], **{k: v for k, v in r.items() if k != "file"}}
            out[corpus].append(r)
            if i % 25 == 0:
                print(f"{i}/{len(jobs)}  {time.time() - t0:.0f}s", flush=True)
    for corpus, rows in out.items():
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        rows.sort(key=lambda r: r["file"])
        suffix = f"_{a.only.replace('/', '_')}" if a.only else ""
        suffix += os.environ.get("GRID_SUFFIX", "")
        with open(SAMPLES / corpus / f"grid_results{suffix}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(rows)
        print("wrote", SAMPLES / corpus / f"grid_results{suffix}.csv")


if __name__ == "__main__":
    main()
