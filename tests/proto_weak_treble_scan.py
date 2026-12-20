"""Throwaway: find genuine lossless library tracks with weak treble, as sources for proto_old_lame.py.
One track per FLAC album (the second, or the only one), fast mode. The share is only read.
    python tests/proto_weak_treble_scan.py FLAC_LIST.txt OUT.csv [--workers 4]"""
import argparse
import csv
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


def one(rel):
    row = dict(file=rel)
    try:
        p = MUSIC / rel
        r = analyzer.evaluate_track(get_track_info(p), mode="fast")
        row.update(cat=r.verdict_category.value, verdict=r.verdict_text, cutoff_khz=round(r.detected_cutoff_hz / 1000, 2))
        x, sr, _ = decode_audio(p, mode="fast")
        f, _, z = signal.stft(x, fs=sr, nperseg=4096, noverlap=2048, boundary=None)
        pw = np.abs(z) ** 2
        loud = 10 * np.log10(pw[(f >= 200) & (f <= 10000)].sum(axis=0) + 1e-20)
        pw = pw[:, loud >= loud.max() - 40]
        row["sr"] = sr
        for n, lo, hi in (("b14", 13000, 15500), ("b17", 16500, 18500), ("b19", 19000, 19900)):
            row[n] = round(float(np.median(10 * np.log10(pw[(f >= lo) & (f <= hi)].mean(axis=0) + 1e-20))), 1)
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:120]
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("list", type=Path), ap.add_argument("out", type=Path), ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    albums: dict = {}
    for ln in a.list.read_text(encoding="utf-8").splitlines():
        albums.setdefault(ln.rsplit("/", 1)[0], []).append(ln[2:])
    picks = [v[min(1, len(v) - 1)] for v in albums.values() if ":" not in v[0] and "?" not in v[0] and '"' not in v[0]]
    print(len(picks), "albums", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        rows = []
        for i, r in enumerate(ex.map(one, picks), 1):
            rows.append(r)
            if i % 100 == 0:
                print(i, flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", sum("error" in r for r in rows))
