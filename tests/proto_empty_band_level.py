"""Throwaway: how loud is the music just below 16 kHz in the moments when the band above it is empty?

LAME empties everything above 16 kHz (sfb21) when that band is under its hearing threshold, so in a genuine
320 the music just below must be faint too. An Upscale's source cut the band whatever its level.

    python tests/proto_empty_band_level.py OUT.csv --corpora            # the >= 300 kbps MP3s of both tuning corpora
    python tests/proto_empty_band_level.py OUT.csv --library            # the 316 tracks of 22-p50-branch-library.csv
"""
import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)), sys.path.insert(0, str(HERE))
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402

MUSIC = Path(r"\\100.118.202.2\home-server\media\music")
EMPTY_DBFS = -105.0


def empty_band_level(x: np.ndarray, sr: int) -> dict:
    """Level (mean bin, dBFS) at 15.0-15.8 kHz over the active frames whose 16.5-18.5 kHz band is empty."""
    f, _, z = signal.stft(x, fs=sr, window="hann", nperseg=4096, noverlap=3072, boundary=None)
    p = np.abs(z) ** 2
    loud = 10 * np.log10(p[(f >= 200) & (f <= 10000)].sum(axis=0) + 1e-20)
    p = p[:, loud >= loud.max() - 40]

    def lev(lo, hi):
        return 10 * np.log10(p[(f >= lo) & (f <= hi)].mean(axis=0) + 1e-20)
    below, above = lev(15000, 15800), lev(16500, 18500)
    empty = above < EMPTY_DBFS
    out = dict(active=int(empty.size), empty=round(float(empty.mean()), 3))
    if empty.sum() >= 5:
        for q in (50, 75, 90, 97):
            out[f"below_p{q}"] = round(float(np.percentile(below[empty], q)), 1)
    return out


def one(item):
    path, meta = item
    row = dict(meta)
    try:
        info = get_track_info(Path(path))
        r = analyzer.evaluate_track(info, mode="fast")
        row.update(cat=r.verdict_category.value, verdict=r.verdict_text, cutoff_khz=round(r.detected_cutoff_hz / 1000, 2),
                   median_cliff_only=r.median_cliff_only, hit=r.lattice_hit, elig=r.lattice_eligible)
        x, sr, _ = decode_audio(Path(path), mode="fast")
        dbg: dict = {}
        analyzer._analyze_spectrum_details(x, sr, debug=dbg)
        row.update(bw_p50=round(dbg["bw_p50"] / 1000, 2) if dbg["bw_p50"] else None, slope_p50=round(dbg["slope_p50"], 1),
                   **empty_band_level(x, sr))
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:120]
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path), ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--corpora", action="store_true"), ap.add_argument("--library", action="store_true")
    a = ap.parse_args()
    items = []
    if a.corpora:
        for c in ("corpus", "corpus_holdout"):
            root = HERE / "test_samples" / c
            for e in json.loads((root / "manifest.json").read_text(encoding="utf-8")):
                p = root / e["file"]
                if p.suffix.lower() == ".mp3" and (get_track_info(p).nominal_bitrate_kbps or 0) >= 300:
                    items.append((str(p), dict(set=c, file=e["file"], expected=e["expected"], chain=e["chain"])))
    if a.library:
        for r in csv.DictReader(open(HERE.parent / ".scratch/analyzer-precision/assets/22-p50-branch-library.csv", encoding="utf-8")):
            items.append((str(MUSIC / r["file"]), dict(set="share", file=r["file"])))
    print(len(items), "files", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, items))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", sum("error" in r for r in rows))
