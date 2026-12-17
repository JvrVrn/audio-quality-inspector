"""Throwaway (ticket 11): does the Opus low-pass edge look different from a genuine master's low-pass?

Opus (CELT, fullband) codes MDCT bands only up to 20.0 kHz (band edge 100 x 200 Hz at 48 kHz) and
zeroes everything above, so its cliff should sit at one fixed frequency, be very narrow at fine
resolution, and not move with the content. A mastering low-pass is a filter whose measured edge
wanders with the content's level. This script measures, on a fine Welch spectrum (8192-point
Blackman-Harris, active frames only), per file:

  ref_db     median level 17.5-19.0 kHz          floor_db  median level of the top 0.6 kHz below Nyquist-0.2
  f6         highest freq in 19-21 kHz still >= ref-6 dB  (the pass-band edge)
  f30        lowest freq above f6 that is <= ref-30 dB      (where the cliff has fallen 30 dB)
  width      f30 - f6 (Hz)                       depth = ref - floor
  blk_*      f6 per ~3 s block (blocks whose 17.5-19 kHz level is > floor+25 dB): median, IQR, range

Usage:  .venv\\Scripts\\python.exe tests\\proto_opus_edge.py OUT.csv FILE_LIST.txt
FILE_LIST holds 'corpus|relpath|expected|chain' lines.
"""
from __future__ import annotations

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av
import numpy as np
from scipy.signal import get_window

ROOT = Path(__file__).resolve().parent / "test_samples"
NFFT = 8192
HOP = 4096
WIN = get_window("blackmanharris", NFFT).astype(np.float32)


def load_mono(path: Path) -> tuple[np.ndarray, int]:
    with av.open(str(path)) as c:
        st = c.streams.audio[0]
        sr = st.codec_context.sample_rate
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=sr)
        chunks = []
        for fr in c.decode(st):
            for o in rs.resample(fr):
                chunks.append(o.to_ndarray())
        for o in rs.resample(None):
            chunks.append(o.to_ndarray())
    x = np.concatenate(chunks, axis=1)
    return x.mean(axis=0), sr


def frames_power(x: np.ndarray) -> np.ndarray:
    n = 1 + (len(x) - NFFT) // HOP
    if n < 1:
        x = np.pad(x, (0, NFFT - len(x)))
        n = 1
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    f = x[idx] * WIN
    return (np.abs(np.fft.rfft(f, axis=1)) ** 2).astype(np.float64)


def edge(spec_db: np.ndarray, freqs: np.ndarray, sr: int) -> dict:
    def band(lo, hi):
        m = (freqs >= lo) & (freqs < hi)
        return float(np.median(spec_db[m]))
    nyq = sr / 2
    ref = band(17500, 19000)
    top = min(nyq - 200, 23800)
    floor = band(top - 600, top)
    # light smoothing: 5-bin moving median (~27-29 Hz)
    s = spec_db.copy()
    k = 2
    s = np.array([np.median(spec_db[max(0, i - k):i + k + 1]) for i in range(len(spec_db))])
    m = (freqs >= 19000) & (freqs <= 21000)
    fi = np.where(m)[0]
    above = fi[s[fi] >= ref - 6]
    if len(above) == 0:
        out = dict(ref_db=ref, floor_db=floor, f6=np.nan, f30=np.nan, width=np.nan, depth=ref - floor)
        out.update(steepest(s, freqs))
        return out
    i6 = above.max()
    f6 = freqs[i6]
    after = np.where((freqs > f6) & (s <= ref - 30))[0]
    f30 = freqs[after[0]] if len(after) else np.nan
    out = dict(ref_db=ref, floor_db=floor, f6=f6, f30=f30, width=f30 - f6, depth=ref - floor)
    out.update(steepest(s, freqs))
    return out


def steepest(s: np.ndarray, freqs: np.ndarray) -> dict:
    """Edge = the frequency in 19.5-21.0 kHz with the largest drop between [f-200, f-50] and
    [f+50, f+200] Hz; drop = that difference (dB); tail = level fall from f+200 to f+800 Hz
    (a coded-band edge hits the floor at once, a filter keeps sloping)."""
    df = freqs[1] - freqs[0]
    best = (-1e9, np.nan)
    for i in np.where((freqs >= 19500) & (freqs <= 21000))[0]:
        a = s[(freqs >= freqs[i] - 200) & (freqs < freqs[i] - 50)]
        b = s[(freqs > freqs[i] + 50) & (freqs <= freqs[i] + 200)]
        if len(a) and len(b):
            d = float(np.mean(a) - np.mean(b))
            if d > best[0]:
                best = (d, freqs[i])
    d, fe = best
    if np.isnan(fe):
        return dict(edge=np.nan, drop=np.nan, tail=np.nan)
    a = s[(freqs > fe + 150) & (freqs <= fe + 250)]
    b = s[(freqs > fe + 700) & (freqs <= fe + 800)]
    tail = float(np.mean(a) - np.mean(b)) if len(a) and len(b) else np.nan
    return dict(edge=fe, drop=d, tail=tail)


def analyse(job: tuple[str, str, str, str]) -> dict:
    corpus, rel, expected, chain = job
    path = Path(rel) if corpus == "lib" else ROOT / corpus / rel
    out = dict(corpus=corpus, file=rel, expected=expected, chain=chain)
    try:
        x, sr = load_mono(path)
    except Exception as e:  # noqa: BLE001
        out["err"] = str(e)
        return out
    out["sr"] = sr
    P = frames_power(x)
    freqs = np.fft.rfftfreq(NFFT, 1 / sr)
    rms_db = 10 * np.log10(P.sum(axis=1) / (NFFT * (WIN ** 2).sum()) * 2 + 1e-30)
    active = rms_db > rms_db.max() - 40
    Pa = P[active] if active.any() else P
    spec = 10 * np.log10(Pa.mean(axis=0) + 1e-30)
    out.update(edge(spec, freqs, sr))
    # per-block edges (~3 s blocks)
    per = max(1, int(round(3.0 * sr / HOP)))
    f6s, edges = [], []
    for b in range(0, len(P), per):
        blk = P[b:b + per]
        if len(blk) < per // 2:
            continue
        sd = 10 * np.log10(blk.mean(axis=0) + 1e-30)
        e = edge(sd, freqs, sr)
        if e["ref_db"] - e["floor_db"] > 25 and not np.isnan(e["f6"]):
            f6s.append(e["f6"])
        if e["drop"] >= 10:
            edges.append(e["edge"])
    out["n_blk"] = len(f6s)
    if f6s:
        a = np.array(f6s)
        out["blk_med"] = float(np.median(a))
        out["blk_iqr"] = float(np.percentile(a, 75) - np.percentile(a, 25))
        out["blk_rng"] = float(a.max() - a.min())
    out["n_eblk"] = len(edges)
    if edges:
        a = np.array(edges)
        out["eblk_med"] = float(np.median(a))
        out["eblk_iqr"] = float(np.percentile(a, 75) - np.percentile(a, 25))
        out["eblk_in"] = float(np.mean((a >= 19950) & (a <= 20060)))
    return out


def main() -> None:
    out_csv, lst = Path(sys.argv[1]), Path(sys.argv[2])
    jobs = [tuple(l.rstrip("\n").split("|")) for l in lst.read_text(encoding="utf-8").splitlines() if l.strip()]
    with ProcessPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(analyse, jobs, chunksize=2))
    keys = ["corpus", "file", "expected", "chain", "sr", "ref_db", "floor_db", "depth", "f6", "f30", "width",
            "n_blk", "blk_med", "blk_iqr", "blk_rng",
            "edge", "drop", "tail", "n_eblk", "eblk_med", "eblk_iqr", "eblk_in", "err"]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    print("wrote", out_csv, len(rows))


if __name__ == "__main__":
    main()
