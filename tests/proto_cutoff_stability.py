"""Prototype for ticket 26: does the Cutoff drift across a track's chunks tell masters from LAME? Throwaway.

A master's low-pass is said to drift ~0.7 kHz with content, LAME's lowpass not at all (ticket 15). This
decodes each file whole, cuts it into CHUNK_S chunks (at most MAX_CHUNKS, spread evenly), runs the p97
cliff search on each and reports the spread of the chunk cutoffs.

Population (from results.csv, either mode):
  - lossless files with a brickwall at 19.4-20.85 kHz (band-limited masters vs 256/320k transcodes);
  - MP3s at >= 300 kbps with a brickwall at 18.9-19.8 kHz (emptied top band vs Upscales).

Usage: .venv\\Scripts\\python.exe -X utf8 tests\\proto_cutoff_stability.py [--workers N] [--out CSV] [--extra FILE ...]
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "test_samples"
CORPORA = ["corpus", "corpus_holdout", "corpus_final"]
CHUNK_S = 5.0
MAX_CHUNKS = 16


def f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def population():
    jobs = []
    for c in CORPORA:
        with open(SAMPLES / c / "results.csv", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                ext = Path(r["file"]).suffix.lower()
                cuts = [(f(r[f"{m}_cutoff_khz"]), r[f"{m}_brickwall"] == "True") for m in ("fast", "deep")]
                lossless = ext in (".flac", ".wav") or (ext == ".m4a" and "alac" in r["chain"])
                if lossless and any(bw and cut and 19.4 <= cut <= 20.85 for cut, bw in cuts):
                    group = "lossless 19.4-20.85"
                elif ext == ".mp3" and any(bw and cut and 18.9 <= cut <= 19.8 for cut, bw in cuts) and (
                        "320" in r["chain"] or "~320" in r["chain"] or "~313" in r["chain"]):
                    group = "mp3 320 18.9-19.8"
                else:
                    continue
                jobs.append(dict(corpus=c, file=r["file"], expected=r["expected"], chain=r["chain"], group=group,
                                 path=str(SAMPLES / c / r["file"]), fast_cat=r["fast_cat"], deep_cat=r["deep_cat"],
                                 deep_cutoff=r["deep_cutoff_khz"]))
    return jobs


def measure(job):
    samples, sr, dur = decode_audio(Path(job["path"]), mode="deep")
    n = int(CHUNK_S * sr)
    k = len(samples) // n
    starts = [i * n for i in range(k)]
    if k > MAX_CHUNKS:
        starts = [starts[int(i)] for i in np.linspace(0, k - 1, MAX_CHUNKS)]
    cuts, bws = [], []
    for s in starts:
        seg = samples[s:s + n]
        if float(np.max(np.abs(seg))) < 1e-4:
            continue
        cut, slope, bw, *_ = analyzer._analyze_spectrum_details(seg, sr)
        cuts.append(cut / 1000.0)
        bws.append(bool(bw))
    walled = [c for c, b in zip(cuts, bws) if b]
    use = np.array(walled if len(walled) >= 3 else cuts)
    out = dict(job, chunks=len(cuts), walled=len(walled), duration_s=round(dur, 1))
    if len(use):
        out.update(cut_median=round(float(np.median(use)), 3), cut_iqr=round(float(np.subtract(*np.percentile(use, [75, 25]))), 3),
                   cut_range=round(float(use.max() - use.min()), 3), cut_std=round(float(use.std()), 3))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--extra", nargs="*", default=[], help="extra files (label genuine-master), e.g. library masters")
    ap.add_argument("--extra-list", type=Path, default=None, help="text file of paths relative to --extra-root")
    ap.add_argument("--extra-root", type=Path, default=Path("."))
    ap.add_argument("--only-extra", action="store_true", help="skip the corpus population")
    args = ap.parse_args()
    jobs = [] if args.only_extra else population()
    extra = list(args.extra)
    if args.extra_list:
        extra += [str(args.extra_root / line.strip()) for line in args.extra_list.read_text("utf-8").splitlines() if line.strip()]
    for p in extra:
        jobs.append(dict(corpus="extra", file=str(Path(p).parent.name) + "/" + Path(p).name, expected="genuine", chain="library master", group="extra",
                         path=p, fast_cat="", deep_cat="", deep_cutoff=""))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = list(ex.map(measure, jobs, chunksize=1))
    rows.sort(key=lambda r: (r["group"], r["expected"], r.get("cut_iqr", 9)))
    keys = ["group", "corpus", "file", "expected", "chain", "fast_cat", "deep_cat", "deep_cutoff", "duration_s", "chunks",
            "walled", "cut_median", "cut_iqr", "cut_range", "cut_std"]
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    for g in sorted({r["group"] for r in rows}):
        print(f"\n## {g}")
        for exp in ("genuine", "fake", "not_fake", "unverified"):
            rs = [r for r in rows if r["group"] == g and r["expected"] == exp and "cut_iqr" in r]
            if not rs:
                continue
            iqr = np.array([r["cut_iqr"] for r in rs])
            rng = np.array([r["cut_range"] for r in rs])
            print(f"{exp}: n={len(rs)} IQR median {np.median(iqr):.3f} [min {iqr.min():.3f}, max {iqr.max():.3f}]; "
                  f"range median {np.median(rng):.3f} [min {rng.min():.3f}, max {rng.max():.3f}]")
        for r in rows:
            if r["group"] == g:
                print(f"  {r['expected']:9} {r.get('cut_median', '')!s:>7} iqr {r.get('cut_iqr', '')!s:>6} range "
                      f"{r.get('cut_range', '')!s:>6} n{r['chunks']:>3}/{r['walled']:<3} {r['deep_cat']:10} {r['chain'][:38]:38} {r['file']}")


if __name__ == "__main__":
    main()
