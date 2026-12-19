"""Throwaway prototype for the wayfinder ticket "Check the p50-branch Fakes on library LAME 320 files".

For every MP3 of the albums whose first track was Fake only through the 320k p50 branch, records
today's verdict, the p97 and p50 cliffs, the Lattice Hit (called directly, also on files that are
already Fake) and how often the bands above sfb21 are empty in quiet, middle and loud frames.
Reads the share, never writes to it.

    python tests/proto_p50_branch.py OUT.csv [--mode fast|deep] [--workers 4] [--only-fired PREV.csv] [--corpora]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402
from core.mp3_lattice import lattice_scan  # noqa: E402

MUSIC = Path(r"\\100.118.202.2\home-server\media\music")
TABLE = HERE.parent / ".scratch/analyzer-precision/assets/07-lame-tag-table.csv"
EMPTY_DBFS = -105.0  # mean bin level: below this a band was zeroed by the encoder


def band_stats(x: np.ndarray, sr: int) -> dict:
    """Share of active frames whose band is empty, per loudness third, in dBFS (not peak-relative)."""
    f, _, z = signal.stft(x, fs=sr, window="hann", nperseg=4096, noverlap=3072, boundary=None)
    p = np.abs(z) ** 2
    body = (f >= 200) & (f <= 10000)
    loud = 10 * np.log10(p[body].sum(axis=0) + 1e-20)
    act = loud >= loud.max() - 40
    p, loud = p[:, act], loud[act]
    thirds = np.digitize(loud, np.percentile(loud, [33.3, 66.7]))
    out = dict(frames=int(act.sum()), loud_p50=round(float(np.median(loud)), 1), loud_max=round(float(loud.max()), 1))
    for name, lo, hi in (("sfb21", 16500, 18500), ("top", 19000, 19900)):
        lev = 10 * np.log10(p[(f >= lo) & (f <= hi)].mean(axis=0) + 1e-20)
        for t, tn in enumerate(("quiet", "mid", "loud")):
            out[f"{name}_empty_{tn}"] = round(float((lev[thirds == t] < EMPTY_DBFS).mean()), 3)
        out[f"{name}_empty"] = round(float((lev < EMPTY_DBFS).mean()), 3)
    return out


def job(item):
    path, meta, mode = item
    row = dict(meta, mode=mode)
    try:
        info = get_track_info(Path(path))
        row.update(nominal=info.nominal_bitrate_kbps, brmode=info.bitrate_mode)
        r = analyzer.evaluate_track(info, mode=mode)
        row.update(cat=r.verdict_category.value, verdict=r.verdict_text, cutoff_khz=round(r.detected_cutoff_hz / 1000, 2))
        stereo: list = []
        x, sr, _ = decode_audio(Path(path), mode=mode, stereo_out=stereo)
        dbg: dict = {}
        analyzer._analyze_spectrum_details(x, sr, debug=dbg)
        for k in ("bw_p97", "bw_p50"):
            row[k] = round(dbg[k] / 1000, 2) if dbg[k] else None
        row.update(slope_p97=round(dbg["slope_p97"], 1), slope_p50=round(dbg["slope_p50"], 1))
        for n in (150, 600):  # 600: are more granules enough where 150 leave < 100 bands?
            lat = lattice_scan(stereo, sr, granules=n)
            if lat:
                row.update({f"hit{n}": round(lat.hit, 4), f"elig{n}": lat.eligible, f"gran{n}": lat.granules, "offset": lat.offset})
        row.update(band_stats(x, sr))
    except Exception as exc:  # noqa: BLE001 - throwaway: record and move on
        row["error"] = repr(exc)[:150]
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--mode", default="fast")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only-fired", type=Path, help="earlier CSV: rerun only its p50-branch files")
    ap.add_argument("--corpora", action="store_true", help="the >= 300 kbps MP3s of corpus/ and corpus_holdout/ instead")
    a = ap.parse_args()
    items = []
    if a.corpora:
        for c in ("corpus", "corpus_holdout"):
            root = HERE / "test_samples" / c
            for e in json.loads((root / "manifest.json").read_text(encoding="utf-8")):
                p = root / e["file"]
                if p.suffix.lower() == ".mp3" and (get_track_info(p).nominal_bitrate_kbps or 0) >= 300:
                    items.append((str(p), dict(set=c, file=e["file"], expected=e["expected"], chain=e["chain"]), a.mode))
    elif a.only_fired:
        for r in csv.DictReader(open(a.only_fired, encoding="utf-8")):
            if "170-220k" in r["verdict"]:
                items.append((str(MUSIC / r["file"]), dict(set="share", file=r["file"], seed=r["seed"]), a.mode))
    else:
        for r in csv.DictReader(open(TABLE, encoding="utf-8")):
            if r["set"] == "share" and "170-220k" in r["verdict"]:
                seed = MUSIC / r["file"]
                for p in sorted(seed.parent.iterdir()):
                    if p.suffix.lower() == ".mp3":
                        items.append((str(p), dict(set="share", file=str(p.relative_to(MUSIC)).replace("\\", "/"),
                                                   seed=p.name == seed.name), a.mode))
    print(len(items), "files", flush=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, row in enumerate(ex.map(job, items), 1):
            rows.append(row)
            if i % 40 == 0:
                print(i, flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader()
        w.writerows(rows)
    print("errors:", sum("error" in r for r in rows))


if __name__ == "__main__":
    main()
