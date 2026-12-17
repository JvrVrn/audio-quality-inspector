"""Throwaway (ticket 08): screen the music share for genuine masters with a gentle 19.4-19.8 kHz low-pass.

For each album folder's middle FLAC track (picked on the server, used corpus sources excluded) it pulls the
FLAC header plus a byte slice from 35 % into the file over `ssh home-server` (read-only), decodes it, keeps
up to 60 s, saves it as FLAC, and records the analyzer's fast/deep verdict, Cutoff, brickwall, slope and the
hole features. Usage:

  .venv\\Scripts\\python.exe tests\\proto_band_limited_scan.py PICKS.txt OUT_DIR [--bytes N] [--workers N]

PICKS.txt holds paths relative to ~/media/music on the server, one per line. The server needs
/tmp/aqi_slice.py (the header + slice writer). Results go to OUT_DIR/scan.csv.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import av  # noqa: E402
import numpy as np  # noqa: E402

KEEP_S = 60.0


def fetch(job: tuple[str, Path, int]) -> tuple[str, Path | None, str]:
    rel, out_dir, nbytes = job
    key = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]
    raw = out_dir / "raw" / f"{key}.flac"
    if raw.exists() and raw.stat().st_size > 0:
        return rel, raw, ""
    raw.parent.mkdir(parents=True, exist_ok=True)
    q = rel.replace("'", "'\\''")
    cmd = ["ssh", "-o", "BatchMode=yes", "home-server", f"python3 /tmp/aqi_slice.py 'media/music/{q}' 0.35 {nbytes}"]
    with open(raw, "wb") as f:
        p = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, timeout=180)
    if p.returncode != 0:
        raw.unlink(missing_ok=True)
        return rel, None, p.stderr.decode("utf-8", "replace")[-200:]
    return rel, raw, ""


def decode_slice(raw: Path) -> tuple[np.ndarray, int, str]:
    """Decode what the FLAC parser can resync to, bit-exact: (n x channels int array, sr, packed format)."""
    chunks, sr, fmt = [], 0, "s16"
    with av.open(str(raw)) as c:
        s = c.streams.audio[0]
        sr = s.codec_context.sample_rate
        for pkt in c.demux(s):
            try:
                frames = pkt.decode()
            except (av.error.InvalidDataError, av.error.EOFError):
                continue  # the slice starts mid-frame; the parser resyncs on the next one
            for fr in frames:
                fmt = fr.format.packed.name
                a = fr.to_ndarray()
                a = a.reshape(fr.layout.nb_channels, -1).T if fr.format.is_planar else a.reshape(-1, fr.layout.nb_channels)
                chunks.append(a)
            if sum(len(x) for x in chunks) >= KEEP_S * sr:
                break
    return np.concatenate(chunks, axis=0)[: int(KEEP_S * sr)], sr, fmt


def write_exact(path: Path, q: np.ndarray, sr: int, fmt: str) -> None:
    """Write interleaved int samples to FLAC unchanged (no re-dither)."""
    layout = "mono" if q.shape[1] == 1 else "stereo"
    with av.open(str(path), "w") as c:
        st = c.add_stream("flac", rate=sr, layout=layout)
        st.codec_context.format = fmt
        for i in range(0, len(q), 4096):
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(q[i:i + 4096].reshape(1, -1)), format=fmt, layout=layout)
            fr.sample_rate = sr
            for p in st.encode(fr):
                c.mux(p)
        for p in st.encode(None):
            c.mux(p)


def measure(job: tuple[str, str, str]) -> dict:
    rel, raw_s, out_s = job
    from run_corpus import features
    from core.analyzer import evaluate_track
    from core.metadata import get_track_info

    raw, clip = Path(raw_s), Path(out_s)
    row = dict(rel=rel, clip=clip.name)
    try:
        if not clip.exists():
            q, sr, fmt = decode_slice(raw)
            write_exact(clip, q, sr, fmt)
        for m in ("fast", "deep"):
            r = evaluate_track(get_track_info(clip), mode=m)
            row[f"{m}_cat"] = r.verdict_category.value
            row[f"{m}_verdict"] = r.verdict_text
            row[f"{m}_cutoff"] = round(r.detected_cutoff_hz / 1000, 2)
            row[f"{m}_bw"] = r.has_brickwall
            row[f"{m}_slope"] = round(r.cliff_slope_db_per_khz, 1)
        f = features(clip, "deep")
        for k in ("hf_holes", "ref_holes", "ratio", "coverage", "hf_cells", "measurable", "bw_p50_khz"):
            row[k] = f.get(k)
        info = get_track_info(clip)
        row["sr"], row["dur_s"] = info.sample_rate, round(info.duration_seconds, 1)
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:200]
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("picks", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--bytes", type=int, default=6_000_000)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    out = args.out.resolve()
    (out / "clips").mkdir(parents=True, exist_ok=True)
    picks = [l.strip() for l in args.picks.read_text(encoding="utf-8").splitlines() if l.strip()]

    fetched: list[tuple[str, str, str]] = []
    with ThreadPoolExecutor(max_workers=4) as tp:
        for i, (rel, raw, err) in enumerate(tp.map(fetch, [(p, out, args.bytes) for p in picks]), 1):
            if raw is None:
                print("fetch failed:", rel, err, flush=True)
                continue
            fetched.append((rel, str(raw), str(out / "clips" / (raw.stem + ".flac"))))
            if i % 50 == 0:
                print(f"  fetched {i}/{len(picks)}", flush=True)

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, row in enumerate(ex.map(measure, fetched, chunksize=2), 1):
            rows.append(row)
            if i % 50 == 0:
                print(f"  measured {i}/{len(fetched)}", flush=True)
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k != "rel", k != "clip", k))
    with open(out / "scan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {out / 'scan.csv'}")


if __name__ == "__main__":
    main()
