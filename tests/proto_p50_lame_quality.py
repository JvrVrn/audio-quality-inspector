"""Throwaway: can a genuine LAME CBR 320 show the p50 branch's cliff at another LAME quality (-q)?
Encodes every lossless source excerpt of both tuning corpora at 320k with each quality, into WORK_DIR.
    python tests/proto_p50_lame_quality.py WORK_DIR OUT.csv [--workers 4]"""
import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from build_corpus import load  # noqa: E402
from core import analyzer  # noqa: E402
from core.metadata import get_track_info  # noqa: E402
from proto_p50_branch import job  # noqa: E402

QUALITIES = (0, 2, 3, 5, 7, 9)


def encode(dst: Path, x: np.ndarray, sr: int, q: int) -> None:
    x = np.pad(x, ((0, 0), (0, -x.shape[1] % 1152)))
    with av.open(str(dst), "w") as c:
        s = c.add_stream("libmp3lame", rate=sr, layout="stereo")
        s.codec_context.bit_rate = 320000
        s.codec_context.options = {"compression_level": str(q)}
        for i in range(0, x.shape[1], 1152):
            f = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, i:i + 1152]), format="fltp", layout="stereo")
            f.sample_rate = sr
            c.mux(s.encode(f))
        c.mux(s.encode(None))


def run(item):
    src, q, work = item
    x, sr = load(Path(src))
    if sr > 48000:
        return dict(file=Path(src).stem, q=q, error="skipped: no MP3 at this rate")
    x = np.atleast_2d(x)
    if x.shape[0] == 1:
        x = np.repeat(x, 2, axis=0)
    dst = Path(work) / f"{Path(src).stem}_q{q}.mp3"
    encode(dst, x, sr, q)
    row = job((str(dst), dict(file=Path(src).stem, q=q, bytes=dst.stat().st_size), "fast"))
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path), ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    srcs = [p for c in ("corpus", "corpus_holdout")
            for p in sorted((HERE / "test_samples" / c / "genuine_lossless").glob("*.wav")) if "24bit.wav" not in p.name]
    items = [(str(p), q, str(a.work)) for p in srcs for q in QUALITIES]
    print(len(srcs), "sources", len(items), "encodes", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(run, items))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", [r for r in rows if "error" in r][:3])
    for q in QUALITIES:
        S = [r for r in rows if r["q"] == q]
        p50 = [r for r in S if r.get("bw_p50") and r["bw_p50"] <= 17.5 and r["slope_p50"] >= 35]
        print(f"q{q}: {len(S)} files, p50 cliff <= 17.5: {len(p50)}", [(r['file'], r['bw_p50'], r['cutoff_khz']) for r in p50],
              "min p50", min((r["bw_p50"] for r in S if r.get("bw_p50")), default=None), "verdicts not genuine", sum(r.get("cat") != "genuine" for r in S))
