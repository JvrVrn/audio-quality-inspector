"""Run the analyzer over the corpus built by build_corpus.py and score it against manifest.json.

Writes <root>/results.csv and results.md, and prints a summary.
Usage: .venv\\Scripts\\python.exe tests\\run_corpus.py [--root DIR] [--fast-only] [--workers N] [--features]
  --root DIR   corpus folder (default tests/test_samples/corpus, the regression baseline)
  --features   also record the rule features for every file and mode (hole stats, hf/ref ratio,
               noise-floor step, p50 cliff, rule1/rule2, codec edge, MP3 and AAC grids, and the MP3 lattice
               on .mp3 files), whether or not
               the verdict used them. Both grids are measured on every container, lossy included.
               Costs a second decode and ~0.5 s per file.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import analyzer  # noqa: E402
from core.analyzer import apply_album_consistency, evaluate_track  # noqa: E402
from core.decoder import decode_audio  # noqa: E402
from core.metadata import get_track_info  # noqa: E402
from core.models import VerdictCategory  # noqa: E402

ROOT = Path(__file__).resolve().parent / "test_samples" / "corpus"


def features(path: Path, mode: str) -> dict:
    """The rule inputs evaluate_track computes lazily, measured unconditionally."""
    stereo: list = []
    samples, sr, _ = decode_audio(path, mode=mode, stereo_out=stereo)
    if len(samples) == 0 or float(abs(samples).max()) < analyzer.SILENCE_PEAK_THRESHOLD:
        return {}
    dbg: dict = {}
    out = analyzer._analyze_spectrum_details(samples, sr, debug=dbg)
    h = analyzer._hf_hole_stats(samples, sr)
    step = analyzer._noise_floor_step(samples, sr)
    edge = analyzer._codec_edge(samples, sr)
    grid = analyzer._mp3_grid(stereo, sr)
    aac = analyzer._aac_grid(stereo, sr, mode)
    lat = analyzer._mp3_lattice(stereo, sr, mode) if path.suffix.lower() == ".mp3" else None
    return dict(
        hf_holes=round(h.hf_holes_pct, 2), ref_holes=round(h.ref_holes_pct, 2), ratio=round(h.ratio, 2),
        coverage=round(h.hf_coverage, 2), hf_cells=h.hf_cells, ref_cells=h.ref_cells, measurable=h.measurable,
        hf_upper=round(h.hf_holes_upper, 2) if h.hf_holes_upper is not None else None,
        ratio_upper=round(h.ratio_upper, 2) if h.ratio_upper is not None else None,
        bw_p50_khz=round(out[5] / 1000, 2) if out[5] else None, slope_p50=round(out[6], 1),
        rule1=bool(dbg.get("rule1", False)), rule2=bool(dbg.get("rule2", False)),
        floor_step_khz=round(step[0] / 1000, 2) if step else None, floor_step_db=round(step[1], 1) if step else None,
        edge_khz=round(edge.edge_hz / 1000, 3) if edge else None, edge_drop_db=round(edge.drop_db, 1) if edge else None,
        edge_blocks=edge.blocks if edge else None, edge_iqr_hz=round(edge.block_iqr_hz, 1) if edge else None,
        grid_z=round(grid.z, 2) if grid else None, grid_offset=grid.offset if grid else None,
        grid_drop=round(grid.drop, 4) if grid else None, grid_windows=grid.windows if grid else None,
        aac_z=round(aac.z, 2) if aac else None, aac_offset=aac.offset if aac else None,
        aac_shape=aac.shape if aac else None, aac_drop=round(aac.drop, 4) if aac else None,
        lattice_hit=round(lat.hit, 4) if lat else None, lattice_eligible=lat.eligible if lat else None,
        lattice_granules=lat.granules if lat else None,
    )


FEATURE_KEYS = ["hf_holes", "ref_holes", "ratio", "coverage", "hf_cells", "ref_cells", "measurable",
                "hf_upper", "ratio_upper",
                "bw_p50_khz", "slope_p50", "rule1", "rule2", "floor_step_khz", "floor_step_db",
                "edge_khz", "edge_drop_db", "edge_blocks", "edge_iqr_hz",
                "grid_z", "grid_offset", "grid_drop", "grid_windows",
                "aac_z", "aac_offset", "aac_shape", "aac_drop",
                "lattice_hit", "lattice_eligible", "lattice_granules"]


def analyze(job: tuple[Path, str, str, bool]):
    root, rel, mode, want_features = job
    path = root / rel
    t0 = time.perf_counter()
    r = evaluate_track(get_track_info(path), mode=mode)
    r.spectrogram = None  # keep the pickle small
    runtime = time.perf_counter() - t0
    f = features(path, mode) if want_features else {}
    return rel, mode, r, f, runtime


def score(expected: str, cat: VerdictCategory) -> str:
    c = cat.value
    if expected == "unverified":
        return "info"
    if c == "error":
        return "FAIL"
    if expected == "genuine":
        return "ok" if c == "genuine" else "FAIL"
    if expected == "fake":
        return "ok" if c == "fake" else ("partial" if c == "suspicious" else "FAIL")
    if expected == "not_fake":
        return "ok" if c in ("genuine", "suspicious") else "FAIL"
    if expected == "inconclusive":
        return "ok" if c == "suspicious" else "FAIL"
    return "?"


def main() -> None:
    ap = argparse.ArgumentParser(description="Score the analyzer against a corpus manifest.")
    ap.add_argument("--root", type=Path, default=ROOT, help="corpus folder (default: the baseline corpus)")
    ap.add_argument("--fast-only", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--features", action="store_true", help="record rule features for every file")
    args = ap.parse_args()
    root = args.root.resolve()
    entries = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    modes = ["fast"] if args.fast_only else ["fast", "deep"]
    jobs = [(root, e["file"], m, args.features) for e in entries for m in modes]
    results: dict[tuple[str, str], object] = {}
    feats: dict[tuple[str, str], dict] = {}
    runtimes: dict[tuple[str, str], float] = {}
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, (rel, mode, r, f, rt) in enumerate(ex.map(analyze, jobs, chunksize=2), 1):
            results[(rel, mode)] = r
            feats[(rel, mode)] = f
            runtimes[(rel, mode)] = rt
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)

    # The GUI runs album consistency once per batch over fast results grouped by folder.
    raw_fast = {rel: (r.verdict_category, r.verdict_text) for (rel, m), r in results.items() if m == "fast"}
    apply_album_consistency([r for (rel, m), r in results.items() if m == "fast"])

    rows = []
    for e in entries:
        row = dict(file=e["file"], expected=e["expected"], chain=e["chain"])
        for m in modes:
            r = results[(e["file"], m)]
            row[f"{m}_cat"] = r.verdict_category.value
            row[f"{m}_verdict"] = r.verdict_text
            row[f"{m}_cutoff_khz"] = round(r.detected_cutoff_hz / 1000, 2)
            row[f"{m}_brickwall"] = r.has_brickwall
            row[f"{m}_slope"] = round(r.cliff_slope_db_per_khz, 1)
            row[f"{m}_score"] = score(e["expected"], r.verdict_category)
            row[f"{m}_confidence"] = round(r.confidence, 3)
            row[f"{m}_runtime_s"] = round(runtimes[(e["file"], m)], 2)
            if args.features:
                for k in FEATURE_KEYS:
                    row[f"{m}_{k}"] = feats[(e["file"], m)].get(k)
        raw_cat, _ = raw_fast[e["file"]]
        row["fast_raw_cat"] = raw_cat.value
        row["album_rescued"] = raw_cat != results[(e["file"], "fast")].verdict_category
        row["explanation"] = results[(e["file"], modes[-1])].explanation
        rows.append(row)

    with open(root / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---------------------------------------------------------------- summary
    lines = ["# Corpus results", ""]
    for m in modes:
        by_group = defaultdict(Counter)
        for row in rows:
            group = row["file"].split("/")[0]
            by_group[(group, row["expected"])][row[f"{m}_score"]] += 1
        lines += [f"## {m} mode", "", "| folder | expected | ok | partial (suspicious) | FAIL | total |", "|---|---|---|---|---|---|"]
        for (g, exp), c in sorted(by_group.items()):
            if exp == "unverified":
                continue
            lines.append(f"| {g} | {exp} | {c['ok']} | {c['partial']} | {c['FAIL']} | {sum(c.values())} |")
        tot = Counter(row[f"{m}_score"] for row in rows if row["expected"] != "unverified")
        lines += ["", f"**Total {m}: {tot['ok']} ok, {tot['partial']} partial, {tot['FAIL']} FAIL of {sum(tot.values())}**", ""]

    lines += ["## Misses (fast or deep not ok)", "", "| file | expected | chain | fast | deep | cutoff f/d kHz | bw f/d | slope f/d |", "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        if row["expected"] == "unverified":
            continue
        if any(row[f"{m}_score"] != "ok" for m in modes):
            d = modes[-1]
            lines.append(
                f"| {row['file']} | {row['expected']} | {row['chain']} | {row['fast_verdict']} | {row[d + '_verdict']} | "
                f"{row['fast_cutoff_khz']}/{row[d + '_cutoff_khz']} | {row['fast_brickwall']}/{row[d + '_brickwall']} | "
                f"{row['fast_slope']}/{row[d + '_slope']} |"
            )
    lines += ["", "## Real-world library files (unverified provenance)", "", "| file | chain | fast | deep | cutoff f/d kHz |", "|---|---|---|---|---|"]
    for row in rows:
        if row["expected"] == "unverified":
            d = modes[-1]
            lines.append(f"| {row['file']} | {row['chain']} | {row['fast_verdict']} | {row[d + '_verdict']} | {row['fast_cutoff_khz']}/{row[d + '_cutoff_khz']} |")
    rescued = [row["file"] for row in rows if row["album_rescued"]]
    lines += ["", f"Album-consistency changed {len(rescued)} fast verdicts: {', '.join(rescued) or 'none'}", ""]
    (root / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
