"""Throwaway sweep for the "Build the MP3 lattice rule into core/" wayfinder ticket.

Scores the built requantisation lattice (core.mp3_lattice) on every MP3 of corpus/, corpus_holdout/,
corpus_final/ (report only) and the V1-V5 ladder, in fast and deep mode, at several granule counts,
so the count can be picked for the runtime budget and the separation re-checked at that count.
Each file is decoded once per mode and its grid offset found once; the lattice is then scored at
every count, and each step is timed.

    .venv\\Scripts\\python.exe tests\\proto_lattice_granules.py OUT.csv [--workers 6] [--counts 100 150 200 300]
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from core import mp3_lattice as L  # noqa: E402
from core.decoder import decode_audio  # noqa: E402

SAMPLES = HERE / "test_samples"
COUNTS = [100, 150, 200, 300]


def _job(item):
    corpus, rel, expected, chain, counts = item
    path = SAMPLES / corpus / rel
    out = []
    for mode in ("fast", "deep"):
        row = dict(corpus=corpus, file=rel, expected=expected, chain=chain, mode=mode)
        try:
            stereo: list = []
            t0 = time.perf_counter()
            _, sr, _ = decode_audio(path, mode=mode, stereo_out=stereo)
            t1 = time.perf_counter()
            off = L._container_offset(stereo, sr)
            t2 = time.perf_counter()
            row.update(sr=sr, offset=off, decode_s=round(t1 - t0, 3), offset_s=round(t2 - t1, 3))
            for n in counts:
                t = time.perf_counter()
                r = L.lattice_scan(stereo, sr, granules=n, offset=off)
                row[f"t{n}"] = round(time.perf_counter() - t, 3)
                row[f"hit{n}"] = round(r.hit, 4) if r else None
                row[f"elig{n}"] = r.eligible if r else None
                row[f"gran{n}"] = r.granules if r else None
        except Exception as exc:  # noqa: BLE001 - throwaway: record and move on
            row["error"] = repr(exc)[:120]
        out.append(row)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--counts", type=int, nargs="+", default=COUNTS)
    a = ap.parse_args()
    items = []
    for corpus in ("corpus", "corpus_holdout", "corpus_final"):
        for row in csv.DictReader(open(SAMPLES / corpus / "results.csv", encoding="utf-8")):
            if row["file"].lower().endswith(".mp3"):
                items.append((corpus, row["file"], row["expected"], row["chain"], a.counts))
    for p in sorted((SAMPLES / "_proto_vbr_ladder").glob("*.mp3")):
        items.append(("_proto_vbr_ladder", p.name, "genuine", "lossless -> mp3 VBR " + p.stem.rsplit("_", 1)[1], a.counts))
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for rs in ex.map(_job, items, chunksize=2) for r in rs]
    keys = ["corpus", "file", "expected", "chain", "mode", "sr", "offset", "decode_s", "offset_s"]
    for n in a.counts:
        keys += [f"hit{n}", f"elig{n}", f"gran{n}", f"t{n}"]
    keys.append("error")
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "rows ->", a.out)


if __name__ == "__main__":
    main()
