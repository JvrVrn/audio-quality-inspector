"""Throwaway prototype (wayfinder ticket 14): requantisation-lattice statistics for MP3 Upscales.

Re-analyses a decoded MP3 on its own frame grid with the exact layer III filterbank
(core.mp3_grid), recovers each band's quantiser step and integer values, and measures
whether those values also sit on a coarser, earlier lattice.
"""
from __future__ import annotations

import sys
from pathlib import Path

import av
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import mp3_grid as G  # noqa: E402

SFB44 = np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 52, 62, 74, 90, 110, 134, 162, 196, 238, 288, 342, 418, 576])
SFB48 = np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 42, 50, 60, 72, 88, 106, 128, 156, 190, 230, 276, 330, 384, 576])
SFB32 = np.array([0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 54, 66, 82, 102, 126, 156, 194, 240, 296, 364, 448, 550, 576])


def load(path: Path, seconds: float | None = None, start_frac: float = 0.0):
    with av.open(str(path)) as c:
        st = c.streams.audio[0]
        sr = st.codec_context.sample_rate
        chunks = []
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=sr)
        for fr in c.decode(st):
            for o in rs.resample(fr):
                chunks.append(o.to_ndarray())
    x = np.concatenate(chunks, axis=1).astype(np.float32)
    return x, sr


def hybrid_at(x: np.ndarray, offset: int, n_gran: int, first: int = 0) -> np.ndarray:
    """Hybrid coefficients (ch, g, 576 frequency lines) for granules starting at
    offset + 576*(first+i). Granule j's newest subband frame index layout as core.mp3_grid."""
    sub = G._subbands(x, offset % 32)
    if (offset // 32) % 2 == 0:
        # core.mp3_grid inverts odd subbands on odd absolute frames, which is the granule's own
        # odd samples only when the granule starts on an odd frame (offset 48 -> frame 1).
        # Otherwise flip the parity (negate odd subbands) so the alias butterflies see the
        # encoder's signs.
        sub[:, :, 1::2] *= -1
    # granule starts in subband frames: (offset // 32) + 18*(first+i)
    starts = offset // 32 + 18 * (first + np.arange(n_gran))
    starts = starts[starts + 36 <= sub.shape[1]]
    y = G._hybrid(sub, starts)  # (18, ch, g, 32)
    return np.transpose(y, (1, 2, 3, 0)).reshape(y.shape[1], y.shape[2], 576)


def find_offset(x: np.ndarray) -> int:
    """Zero-count grid on the first clip-free 60-granule chunk (absolute offset); 48, the
    phase of FFmpeg-decoded gapless LAME files, when every chunk clips."""
    n = x.shape[1] // (576 * 60)
    mid = n * 2 // 5
    for k in [mid] + [i for i in range(n) if i != mid]:
        c = G._offset_counts(x[:, 576 * 60 * k: 576 * 60 * (k + 1)])
        if np.isfinite(c).any():
            return int(np.nanargmin(c))
    return 48


if __name__ == "__main__" and sys.argv[1:2] != ["--batch"]:
    p = Path(sys.argv[1])
    x, sr = load(p)
    off = find_offset(x)
    print("sr", sr, "offset", off)
    h = hybrid_at(x, off, 200, first=200)
    for b in (2, 6, 10, 14):
        lo, hi = SFB44[b], SFB44[b + 1]
        for g in (0, 1):
            v = h[0, g, lo:hi]
            ms = (h[0, g, lo:hi] + h[1, g, lo:hi]) / np.sqrt(2)
            print(b, g, np.round(np.abs(v) ** 0.75 * 1e3, 3)[:12])
            print("  ms", np.round(np.abs(ms) ** 0.75 * 1e3, 3)[:12])


PHASE = 0.664  # measured: the codec's steps are 2^((j + PHASE) * 3/16) in |hybrid|^(3/4) units
TOL = 0.08
DELTAS = np.arange(3, 49)
FIRST_BAND = 6  # bands below ~1 kHz don't recover precisely enough
MIN_DELTA = 4  # earlier step at least 2^(12/16) = 1.68x coarser
MIN_NNZ = 6


def sfb_table(sr: int) -> np.ndarray:
    return {44100: SFB44, 48000: SFB48, 32000: SFB32}[sr]


def fit_band(u: np.ndarray):
    """The codec step t (on the 2^(3/16) ladder) whose lattice t*integer holds every u most
    tightly: max residual < TOL, then the smallest RMS residual. Exact sublattices (t/8) fit
    with 8x the residual, and an earlier coarser encode's lattice with ~0.5/ratio, so the
    last encode's own step wins. Returns (t, q) or None."""
    top = u.max()
    if top <= 0:
        return None
    j0 = int(np.floor(np.log2(top) * 16 / 3 - PHASE)) + 1
    js = j0 - np.arange(0, 64)
    t = 2.0 ** ((js + PHASE) * 3 / 16)
    t = t[top / t <= 3000]
    r = u[None, :] / t[:, None]
    e = np.abs(r - np.round(r))
    ok = e.max(axis=1) < TOL
    if not ok.any():
        return None
    rms = np.sqrt((e ** 2).mean(axis=1))
    rms[~ok] = np.inf
    k = int(np.argmin(rms))
    return t[k], np.round(r[k])


def coarse_fit(u: np.ndarray, t2: float, q: np.ndarray) -> int:
    """Largest earlier-step ratio index Delta whose lattice t2*2^(3D/16) holds every nonzero
    value within the second encode's rounding (0 = none)."""
    nz = q > 0
    un = u[nz]
    best = 0
    for d in DELTAS:
        rho = 2.0 ** (3 * d / 16)
        r = un / (t2 * rho)
        n = np.round(r)
        if (n >= 1).all() and (np.abs(r - n) <= 0.5 / rho + 0.02).all():
            best = d
    return best


def analyse(path: Path, max_gran: int = 600) -> dict:
    x, sr = load(path)
    sfb = sfb_table(sr)
    off = find_offset(x)
    n_all = (x.shape[1] - off - 2000) // 576
    first = 2
    n = min(max_gran, n_all - 4)
    step = max(1, (n_all - 4) // n)
    h = hybrid_at(x, off, n_all - 3, first=first)[:, ::step][:, :max_gran]
    lr = np.abs(h) ** 0.75
    ms = np.abs(np.stack([h[0] + h[1], h[0] - h[1]]) / np.sqrt(2)) ** 0.75
    hist = np.zeros(17)
    nnz = ones = 0
    elig = hits = 0
    dsum = np.zeros(len(DELTAS) + 3)
    granules_ok = 0
    for g in range(h.shape[1]):
        best = None
        for dom in (lr, ms):
            fits = []
            for ch in range(2):
                for b in range(FIRST_BAND, len(sfb) - 1):
                    u = dom[ch, g, sfb[b]:sfb[b + 1]]
                    if u.max() <= 1e-7:
                        continue
                    f = fit_band(u)
                    fits.append(f if f is None else (u, f[0], f[1]))
            score = sum(f is not None for f in fits) - 2 * sum(f is None for f in fits)
            if best is None or score > best[0]:
                best = (score, fits)
        fits = best[1]
        if not fits or sum(f is None for f in fits) > 0.1 * len(fits):
            continue
        granules_ok += 1
        for f in fits:
            if f is None:
                continue
            u, t2, q = f
            qa = q[q > 0].astype(int)
            nnz += len(qa)
            ones += int((qa == 1).sum())
            hist += np.bincount(np.minimum(qa, 16), minlength=17)
            if len(qa) >= MIN_NNZ and qa.max() >= 3:
                elig += 1
                d = coarse_fit(u, t2, q)
                dsum[d] += 1
                if d >= MIN_DELTA:
                    hits += 1
                    dsum[d] += 1
    return dict(sr=sr, offset=off, granules=h.shape[1], granules_ok=granules_ok, nnz=nnz,
                ones=ones / max(nnz, 1), elig=elig, hit=hits / max(elig, 1),
                hist=(hist[1:9] / max(hist[1:].sum(), 1)), dhist=dsum[3:])


# --------------------------------------------------------------------------- batch over corpora
SAMPLES = ROOT / "tests" / "test_samples"


def _job(item):
    corpus, rel, expected, chain, fast_score, deep_score = item
    try:
        r = analyse(SAMPLES / corpus / rel, 300)
        return [corpus, rel, expected, chain, fast_score, deep_score, r["sr"], r["offset"], r["granules_ok"],
                r["nnz"], round(r["ones"], 4), r["elig"], round(r["hit"], 4),
                " ".join(str(int(v)) for v in r["dhist"][:22]), ""]
    except Exception as exc:  # noqa: BLE001 - prototype: record and move on
        return [corpus, rel, expected, chain, fast_score, deep_score, "", "", "", "", "", "", "", "", repr(exc)[:120]]


def batch(out: Path, workers: int = 12) -> None:
    import csv
    from multiprocessing import Pool
    items = []
    for corpus in ("corpus", "corpus_holdout", "corpus_final"):
        for row in csv.DictReader(open(SAMPLES / corpus / "results.csv", encoding="utf-8")):
            if row["file"].lower().endswith(".mp3"):
                items.append((corpus, row["file"], row["expected"], row["chain"], row["fast_score"], row["deep_score"]))
    ladder = SAMPLES / "_proto_vbr_ladder"
    for p in sorted(ladder.glob("*.mp3")):
        items.append(("_proto_vbr_ladder", p.name, "genuine", "lossless -> mp3 VBR " + p.stem.rsplit("_", 1)[1], "", ""))
    with Pool(workers) as pool:
        rows = pool.map(_job, items, chunksize=2)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["corpus", "file", "expected", "chain", "fast_score", "deep_score", "sr", "offset", "granules_ok",
                    "nnz", "ones", "elig", "hit", "dhist_from3", "error"])
        w.writerows(rows)
    print(len(rows), "rows ->", out)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--batch":
    batch(Path(sys.argv[2]))
