"""Throwaway: do library 320s that the Cutoff rules call Fake (16.8-19.8 kHz) sit alone in Genuine albums?

Streams each album's MP3s from the music server (read-only, nothing written there), scans them in fast mode,
adds the lattice where the app skips it on a Cutoff Fake, runs the album step, and deletes the copy.

    python tests/proto_lone_cutoff_fakes.py ALBUMS.txt OUT.csv TMPDIR [--workers N]      # one album folder per line
"""
import argparse
import csv
import random
import shlex
import shutil
import subprocess
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from core import analyzer  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402

KEYS = ["album", "file", "nominal", "is_cbr", "cat", "verdict", "cutoff_khz", "median_only", "high_only", "hit", "elig", "album_cat", "album_verdict", "error"]


def fetch(album: str, dest: Path):
    """[(original name, local copy)] for the album folder's own MP3s."""
    cmd = f"cd ~/media/music && find {shlex.quote(album)} -maxdepth 1 -iname '*.mp3' -print0 | tar cf - --null -T -"
    dest.mkdir(parents=True)
    out = []
    with subprocess.Popen(["ssh", "home-server", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as p:
        with tarfile.open(fileobj=p.stdout, mode="r|") as t:
            for i, m in enumerate(t):
                if m.isfile():
                    local = dest / f"{i:03d}.mp3"
                    with open(local, "wb") as fh:
                        shutil.copyfileobj(t.extractfile(m), fh)
                    out.append((m.name.rsplit("/", 1)[-1], local))
    return out


def scan(job):
    album, name, path = job
    row, r = dict(album=album, file=name), None
    try:
        info = get_track_info(path)
        r = analyzer.evaluate_track(info, mode="fast")
        hit, elig = r.lattice_hit, r.lattice_eligible
        if hit is None and "Fake 320k from" in r.verdict_text:
            stereo: list = []
            _, sr, _ = decode_audio(path, mode="fast", stereo_out=stereo)
            lat = analyzer._mp3_lattice(stereo, sr, "fast")
            hit, elig = (lat.hit, lat.eligible) if lat else (None, None)
        row.update(nominal=info.nominal_bitrate_kbps, is_cbr=info.bitrate_mode == "CBR", cat=r.verdict_category.value, verdict=r.verdict_text,
                   cutoff_khz=round(r.detected_cutoff_hz / 1000, 2), median_only=r.median_cliff_only, high_only=getattr(r, "high_cliff_only", None),
                   hit=None if hit is None else round(hit, 4), elig=elig)
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:120]
    if r is not None:
        r.spectrogram = None
    return row, r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("albums", type=Path), ap.add_argument("out", type=Path), ap.add_argument("tmp", type=Path)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    albums = sorted(set(a.albums.read_text(encoding="utf-8").splitlines()))
    random.Random(24).shuffle(albums)
    with open(a.out, "w", newline="", encoding="utf-8") as fh, ProcessPoolExecutor(a.workers) as ex, ThreadPoolExecutor(1) as net:
        w = csv.DictWriter(fh, KEYS)
        w.writeheader()
        ahead = net.submit(fetch, albums[0], a.tmp / "0")       # one album downloads while the last one is scanned
        for i, album in enumerate(albums):
            files = ahead.result()
            if i + 1 < len(albums):
                ahead = net.submit(fetch, albums[i + 1], a.tmp / str(i + 1))
            done = list(ex.map(scan, [(album, n, p) for n, p in files]))
            analyzer.apply_album_consistency([r for _, r in done if r is not None])
            for row, r in done:
                if r is not None:
                    row.update(album_cat=r.verdict_category.value, album_verdict=r.verdict_text)
            w.writerows(row for row, _ in done)
            fh.flush()
            shutil.rmtree(a.tmp / str(i))
            print(i + 1, len(files), album, flush=True)
