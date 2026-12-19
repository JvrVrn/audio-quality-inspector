"""Paired runtime of evaluate_track across several versions of core/ (throwaway tool).

Each version runs in its own process, files are interleaved and the version order is shuffled, so
machine drift hits every version alike. Nothing else may run meanwhile. Export the versions first:

    git archive fae6540 core | tar -x -C DIR/start     (the analyzer-precision map's start)
    git archive HEAD core | tar -x -C DIR/head

Usage: .venv\\Scripts\\python.exe tests\\proto_paired_runtime.py FOLDER_GLOB DIR/start DIR/head . [--reps 3]
The first version is the baseline; "." is the working tree. Also says whether each version's results
(verdict, confidence, explanation, grid z) equal the second one's.
"""
import argparse
import glob
import json
import random
import statistics as st
import subprocess
import sys

CHILD = '''
import sys, time, json
sys.path.insert(0, sys.argv[1])
from core.metadata import get_track_info
from core.analyzer import evaluate_track
for line in sys.stdin:
    f, m = json.loads(line)
    ti = get_track_info(f)
    t = time.perf_counter()
    r = evaluate_track(ti, m)
    e = time.perf_counter() - t
    print(json.dumps([e, r.verdict_text, r.confidence, r.explanation,
                      getattr(r, "mp3_grid_z", None), getattr(r, "aac_grid_z", None)]), flush=True)
'''


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", help="glob, e.g. tests/test_samples/corpus/_sources/*.flac")
    ap.add_argument("versions", nargs="+", help="folders that contain core/")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--modes", nargs="+", default=["fast", "deep"])
    args = ap.parse_args()
    files, versions = sorted(glob.glob(args.files)), args.versions
    procs = {v: subprocess.Popen([sys.executable, "-c", CHILD, v], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True) for v in versions}

    def ask(v, f, m):
        procs[v].stdin.write(json.dumps([f, m]) + "\n")
        procs[v].stdin.flush()
        return json.loads(procs[v].stdout.readline())

    for v in versions:
        ask(v, files[0], "fast")  # warm up imports and caches
    for m in args.modes:
        times = {v: {f: [] for f in files} for v in versions}
        seen = {}
        for _ in range(args.reps):
            for f in files:
                for v in random.sample(versions, len(versions)):
                    a = ask(v, f, m)
                    times[v][f].append(a[0])
                    seen[v, f] = a[1:]
        base = {f: st.median(times[versions[0]][f]) for f in files}
        for v in versions:
            t = {f: st.median(times[v][f]) for f in files}
            added = [t[f] - base[f] for f in files]
            rel = [t[f] / base[f] - 1 for f in files]
            same = all(seen[v, f] == seen[versions[min(1, len(versions) - 1)], f] for f in files)
            print(f"{m} {v}: median {st.median(t.values()):.2f} s, added {st.median(added):+.2f} s "
                  f"(max {max(added):+.2f}), {st.median(rel):+.0%} (max {max(rel):+.0%}), same results {same}")
    for p in procs.values():
        p.stdin.close()
        p.wait()


if __name__ == "__main__":
    main()
