"""Throwaway prototype for the "Catch MP3 -> V0 Upscales" wayfinder ticket.

Encodes the 50 s excerpt of every lossless source in corpus/ and corpus_holdout/ at LAME
VBR V1, V3, V4 and V5 (the corpora only hold V0 and V2), then records the verdict and the
features in both modes. Answers: where does each VBR level put its cliff, how high does
its bitrate go, and how many 12-16 kHz holes does it leave. That sets the margins of the
VBR Upscale rules. Output goes to tests/test_samples/_proto_vbr_ladder/ (not a corpus:
no manifest, not scored by run_corpus.py).

    .venv\\Scripts\\python.exe tests\\proto_vbr_ladder.py [--levels 1 3 4 5] [--workers 6]
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import build_corpus as bc  # noqa: E402
from run_corpus import FEATURE_KEYS, analyze  # noqa: E402
from core.metadata import get_track_info  # noqa: E402

SAMPLES = HERE / "test_samples"
OUT = SAMPLES / "_proto_vbr_ladder"


def encode(job: tuple[str, int]) -> list[str]:
    src, q = job
    src = Path(src)
    tag = src.stem.replace("flac_", "")
    dest = OUT / f"{tag}_V{q}.mp3"
    if not dest.exists():
        full, native_sr = bc.load(src)
        x = bc.excerpt(full, native_sr)
        sr = native_sr
        if native_sr > bc.LOSSY_MAX_SR:
            x, sr = bc.resample(x, native_sr, 44100), 44100
        bc.write_lossy(dest, x, sr, "libmp3lame", vbr_q=q)
    return [dest.name]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", type=int, nargs="+", default=[1, 3, 4, 5])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    srcs = sorted(p for c in ("corpus", "corpus_holdout") for p in (SAMPLES / c / "_sources").glob("flac_*.flac"))
    jobs = [(str(s), q) for s in srcs for q in a.levels]
    with ProcessPoolExecutor(a.workers) as ex:
        names = sorted(n for ns in ex.map(encode, jobs) for n in ns)
    print(f"{len(names)} encodes in {OUT}")
    ajobs = [(OUT, n, m, True) for n in names for m in ("fast", "deep")]
    res: dict[str, dict] = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for rel, mode, r, f, rt in ex.map(analyze, ajobs):
            row = res.setdefault(rel, {"file": rel})
            if "kbps" not in row:
                ti = get_track_info(OUT / rel)
                row.update(level=rel.rsplit("_V", 1)[1][0], mode=ti.bitrate_mode, kbps=ti.nominal_bitrate_kbps)
            row.update({
                f"{mode}_cat": r.verdict_category.value, f"{mode}_verdict": r.verdict_text,
                f"{mode}_cutoff_khz": round(r.detected_cutoff_hz / 1000, 2), f"{mode}_brickwall": r.has_brickwall,
                f"{mode}_slope": round(r.cliff_slope_db_per_khz or 0, 1),
            })
            row.update({f"{mode}_{k}": f.get(k) for k in FEATURE_KEYS})
    rows = [res[k] for k in sorted(res)]
    with open(OUT / "ladder_results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {OUT / 'ladder_results.csv'}")


if __name__ == "__main__":
    main()
