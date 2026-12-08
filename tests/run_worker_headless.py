"""Run the GUI's BatchScanWorker headless over a folder: checks for errors and per-track runtime.

Usage: .venv\\Scripts\\python.exe tests\\run_worker_headless.py FOLDER [--mode fast|deep]
Prints a summary: tracks, errors, verdict counts, album-consistency changes, and the time
between consecutive results (the per-track cost a user sees, single-threaded as in the app).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from gui.worker import BatchScanWorker  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--mode", default="fast", choices=["fast", "deep"])
    args = ap.parse_args()

    app = QCoreApplication(sys.argv)
    worker = BatchScanWorker([args.folder], scan_mode=args.mode)
    results, gaps, before = [], [], {}
    last = [time.perf_counter()]

    def on_result(r):
        now = time.perf_counter()
        gaps.append((now - last[0], r.track_info.file_name))
        last[0] = now
        results.append(r)
        before[id(r)] = r.verdict_category

    def on_finished(total, fakes):
        print(f"finished: {total} tracks, {fakes} fake")
        app.quit()

    worker.sig_track_result.connect(on_result)
    worker.sig_finished.connect(on_finished)
    t0 = time.perf_counter()
    worker.start()
    app.exec()
    worker.wait()
    wall = time.perf_counter() - t0

    errors = [r for r in results if r.verdict_category.value == "error"]
    changed = [r for r in results if before[id(r)] != r.verdict_category]
    print(f"mode {args.mode}: {len(results)} results in {wall:.0f} s, {len(errors)} errors")
    for r in errors:
        print("  ERROR", r.track_info.file_path, r.error_message)
    print("verdicts:", dict(Counter(r.verdict_category.value for r in results)))
    print(f"album consistency changed {len(changed)} verdicts:", [r.track_info.file_name for r in changed][:10])
    g = sorted(x for x, _ in gaps)
    print(f"per-track seconds: median {g[len(g) // 2]:.2f}, p95 {g[int(len(g) * 0.95)]:.2f}, max {g[-1]:.2f}")
    for s, name in sorted(gaps, reverse=True)[:5]:
        print(f"  slowest {s:.2f}s {name}")


if __name__ == "__main__":
    main()
