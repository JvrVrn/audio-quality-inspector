"""PROTOTYPE (throwaway, wayfinder ticket 25): replay the smooth-lowpass veto without its slope gate.

Every file is evaluated as today, with the veto wrapped so it records whether the slope gate alone made it
False (clean hole bounds, slope >= 60). Only those files can change, and only they are evaluated again with
the gate removed. The zone the change falls in comes from the Cutoff: 19.6-19.8 kHz (band-limited Suspicious),
19.8-20.85 kHz (the veto zone) or above 20.85 kHz (high-bitrate transcodes).

    python tests/proto_veto_slope_gate.py corpus OUT.csv [--workers N]          # both tuning corpora, both modes
    python tests/proto_veto_slope_gate.py tests                                  # both suites, gate removed
    python tests/proto_veto_slope_gate.py library PICKS.txt OUT.csv TMP [--workers N] [--modes fast,deep]

PICKS.txt holds album folders ("dir:<rel>") or single files ("file:<rel>"), relative to ~/media/music on the
server. They are copied with tar over `ssh home-server` (read-only), scanned, given the album step in both
variants, and deleted.
"""
from __future__ import annotations

import argparse
import csv
import shlex
import shutil
import subprocess
import sys
import tarfile
import unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from core import analyzer  # noqa: E402
from core.metadata import get_track_info  # noqa: E402

SAMPLES = HERE / "test_samples"
ORIG = analyzer._is_smooth_mastering_lowpass
GATE = 60.0


def no_gate(holes, slope):
    return ORIG(holes, 0.0)


class Recorder:
    """The veto as today, noting every call the slope gate alone decided."""

    def __init__(self):
        self.decisive: list[float] = []

    def __call__(self, holes, slope):
        r = ORIG(holes, slope)
        if not r and slope >= GATE and ORIG(holes, 0.0):
            self.decisive.append(round(float(slope), 1))
        return r


def zone(cut_hz: float) -> str:
    if cut_hz > 20850:
        return "high>20.85"
    if cut_hz > 19800:
        return "veto19.8-20.85"
    if cut_hz >= analyzer.BAND_LIMITED_SUSPICIOUS_MIN_HZ:
        return "band19.6-19.8"
    return "below19.6"


def both(path: Path, mode: str):
    """(today's result, decisive slopes, gate-free result or None)."""
    rec = Recorder()
    analyzer._is_smooth_mastering_lowpass = rec
    try:
        base = analyzer.evaluate_track(get_track_info(path), mode=mode)
    finally:
        analyzer._is_smooth_mastering_lowpass = ORIG
    new = None
    if rec.decisive:
        analyzer._is_smooth_mastering_lowpass = no_gate
        try:
            new = analyzer.evaluate_track(get_track_info(path), mode=mode)
        finally:
            analyzer._is_smooth_mastering_lowpass = ORIG
    for r in (base, new):
        if r is not None:
            r.spectrogram = None
    return base, rec.decisive, new


def row_for(base, decisive, new) -> dict:
    after = new or base
    return dict(
        base_cat=base.verdict_category.value, base_verdict=base.verdict_text,
        cutoff_khz=round(base.detected_cutoff_hz / 1000, 2), brickwall=base.has_brickwall,
        slope=round(base.cliff_slope_db_per_khz, 1), zone=zone(base.detected_cutoff_hz),
        grid_z=None if base.mp3_grid_z is None else round(base.mp3_grid_z, 2),
        aac_z=None if base.aac_grid_z is None else round(base.aac_grid_z, 2),
        decisive=";".join(map(str, decisive)),
        new_cat=after.verdict_category.value, new_verdict=after.verdict_text,
        changed=after.verdict_category != base.verdict_category or after.verdict_text != base.verdict_text,
    )


# ------------------------------------------------------------------------------------------------ corpora
SCORE_KEYS = ["corpus", "file", "expected", "chain", "mode", "base_cat", "base_verdict", "cutoff_khz", "brickwall", "slope", "zone",
              "grid_z", "aac_z", "decisive", "new_cat", "new_verdict", "changed", "base_score", "new_score", "error"]


def score(expected: str, cat: str) -> str:
    if expected == "unverified":
        return "info"
    if cat == "error":
        return "FAIL"
    if expected == "genuine":
        return "ok" if cat == "genuine" else "FAIL"
    if expected == "fake":
        return "ok" if cat == "fake" else ("partial" if cat == "suspicious" else "FAIL")
    if expected == "not_fake":
        return "ok" if cat in ("genuine", "suspicious") else "FAIL"
    if expected == "inconclusive":
        return "ok" if cat == "suspicious" else "FAIL"
    return "?"


def corpus_job(job):
    corpus, entry, mode = job
    row = dict(corpus=corpus, file=entry["file"], expected=entry["expected"], chain=entry.get("chain", ""), mode=mode)
    try:
        row.update(row_for(*both(SAMPLES / corpus / entry["file"], mode)))
        row.update(base_score=score(row["expected"], row["base_cat"]), new_score=score(row["expected"], row["new_cat"]))
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:160]
    return row


def run_corpora(out: Path, workers: int):
    jobs = []
    for corpus in ("corpus", "corpus_holdout"):
        with open(SAMPLES / corpus / "results.csv", newline="", encoding="utf-8") as fh:
            for e in csv.DictReader(fh):
                # The veto is only ever called in the lossless branch; MP3 containers can't change.
                if Path(e["file"]).suffix.lower() == ".mp3":
                    continue
                for m in ("fast", "deep"):
                    jobs.append((corpus, e, m))
    with open(out, "w", newline="", encoding="utf-8") as fh, ProcessPoolExecutor(workers) as ex:
        w = csv.DictWriter(fh, SCORE_KEYS)
        w.writeheader()
        for i, r in enumerate(ex.map(corpus_job, jobs, chunksize=2)):
            w.writerow(r)
            fh.flush()
            if i % 50 == 0 or r.get("decisive"):
                print(f"{i}/{len(jobs)} {r['corpus']} {r['mode']} {r['file']} {r.get('decisive', '')} {r.get('base_cat')}->{r.get('new_cat')}", flush=True)


# -------------------------------------------------------------------------------------------- test suites
def run_tests():
    analyzer._is_smooth_mastering_lowpass = no_gate
    loader = unittest.TestLoader()
    suite = unittest.TestSuite([loader.discover(str(HERE), pattern=p) for p in ("test_full_suite.py", "test_analyzer_verdicts.py")])
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    print("\nFAILED WITHOUT THE GATE:")
    for t, _ in res.failures + res.errors:
        print("  ", t.id())


# ---------------------------------------------------------------------------------------------- library
LIB_KEYS = ["pick", "file", "mode", "base_cat", "base_verdict", "cutoff_khz", "brickwall", "slope", "zone", "grid_z", "aac_z", "decisive",
            "new_cat", "new_verdict", "changed", "album_base_cat", "album_new_cat", "album_new_verdict", "error"]
LOSSLESS = ("*.flac", "*.wav", "*.m4a", "*.aif", "*.aiff")


def fetch(pick: str, dest: Path):
    kind, rel = pick.split(":", 1)
    names = " -o ".join(f"-iname {shlex.quote(p)}" for p in LOSSLESS)
    if kind == "dir":
        cmd = f"cd ~/media/music && find {shlex.quote(rel)} -maxdepth 1 \\( {names} \\) -print0 | tar cf - --null -T -"
    else:
        cmd = f"cd ~/media/music && tar cf - {shlex.quote(rel)}"
    dest.mkdir(parents=True)
    out = []
    with subprocess.Popen(["ssh", "home-server", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as p:
        with tarfile.open(fileobj=p.stdout, mode="r|") as t:
            for i, m in enumerate(t):
                if m.isfile():
                    local = dest / f"{i:03d}{Path(m.name).suffix.lower()}"
                    with open(local, "wb") as fh:
                        shutil.copyfileobj(t.extractfile(m), fh)
                    out.append((m.name, local))
    return out


def lib_job(job):
    pick, name, path, mode = job
    row = dict(pick=pick, file=name, mode=mode)
    try:
        base, dec, new = both(path, mode)
        row.update(row_for(base, dec, new))
        return row, base, new
    except Exception as e:  # noqa: BLE001
        row["error"] = repr(e)[:160]
        return row, None, None


def run_library(picks: Path, out: Path, tmp: Path, workers: int, modes: list[str]):
    items = [ln for ln in picks.read_text(encoding="utf-8").splitlines() if ln.strip()]
    with open(out, "w", newline="", encoding="utf-8") as fh, ProcessPoolExecutor(workers) as ex, ThreadPoolExecutor(1) as net:
        w = csv.DictWriter(fh, LIB_KEYS)
        w.writeheader()
        ahead = net.submit(fetch, items[0], tmp / "0")
        for i, pick in enumerate(items):
            try:
                files = ahead.result()
            except Exception as e:  # noqa: BLE001
                files = []
                w.writerow(dict(pick=pick, error=repr(e)[:160]))
            if i + 1 < len(items):
                ahead = net.submit(fetch, items[i + 1], tmp / str(i + 1))
            for mode in modes:
                done = list(ex.map(lib_job, [(pick, n, p, mode) for n, p in files]))
                if pick.startswith("dir:"):
                    bases = [b for _, b, _ in done if b is not None]
                    news = [(n or b) for _, b, n in done if b is not None]
                    # Fresh objects for the gate-free side, where the two variants share one.
                    import copy
                    news = [copy.copy(r) for r in news]
                    analyzer.apply_album_consistency(bases)
                    analyzer.apply_album_consistency(news)
                    k = 0
                    for row, b, _ in done:
                        if b is not None:
                            row.update(album_base_cat=bases[k].verdict_category.value, album_new_cat=news[k].verdict_category.value,
                                       album_new_verdict=news[k].verdict_text)
                            k += 1
                w.writerows(r for r, _, _ in done)
                fh.flush()
            shutil.rmtree(tmp / str(i), ignore_errors=True)
            ch = sum(1 for r, _, _ in done if r.get("changed"))
            print(i + 1, len(items), len(files), pick, "changed" if ch else "", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("corpus")
    c.add_argument("out", type=Path)
    c.add_argument("--workers", type=int, default=3)
    sub.add_parser("tests")
    lib = sub.add_parser("library")
    lib.add_argument("picks", type=Path), lib.add_argument("out", type=Path), lib.add_argument("tmp", type=Path)
    lib.add_argument("--workers", type=int, default=3)
    lib.add_argument("--modes", default="fast,deep")
    a = ap.parse_args()
    if a.cmd == "corpus":
        run_corpora(a.out, a.workers)
    elif a.cmd == "tests":
        run_tests()
    else:
        run_library(a.picks, a.out, a.tmp, a.workers, a.modes.split(","))
