"""PROTOTYPE (throwaway, wayfinder ticket 05): confidence bounds on the codec-hole rates.

Re-measures the 16-19.5 / 12-16 kHz hole statistics exactly as core.analyzer._hf_hole_stats does,
but keeps per-block counts (blocks of BLOCK active STFT frames) so the sampling noise of the hole
rates and of the hf/ref ratio can be estimated by a delete-one-block jackknife. From that it
derives the design effect D (variance / binomial variance) that a cheap binomial bound would need.

Usage: .venv/bin/python tests/proto_hole_bound.py OUT.csv [--workers N] [--modes fast,deep]
Scans corpus/ and corpus_holdout/ (every file in results.csv). Writes one row per file and mode.
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage, signal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.decoder import decode_audio  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "test_samples"
BLOCK = 64  # active frames per block (~0.75 s at 44.1 kHz, hop 512)


def band_masks(band_db: np.ndarray):
    """(measurable mask, hole mask) with the same definition as core.analyzer._band_hole_pct."""
    if band_db.shape[0] < 9 or band_db.shape[1] < 20:
        return None
    ref = ndimage.median_filter(band_db, size=(9, 1), mode="nearest")
    ref = ndimage.median_filter(ref, size=(1, 5), mode="nearest")
    floor = float(np.percentile(band_db, 5))
    meas = ref > floor + 15.0
    holes = meas & ((band_db - ref) < -20.0)
    return meas, holes


def measure(job):
    corpus, rel, mode = job
    path = SAMPLES / corpus / rel
    try:
        samples, sr, _ = decode_audio(path, mode=mode)
    except Exception as e:  # noqa: BLE001
        return dict(corpus=corpus, file=rel, mode=mode, error=str(e))
    out = dict(corpus=corpus, file=rel, mode=mode)
    if sr / 2 < 20000 or len(samples) < 1024 * 40:
        return out
    f, _, Z = signal.stft(samples, fs=sr, window="hann", nperseg=1024, noverlap=512, boundary=None)
    db = 10 * np.log10(np.abs(Z) ** 2 + 1e-30)
    am = (f >= 200) & (f <= 10000)
    fe = np.percentile(db[am, :], 90, axis=0)
    act = fe >= fe.max() - 25.0
    if act.sum() < 20:
        return out
    db = db[:, act]
    hf = band_masks(db[(f >= 16000) & (f <= 19500), :])
    rf = band_masks(db[(f >= 12000) & (f <= 16000), :])
    if hf is None or rf is None:
        return out
    nfr = db.shape[1]
    nb = max(1, nfr // BLOCK)
    edges = np.linspace(0, nfr, nb + 1).astype(int)
    blk = lambda m: np.array([m[:, a:b].sum() for a, b in zip(edges[:-1], edges[1:])], dtype=float)  # noqa: E731
    n_h, k_h, n_r, k_r = blk(hf[0]), blk(hf[1]), blk(rf[0]), blk(rf[1])
    N_h, K_h, N_r, K_r = n_h.sum(), k_h.sum(), n_r.sum(), k_r.sum()
    out.update(frames=nfr, blocks=nb, hf_cells=int(N_h), hf_holes_n=int(K_h), ref_cells=int(N_r),
               ref_holes_n=int(K_r), coverage=round(float(hf[0].mean()), 3))
    if nb >= 4 and N_h > 0 and N_r > 0:
        # delete-one-block jackknife of p_hf, p_ref and log ratio
        ph = (K_h - k_h) / np.maximum(N_h - n_h, 1)
        pr = (K_r - k_r) / np.maximum(N_r - n_r, 1)
        lr = np.log(np.maximum(ph, 1e-6) / np.maximum(pr, 1e-6))

        def jk(v):
            return float((nb - 1) / nb * np.sum((v - v.mean()) ** 2))

        p_h, p_r = K_h / N_h, K_r / N_r
        var_h, var_r, var_lr = jk(ph), jk(pr), jk(lr)
        out.update(se_hf=np.sqrt(var_h), se_ref=np.sqrt(var_r), se_logratio=np.sqrt(var_lr),
                   D_hf=var_h / max(p_h * (1 - p_h) / N_h, 1e-12),
                   D_ref=var_r / max(p_r * (1 - p_r) / N_r, 1e-12))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--modes", default="fast,deep")
    a = ap.parse_args()
    jobs = []
    for corpus in ("corpus", "corpus_holdout"):
        with open(SAMPLES / corpus / "results.csv", newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                for m in a.modes.split(","):
                    jobs.append((corpus, row["file"], m))
    keys = ["corpus", "file", "mode", "frames", "blocks", "hf_cells", "hf_holes_n", "ref_cells", "ref_holes_n",
            "coverage", "se_hf", "se_ref", "se_logratio", "D_hf", "D_ref", "error"]
    with open(a.out, "w", newline="", encoding="utf-8") as fh, ProcessPoolExecutor(a.workers) as ex:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for i, r in enumerate(ex.map(measure, jobs, chunksize=4)):
            w.writerow(r)
            if i % 100 == 0:
                print(f"{i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- replay: verdicts with a bound veto
def replay(job):
    """Baseline and patched evaluate_track for one file. variant = (z, min_coverage)."""
    corpus, rel, mode, variants = job
    from core import analyzer
    from core.metadata import get_track_info
    path = SAMPLES / corpus / rel
    orig_stats, orig_veto = analyzer._hf_hole_stats, analyzer._is_smooth_mastering_lowpass
    out = dict(corpus=corpus, file=rel, mode=mode)
    r = analyzer.evaluate_track(get_track_info(path), mode=mode)
    out["base"] = r.verdict_category.value
    out["base_text"] = r.verdict_text
    for z, cov in variants:
        def stats(samples, sr):
            h = orig_stats(samples, sr)
            m = _bound_from_samples(samples, sr)
            h._ub = m
            return h

        def veto(h, slope, z=z, cov=cov):
            m = getattr(h, "_ub", None)
            if not m or m["blocks"] < 4 or h.hf_coverage < cov:
                return False
            ub_hf = 100 * (m["p_h"] + z * m["se_hf"])
            ub_r = float(np.exp(m["lr"] + z * m["se_lr"]))
            return ub_hf < 1.3 and ub_r < 1.45 and slope < 60.0

        analyzer._hf_hole_stats, analyzer._is_smooth_mastering_lowpass = stats, veto
        try:
            r = analyzer.evaluate_track(get_track_info(path), mode=mode)
        finally:
            analyzer._hf_hole_stats, analyzer._is_smooth_mastering_lowpass = orig_stats, orig_veto
        out[f"z{z}_c{cov}"] = r.verdict_category.value
        out[f"z{z}_c{cov}_text"] = r.verdict_text
    return out


def _bound_from_samples(samples, sr):
    f, _, Z = signal.stft(samples, fs=sr, window="hann", nperseg=1024, noverlap=512, boundary=None)
    db = 10 * np.log10(np.abs(Z) ** 2 + 1e-30)
    am = (f >= 200) & (f <= 10000)
    fe = np.percentile(db[am, :], 90, axis=0)
    db = db[:, fe >= fe.max() - 25.0]
    hf = band_masks(db[(f >= 16000) & (f <= 19500), :])
    rf = band_masks(db[(f >= 12000) & (f <= 16000), :])
    if hf is None or rf is None:
        return None
    nfr = db.shape[1]
    nb = max(1, nfr // BLOCK)
    edges = np.linspace(0, nfr, nb + 1).astype(int)
    blk = lambda m: np.array([m[:, a:b].sum() for a, b in zip(edges[:-1], edges[1:])], dtype=float)  # noqa: E731
    n_h, k_h, n_r, k_r = blk(hf[0]), blk(hf[1]), blk(rf[0]), blk(rf[1])
    N_h, K_h, N_r, K_r = n_h.sum(), k_h.sum(), n_r.sum(), k_r.sum()
    if nb < 4 or N_h == 0 or N_r == 0:
        return dict(blocks=nb)
    ph = (K_h - k_h) / np.maximum(N_h - n_h, 1)
    pr = (K_r - k_r) / np.maximum(N_r - n_r, 1)
    lr = np.log(np.maximum(ph, 1e-6) / np.maximum(pr, 0.0025))
    jk = lambda v: float((nb - 1) / nb * np.sum((v - v.mean()) ** 2))  # noqa: E731
    return dict(blocks=nb, p_h=K_h / N_h, se_hf=np.sqrt(jk(ph)),
                lr=float(np.log(max(K_h / N_h, 1e-6) / max(K_r / N_r, 0.0025))), se_lr=np.sqrt(jk(lr)))


def main_replay(files_csv: Path, out: Path, workers: int):
    variants = [(1.645, 0.0), (2.326, 0.0), (1.645, 0.1), (2.326, 0.1)]
    with open(files_csv, newline="", encoding="utf-8") as fh:
        jobs = [(r["corpus"], r["file"], r["mode"], variants) for r in csv.DictReader(fh)]
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(replay, jobs))
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
