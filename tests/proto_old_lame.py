"""Throwaway prototype for the wayfinder ticket "Check whether older LAME versions leave a 16 kHz cliff at 320 kbps".

Encodes lossless sources at CBR 320 with the old lame.exe builds and records the verdict and the p50 branch's
features (bw_p50 <= 17.5 kHz, slope_p50 >= 35) with proto_p50_branch.job.

    python tests/proto_old_lame.py LAME_DIR WORK_DIR OUT.csv --corpora [--workers 4]
    python tests/proto_old_lame.py LAME_DIR WORK_DIR OUT.csv --list SCAN.csv   # library tracks, read only

LAME_DIR holds v397/, v3982/, v3984/ and v3995/, each with one lame.exe somewhere below it.
"""
import argparse
import csv
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)), sys.path.insert(0, str(HERE))
from build_corpus import excerpt, load  # noqa: E402
from proto_empty_band_level import empty_band_level  # noqa: E402
from proto_lame_settings import settings  # noqa: E402
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402
from proto_p50_lame_quality import encode  # noqa: E402
from proto_p50_branch import MUSIC, band_stats, job  # noqa: E402

VERSIONS = ("v397", "v3982", "v3984", "v3995")
# The settings the library's own LAME tags show (23-library-settings.csv): q 0/2/3/5, joint and plain stereo.
SETTINGS = {"default": [], "q0": ["-q", "0"], "q2": ["-h"], "q5": ["-q", "5"],
            "stereo": ["-m", "s"]}  # --preset insane gave the same files as plain -b 320


def measure(item):
    """Verdict and p50 features; the slow 600-granule lattice of proto_p50_branch.job only where the cliff fires."""
    path, meta, mode = item
    row = dict(meta, mode=mode)
    info = get_track_info(Path(path))
    r = analyzer.evaluate_track(info, mode=mode)
    row.update(nominal=info.nominal_bitrate_kbps, cat=r.verdict_category.value, verdict=r.verdict_text,
               cutoff_khz=round(r.detected_cutoff_hz / 1000, 2))
    x, sr, _ = decode_audio(Path(path), mode=mode)
    dbg: dict = {}
    analyzer._analyze_spectrum_details(x, sr, debug=dbg)
    for k in ("bw_p97", "bw_p50"):
        row[k] = round(dbg[k] / 1000, 2) if dbg[k] else None
    row.update(slope_p97=round(dbg["slope_p97"], 1), slope_p50=round(dbg["slope_p50"], 1), **band_stats(x, sr))
    row.update({f"ebl_{k}": v for k, v in empty_band_level(x, sr).items()})
    return dict(job(item), **row) if fired(row) else row


def to_wav(src: str, dst: Path, whole: bool) -> None:
    x, sr = load(Path(src))
    if sr > 48000:
        raise ValueError("no MP3 at this rate")
    if not whole:
        x = excerpt(x, sr)
    if x.shape[0] == 1:
        x = np.repeat(x, 2, axis=0)
    y = np.clip(np.round(x * 32768), -32768, 32767).astype("<i2")
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(y.T.tobytes())


def run(item):
    """One source: every version and setting, so the WAV is written once."""
    i, src, name, exes, work, whole = item
    wav = Path(work) / f"{i:03d}.wav"
    rows = []
    try:
        to_wav(src, wav, whole)
        base = measure((str(wav), dict(file=name, version="source", setting=""), "fast"))
        rows.append(base)
        for v, exe in exes.items():
            for s, opts in SETTINGS.items():
                mp3 = Path(work) / f"{i:03d}_{v}_{s}.mp3"
                meta = dict(file=name, version=v, setting=s)
                p = subprocess.run([exe, "--silent", "-b", "320", *opts, str(wav), str(mp3)], capture_output=True, text=True)
                if p.returncode or not mp3.exists():
                    rows.append(dict(meta, error=f"lame {p.returncode} {p.stderr[-100:]}"))
                    continue
                t = settings(mp3)
                meta.update(tag=t["encoder"], tag_lowpass=t["lowpass"], tag_quality=t.get("quality"), tag_stereo=t.get("stereo"))
                rows.append(measure((str(mp3), meta, "fast")))
                mp3.unlink()
        if not whole:  # LAME 3.100 (PyAV) saw the corpus sources in proto_p50_lame_quality.py, not these
            x, sr = load(wav)
            for q in (0, 3, 5):
                mp3 = Path(work) / f"{i:03d}_v3100_{q}.mp3"
                encode(mp3, x, sr, q)
                rows.append(measure((str(mp3), dict(file=name, version="v3100", setting=f"q{q}"), "fast")))
                mp3.unlink()
    except Exception as e:  # noqa: BLE001
        rows.append(dict(file=name, version="", setting="", error=repr(e)[:150]))
    wav.unlink(missing_ok=True)
    return rows


def fired(r):
    return bool(r.get("bw_p50")) and r["bw_p50"] <= 17.5 and r["slope_p50"] >= 35


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lame", type=Path), ap.add_argument("work", type=Path), ap.add_argument("out", type=Path)
    ap.add_argument("--corpora", action="store_true"), ap.add_argument("--list", type=Path)
    ap.add_argument("--limit", type=int), ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    exes = {v: str(next((a.lame / v).rglob("lame.exe"))) for v in VERSIONS}
    if a.corpora:
        srcs = [(str(p), p.stem, True) for c in ("corpus", "corpus_holdout")
                for p in sorted((HERE / "test_samples" / c / "genuine_lossless").glob("*.wav")) if "24bit.wav" not in p.name]
    else:
        srcs = [(str(MUSIC / r["file"]), r["file"], False) for r in csv.DictReader(open(a.list, encoding="utf-8"))]
    srcs = srcs[:a.limit]
    items = [(i, s, n, exes, str(a.work), w) for i, (s, n, w) in enumerate(srcs)]
    print(len(items), "sources x", len(exes) * len(SETTINGS), "encodes", flush=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, rs in enumerate(ex.map(run, items), 1):
            rows += rs
            if i % 10 == 0:
                print(i, flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    err = [r for r in rows if r.get("error")]
    print("errors", len(err), [(r["file"], r["version"], r["error"]) for r in err[:6]])
    for v in ("source", *exes, "v3100"):
        S = [r for r in rows if r["version"] == v and not r.get("error")]
        print(f"{v}: {len(S)} files, not genuine {sum(r['cat'] != 'genuine' for r in S)}, p50 cliff {sum(map(fired, S))}")
        for r in S:
            if fired(r):
                print("   ", r["file"][:80], r["setting"], r["bw_p50"], r["slope_p50"], r["cutoff_khz"], r["cat"], r["verdict"])
