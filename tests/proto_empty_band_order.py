"""Throwaway: within one file, does the level just below 16 kHz predict when the band above is empty?
LAME's threshold empties the quieter moments only, so in a genuine 320 it must (AUC near 1).
Runs on the genuine encodes whose p50 cliff fired, the corpora's p50-cliff 320s and the flagged library tracks.
    python tests/proto_empty_band_order.py LAME_DIR WORK_DIR OUT.csv"""
import csv
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)), sys.path.insert(0, str(HERE))
from build_corpus import load  # noqa: E402
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from proto_old_lame import MUSIC, SETTINGS, VERSIONS, to_wav  # noqa: E402
from proto_p50_lame_quality import encode  # noqa: E402

A = HERE.parent / ".scratch/analyzer-precision/assets"
EMPTY = -105.0


def order(x, sr):
    f, _, z = signal.stft(x, fs=sr, window="hann", nperseg=4096, noverlap=3072, boundary=None)
    p = np.abs(z) ** 2
    loud = 10 * np.log10(p[(f >= 200) & (f <= 10000)].sum(axis=0) + 1e-20)
    p = p[:, loud >= loud.max() - 40]
    lev = lambda lo, hi: 10 * np.log10(p[(f >= lo) & (f <= hi)].mean(axis=0) + 1e-20)  # noqa: E731
    below, e = lev(15000, 15800), lev(16500, 18500) < EMPTY
    n1, n0 = int(e.sum()), int((~e).sum())
    out = dict(empty=round(float(e.mean()), 3), n_empty=n1, n_full=n0)
    if n1 >= 10 and n0 >= 10:
        r = rankdata(below)
        out["auc"] = round(float((r[~e].sum() - n0 * (n0 + 1) / 2) / (n0 * n1)), 3)
        # empty moments louder than the median kept moment: LAME's threshold leaves almost none
        out["loud_empty"] = round(float((below[e] > np.median(below[~e])).mean()), 3)
        out["full_p10"], out["empty_p90"] = round(float(np.percentile(below[~e], 10)), 1), round(float(np.percentile(below[e], 90)), 1)
    return out


def run(item):
    i, path, meta, exes, work, whole = item
    row = dict(meta)
    try:
        p = Path(path)
        tmp = []
        if meta["group"] == "genuine-encode":
            wav, mp3 = Path(work) / f"{i:03d}.wav", Path(work) / f"{i:03d}.mp3"
            tmp = [wav, mp3]
            to_wav(path, wav, whole)
            if meta["version"] == "v3100":
                encode(mp3, *load(wav), int(meta["setting"][1:]))
            else:
                subprocess.run([exes[meta["version"]], "--silent", "-b", "320", *SETTINGS[meta["setting"]], str(wav), str(mp3)], check=True, capture_output=True)
            p = mp3
        x, sr, _ = decode_audio(p, mode="fast")
        dbg: dict = {}
        analyzer._analyze_spectrum_details(x, sr, debug=dbg)
        row.update(bw_p50=dbg["bw_p50"], slope_p50=round(dbg["slope_p50"], 1), **order(x, sr))
        for t in tmp:
            t.unlink()
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:120]
    return row


def fires(r):
    return bool(r.get("bw_p50")) and float(r["bw_p50"]) <= 17.5 and float(r["slope_p50"]) >= 35


if __name__ == "__main__":
    lame, work, dst = map(Path, sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=True)
    exes = {v: str(next((lame / v).rglob("lame.exe"))) for v in VERSIONS}
    wavs = {p.stem: p for c in ("corpus", "corpus_holdout") for p in (HERE / "test_samples" / c / "genuine_lossless").glob("*.wav")}
    items = []

    def add(path, meta, whole=False):
        items.append((len(items), str(path), meta, exes, str(work), whole))
    for name, whole in (("23-old-lame-corpora", True), ("23-old-lame-weak-treble", False), ("23-old-lame-mid-treble", False)):
        for r in csv.DictReader(open(A / f"{name}.csv", encoding="utf-8")):
            if r["version"] not in ("", "source") and fires(r):
                add(wavs[r["file"]] if whole else MUSIC / r["file"],
                    dict(group="genuine-encode", file=r["file"], version=r["version"], setting=r["setting"], cutoff_khz=r["cutoff_khz"]), whole)
    for r in csv.DictReader(open(A / "23-empty-band-corpora.csv", encoding="utf-8")):
        if fires(r):
            add(HERE / "test_samples" / r["set"] / r["file"], dict(group=f"corpus-{r['expected']}", file=r["file"], version="", setting="", cutoff_khz=r["cutoff_khz"]))
    for r in csv.DictReader(open(A / "23-empty-band-library.csv", encoding="utf-8")):
        if fires(r) and float(r["cutoff_khz"]) >= 19.8:
            add(MUSIC / r["file"], dict(group="library", file=r["file"], version="", setting="", cutoff_khz=r["cutoff_khz"]))
    print(len(items), "files", flush=True)
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(run, items))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(dst, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", sum("error" in r for r in rows))
