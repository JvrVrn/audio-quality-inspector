"""Throwaway: proto_empty_band_level's feature for the genuine encodes proto_old_lame.py measured before it existed.
Re-encodes (deterministic) and keeps only the feature, joined with the earlier verdicts.
    python tests/proto_old_lame_levels.py LAME_DIR WORK_DIR OUT.csv CORPORA.csv LIBRARY.csv"""
import csv
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)), sys.path.insert(0, str(HERE))
from build_corpus import load  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from proto_empty_band_level import empty_band_level  # noqa: E402
from proto_old_lame import MUSIC, SETTINGS, VERSIONS, to_wav  # noqa: E402
from proto_p50_lame_quality import encode  # noqa: E402


def run(item):
    i, path, whole, rows, exes, work = item
    wav = Path(work) / f"{i:03d}.wav"
    to_wav(path, wav, whole)
    out = []
    for r in rows:
        mp3 = Path(work) / f"{i:03d}_{r['version']}_{r['setting']}.mp3"
        if r["version"] == "v3100":
            encode(mp3, *load(wav), int(r["setting"][1:]))
        else:
            subprocess.run([exes[r["version"]], "--silent", "-b", "320", *SETTINGS[r["setting"]], str(wav), str(mp3)], check=True, capture_output=True)
        x, sr, _ = decode_audio(mp3, mode="fast")
        out.append(dict({k: r.get(k) for k in ("file", "version", "setting", "cat", "verdict", "cutoff_khz", "bw_p50", "slope_p50")}, **empty_band_level(x, sr)))
        mp3.unlink()
    wav.unlink()
    return out


if __name__ == "__main__":
    lame, work, dst = map(Path, sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=True)
    exes = {v: str(next((lame / v).rglob("lame.exe"))) for v in VERSIONS}
    wavs = {p.stem: p for c in ("corpus", "corpus_holdout") for p in (HERE / "test_samples" / c / "genuine_lossless").glob("*.wav")}
    items = []
    for src, whole in ((sys.argv[4], True), (sys.argv[5], False)):
        by = defaultdict(list)
        for r in csv.DictReader(open(src, encoding="utf-8")):
            if r["version"] not in ("", "source") and not r.get("error"):
                by[r["file"]].append(r)
        for f, rows in by.items():
            if whole:
                rows += [dict(file=f, version="v3100", setting=f"q{q}") for q in (0, 3, 5)]
            items.append((len(items), str(wavs[f] if whole else MUSIC / f), whole, rows, exes, str(work)))
    print(len(items), "sources", flush=True)
    with ProcessPoolExecutor(4) as ex:
        rows = [r for rs in ex.map(run, items) for r in rs]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(dst, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("done", len(rows), flush=True)
