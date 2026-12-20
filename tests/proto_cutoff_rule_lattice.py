"""Throwaway: what does the lattice say about the >= 300 kbps MP3s that the Cutoff rules already call Fake?

`evaluate_track` skips the lattice on those, so nothing had measured it. Fast and deep, both tuning corpora.

    python tests/proto_cutoff_rule_lattice.py OUT.csv [--workers N]
"""
import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402


def one(item):
    path, meta = item
    row = dict(meta)
    try:
        info = get_track_info(Path(path))
        for mode in ("fast", "deep"):
            r = analyzer.evaluate_track(info, mode=mode)
            hit, elig = r.lattice_hit, r.lattice_eligible
            if hit is None:
                stereo: list = []
                _, sr, _ = decode_audio(Path(path), mode=mode, stereo_out=stereo)
                lat = analyzer._mp3_lattice(stereo, sr, mode)
                hit, elig = (lat.hit, lat.eligible) if lat else (None, None)
            row.update({f"{mode}_cat": r.verdict_category.value, f"{mode}_verdict": r.verdict_text,
                        f"{mode}_cutoff_khz": round(r.detected_cutoff_hz / 1000, 2),
                        f"{mode}_median_only": r.median_cliff_only,
                        f"{mode}_hit": None if hit is None else round(hit, 4), f"{mode}_elig": elig})
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:120]
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path), ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    items = []
    for c in ("corpus", "corpus_holdout"):
        root = HERE / "test_samples" / c
        for e in json.loads((root / "manifest.json").read_text(encoding="utf-8")):
            p = root / e["file"]
            if p.suffix.lower() == ".mp3" and (get_track_info(p).nominal_bitrate_kbps or 0) >= 300:
                items.append((str(p), dict(set=c, file=e["file"], expected=e["expected"], chain=e["chain"])))
    print(len(items), "files", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, items))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", sum("error" in r for r in rows))
