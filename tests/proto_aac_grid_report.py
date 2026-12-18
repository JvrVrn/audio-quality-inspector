"""Throwaway report for the wayfinder ticket "Prototype the AAC-grid variant": separation tables
from tests/test_samples/<corpus>/aac_grid_results_<mode><suffix>.csv.

  .venv/Scripts/python.exe tests/proto_aac_grid_report.py [--suffix _slow] [--col best_k2_z]
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

SAMPLES = Path(__file__).resolve().parent / "test_samples"


def klass(r: dict) -> str:
    f, ch, exp = r["file"], r["chain"].lower(), r["expected"]
    lossless_ext = f.endswith((".flac", ".wav", ".aiff", ".aif")) or "alac" in ch
    if not lossless_ext:
        return "lossy container (" + ("genuine" if exp == "genuine" else exp) + ")"
    if "aac 256" in ch:
        return "ffmpeg aac 256 -> lossless"
    if "aac 128" in ch:
        return "ffmpeg aac 128 -> lossless"
    if "library aac" in ch:
        return "library aac -> lossless"
    if "opus" in ch:
        return "opus -> lossless"
    if "mp3" in ch or "V0" in ch or "v0" in ch:
        return "mp3 -> lossless"
    if exp == "fake":
        return "other fake -> lossless"
    if f.startswith("short/") and exp == "fake":
        return "short fake -> lossless"
    if f.startswith("short/") or "12 s" in ch or "short" in ch:
        return "genuine short"
    if f.startswith("synthetic/"):
        return "synthetic (" + exp + ")"
    return "genuine lossless"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="_slow")
    ap.add_argument("--mode", default="fast")
    ap.add_argument("--col", default="best_k2_z")
    ap.add_argument("--corpora", default="corpus,corpus_holdout")
    ap.add_argument("--list", help="list rows of this class")
    a = ap.parse_args()
    rows = []
    for c in a.corpora.split(","):
        p = SAMPLES / c / f"aac_grid_results_{a.mode}{a.suffix}.csv"
        for r in csv.DictReader(open(p, encoding="utf-8")):
            r["corpus"] = c
            rows.append(r)
    groups: dict = {}
    for r in rows:
        if r.get("error"):
            print("ERROR", r["corpus"], r["file"], r["error"])
            continue
        groups.setdefault(klass(r), []).append(r)
    print(f"| class | n | min | median | max | >= 4 | >= 6 | >= 10 |")
    print("|---|---|---|---|---|---|---|---|")
    for k in sorted(groups):
        v = np.array([float(r[a.col]) if r.get(a.col) not in (None, "") else np.nan for r in groups[k]])
        v = v[~np.isnan(v)]
        if not len(v):
            continue
        print(f"| {k} | {len(v)} | {v.min():.2f} | {np.median(v):.2f} | {v.max():.2f} | "
              f"{(v >= 4).sum()} | {(v >= 6).sum()} | {(v >= 10).sum()} |")
    if a.list:
        for r in sorted(groups.get(a.list, []), key=lambda r: float(r.get(a.col) or "nan")):
            print(f"  {r[a.col]:>7} {r['corpus']:15s} {r['file']:60s} {r['score']:5s} {r['cat']:10s} mp3z={r.get('mp3_grid_z')}"
                  + "".join(f" {k}={r[k]}" for k in r if k.endswith(("_off", "c_shape", "rms_db_min"))))


if __name__ == "__main__":
    main()
