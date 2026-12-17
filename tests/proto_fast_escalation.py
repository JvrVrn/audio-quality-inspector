"""PROTOTYPE (throwaway, wayfinder ticket 06): escalate borderline fast-mode verdicts.

Question: which fast-mode results are borderline, and does decoding more 10 s windows for just
those files move them to the deep verdict within the runtime budget?

Fast mode decodes 3 x 10 s windows at 20/50/75 % of a track. This script swaps in a copy of
core.decoder._decode_multi_window whose window fractions can be set per job, and runs
evaluate_track with:
    fast  (0.20, 0.50, 0.75)                                  -- today
    E3    fast + 0.35, 0.62, 0.90                             -- 3 more windows
    E6    fast + 0.10, 0.30, 0.40, 0.60, 0.82, 0.90           -- 6 more windows
    deep  mode="deep"
Tracks of 45 s or less never use the windows (fast decodes them sequentially), so their
escalation is simply deep mode.

Every file gets the escalated verdicts, so any trigger set can be scored offline afterwards
(`report`): a file takes the escalated verdict when it triggers, else keeps its fast verdict.

Usage:
  .venv/bin/python tests/proto_fast_escalation.py run-corpora OUT.csv [--workers 3]
  .venv/bin/python tests/proto_fast_escalation.py run-library DIR OUT.csv [--workers 3]
  .venv/bin/python tests/proto_fast_escalation.py report CORPORA.csv LIBRARY.csv [LIBRARY2.csv ...]
"""
from __future__ import annotations

import argparse
import csv
import inspect
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core.decoder as dec  # noqa: E402
from core.analyzer import evaluate_track  # noqa: E402
from core.metadata import get_track_info  # noqa: E402
from run_corpus import features, score  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "test_samples"
SHORT_S = 45.0  # decode_audio uses the windows only above 30 + 15 s

VARIANTS = {
    "fast": (0.20, 0.50, 0.75),
    "E3": (0.20, 0.35, 0.50, 0.62, 0.75, 0.90),
    "E6": (0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.75, 0.82, 0.90),
}

# --- patch: same function, fractions from a module global, 10 s windows whatever their count ---
_src = inspect.getsource(dec._decode_multi_window)
_old = "fractions = (0.20, 0.50, 0.75)\n    window_sec = sample_window_seconds / len(fractions)"
assert _old in _src, "decoder changed; update the prototype patch"
exec(_src.replace(_old, "fractions = _PROTO_FRACS\n    window_sec = 10.0"), dec.__dict__)
dec._PROTO_FRACS = VARIANTS["fast"]


def _evaluate(path: Path, variant: str):
    ti = get_track_info(path)
    t0 = time.perf_counter()
    if variant == "deep":
        r = evaluate_track(ti, mode="deep")
    else:
        dec._PROTO_FRACS = VARIANTS[variant]
        try:
            r = evaluate_track(ti, mode="fast")
        finally:
            dec._PROTO_FRACS = VARIANTS["fast"]
    return ti, r, time.perf_counter() - t0


def job(args):
    root, rel, variants, want_features = args
    path = Path(root) / rel
    out = {"file": rel}
    try:
        for v in variants:
            ti, r, rt = _evaluate(path, v)
            out[f"{v}_cat"] = r.verdict_category.value
            out[f"{v}_verdict"] = r.verdict_text
            out[f"{v}_cutoff_khz"] = round(r.detected_cutoff_hz / 1000, 2)
            out[f"{v}_brickwall"] = r.has_brickwall
            out[f"{v}_slope"] = round(r.cliff_slope_db_per_khz or 0.0, 1)
            out[f"{v}_runtime_s"] = round(rt, 3)
        out.update(lossless=ti.is_lossless, nominal_kbps=round(ti.nominal_bitrate_kbps or 0),
                   bitrate_mode=ti.bitrate_mode, duration_s=round(ti.duration_seconds or 0, 1))
        if want_features:
            for k, val in features(path, "fast").items():
                out[f"fast_{k}"] = val
    except Exception as e:  # noqa: BLE001
        out["error"] = repr(e)
    return out


def _run(jobs, out_csv: Path, workers: int, extra: dict[str, dict] | None = None):
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, row in enumerate(ex.map(job, jobs, chunksize=1), 1):
            if extra:
                row.update(extra.get(row["file"], {}))
            rows.append(row)
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)
    keys: list[str] = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out_csv} ({len(rows)} rows)")


def run_corpora(out_csv: Path, workers: int):
    """fast/deep come from results.csv (same HEAD); only the escalations are new."""
    jobs, extra = [], {}
    for corpus in ("corpus", "corpus_holdout"):
        for r in csv.DictReader(open(SAMPLES / corpus / "results.csv")):
            key = f"{corpus}/{r['file']}"
            extra[key] = {"corpus": corpus, "expected": r["expected"], "chain": r["chain"],
                          **{k: r[k] for k in r if k.startswith(("fast_", "deep_"))}}
            jobs.append((str(SAMPLES), key, ("E3", "E6"), False))
    _run(jobs, out_csv, workers, extra)


def run_library(root: Path, out_csv: Path, workers: int):
    exts = {".flac", ".mp3", ".m4a", ".wav"}
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.suffix.lower() in exts)
    jobs = [(str(root), f, ("fast", "E3", "E6", "deep"), True) for f in files]
    _run(jobs, out_csv, workers, {f: {"corpus": root.name, "expected": "unverified"} for f in files})


# ------------------------------------------------------------------------------------- triggers
def _f(r, k):
    v = r.get(k)
    if v in (None, "", "None"):
        return None
    if v in ("True", "False"):
        return v == "True"
    try:
        return float(v)
    except ValueError:
        return v


LOSSLESS_LIMITS = (14.5, 16.8, 17.0, 19.5, 19.8, 20.3, 20.8, 20.85)


def lossy_limits(kbps: float, mode: str):
    cbr, vbr = mode == "CBR", mode in ("VBR", "ABR")
    if kbps >= 300:
        return (16.8, 19.8 if cbr else 19.4), (17.5,)
    if kbps >= 220:
        return (16.8, (19.0 if kbps >= 240 else 18.0) if cbr else 16.8), ()
    lim = [15.5, 12.0] + ([16.2, 16.85] if vbr else [])
    return tuple(lim), ((15.6,) if cbr else ())


def t_limit(r, tol=0.15):
    """Ticket candidate 1: the fast Cutoff (or p50 cliff) within tol kHz of a limit its branch uses."""
    c = _f(r, "fast_cutoff_khz")
    if not c:
        return False
    if r["lossless"] == "True":
        return any(abs(c - L) <= tol for L in LOSSLESS_LIMITS)
    lims, p50_lims = lossy_limits(_f(r, "nominal_kbps") or 0, r.get("bitrate_mode") or "")
    p50 = _f(r, "fast_bw_p50_khz")
    return any(abs(c - L) <= tol for L in lims) or (p50 is not None and any(abs(p50 - L) <= tol for L in p50_lims))


def _veto_zone(r):
    c = _f(r, "fast_cutoff_khz") or 0
    return r["lossless"] == "True" and r.get("fast_brickwall") == "True" and 19.8 < c <= 20.85


def t_straddle(r):
    """Ticket candidate 2: the 99 % hole bound straddles the veto's limits (point clean, bound not)."""
    if not _veto_zone(r):
        return False
    hf, hfu, ra, rau = (_f(r, k) for k in ("fast_hf_holes", "fast_hf_upper", "fast_ratio", "fast_ratio_upper"))
    if hfu is None or rau is None:
        return False
    return (hf < 1.3 <= hfu) or (ra < 1.45 <= rau)


def t_unmeasurable(r):
    """Ticket candidate 3: lossless, Cliff at 19.8-20.85 kHz and a band the bound can't vouch for."""
    if not _veto_zone(r):
        return False
    cov, hfu = _f(r, "fast_coverage"), _f(r, "fast_hf_upper")
    return hfu is None or (cov is not None and cov < 0.1)


def t_grid(r, lo=2.5, hi=7.5):
    """Extra: lossless with a grid z near its 4 / 6 limits (Ferrier from256: 5.5 fast, 0.7 deep)."""
    z = _f(r, "fast_grid_z")
    return r["lossless"] == "True" and z is not None and lo <= z < hi


def t_lowcliff(r):
    """Extra: lossy container > 96 kbps whose fast Cutoff sits at or below the 12 kHz rules (Django)."""
    c = _f(r, "fast_cutoff_khz")
    return r["lossless"] != "True" and (_f(r, "nominal_kbps") or 0) > 96 and c is not None and 0 < c <= 12.15


def t_weakcliff(r, max_slope=30.0):
    """Extra: a brickwall the detector barely accepted (slope < 30 dB/kHz; its floor is 18-22)."""
    return r.get("fast_brickwall") == "True" and (_f(r, "fast_slope") or 0) < max_slope


def t_covedge(r):
    """Extra: veto zone with hf coverage just above the veto's 0.1 floor (Clemencic, Villancicos)."""
    cov = _f(r, "fast_coverage")
    return _veto_zone(r) and cov is not None and 0.1 <= cov < 0.15


TRIGGERS = {"limit": t_limit, "straddle": t_straddle, "unmeas": t_unmeasurable, "grid": t_grid, "lowcliff": t_lowcliff,
            "weakcliff": t_weakcliff, "covedge": t_covedge}
SRCS = ("corpus", "corpus_holdout", "lib_random", "lib_early")
SETS = {
    "ticket (limit|straddle|unmeas)": ("limit", "straddle", "unmeas"),
    "ticket + lowcliff": ("limit", "straddle", "unmeas", "lowcliff"),
    "ticket + lowcliff + grid": ("limit", "straddle", "unmeas", "lowcliff", "grid"),
    "lowcliff only": ("lowcliff",),
    "veto zone (straddle|unmeas)": ("straddle", "unmeas"),
    "veto zone + lowcliff": ("straddle", "unmeas", "lowcliff"),
    "veto zone + covedge": ("straddle", "unmeas", "covedge"),
    "weakcliff only": ("weakcliff",),
    "veto zone + covedge + weakcliff": ("straddle", "unmeas", "covedge", "weakcliff"),
    "everything (escalate all)": None,
}


def report(corpora_csv: Path, library_csvs: list[Path]):
    rows = [dict(r, src=r["corpus"]) for r in csv.DictReader(open(corpora_csv))]
    for p in library_csvs:
        rows += [dict(r, src="lib_random" if r["corpus"] == "libs" else "lib_early") for r in csv.DictReader(open(p))]
    rows = [r for r in rows if not r.get("error") and r.get("fast_cat")]
    for r in rows:
        r["_short"] = (_f(r, "duration_s") or 0) <= SHORT_S
        for v in ("E3", "E6"):  # short tracks: escalation == deep
            if r["_short"]:
                r[f"{v}_cat"], r[f"{v}_runtime_s"] = r["deep_cat"], r["deep_runtime_s"]
        r["_trig"] = {k: fn(r) for k, fn in TRIGGERS.items()}

    print("\n## Single triggers: share of files")
    print("| trigger | corpus | holdout | library random | library early-digital |\n|---|---|---|---|---|")
    for k in TRIGGERS:
        cells = []
        for src in SRCS:
            sub = [r for r in rows if r["src"] == src]
            n = sum(r["_trig"][k] for r in sub)
            cells.append(f"{n}/{len(sub)} ({100 * n / max(1, len(sub)):.1f} %)")
        print(f"| {k} | " + " | ".join(cells) + " |")

    print("\n## Fast/deep disagreements and what each escalation does to them")
    for r in rows:
        if r["fast_cat"] != r["deep_cat"]:
            trig = ",".join(k for k, v in r["_trig"].items() if v) or "-"
            print(f"- {r['src']}: {r['file']} (exp {r['expected']}): fast {r['fast_cat']} / deep {r['deep_cat']}"
                  f" / E3 {r['E3_cat']} / E6 {r['E6_cat']}; triggers: {trig}")

    for v in ("E3", "E6"):
        print(f"\n## Trigger sets with {v}")
        print("| set | triggered (corpus / holdout / lib random / lib early) | disagreements -> deep | ok: corpus | ok: holdout"
              " | lost ok | gained ok | random-library verdict changes | random library median / p95 s |")
        print("|---|---|---|---|---|---|---|---|---|")
        for name, keys in SETS.items():
            def fires(r):
                return True if keys is None else any(r["_trig"][k] for k in keys)
            trig = {src: sum(fires(r) for r in rows if r["src"] == src) for src in SRCS}
            dis = [r for r in rows if r["fast_cat"] != r["deep_cat"]]
            fixed = sum(fires(r) and r[f"{v}_cat"] == r["deep_cat"] for r in dis)
            ok = {}
            lost, gained = [], []
            for src in ("corpus", "corpus_holdout"):
                n = 0
                for r in rows:
                    if r["src"] != src:
                        continue
                    cat = r[f"{v}_cat"] if fires(r) else r["fast_cat"]
                    s_new, s_old = score_s(r["expected"], cat), r["fast_score"]
                    n += s_new == "ok"
                    if s_old == "ok" and s_new != "ok":
                        lost.append(r["file"])
                    if s_old != "ok" and s_new == "ok":
                        gained.append(r["file"])
                ok[src] = n
            lib = [r for r in rows if r["src"] == "lib_random"]
            changes = sum(fires(r) and r[f"{v}_cat"] != r["fast_cat"] for r in lib)
            t = [float(r["fast_runtime_s"]) + (float(r[f"{v}_runtime_s"]) if fires(r) else 0.0) for r in lib]
            med = statistics.median(t) if t else 0
            p95 = sorted(t)[int(0.95 * (len(t) - 1))] if t else 0
            print(f"| {name} | {' / '.join(str(trig[s]) for s in SRCS)} | {fixed}/{len(dis)} "
                  f"| {ok['corpus']} | {ok['corpus_holdout']} | {len(lost)} | {len(gained)} | {changes} | {med:.2f} / {p95:.2f} |")
            for f in lost:
                print(f"|   lost: {f} |||||||||")

    lib = [r for r in rows if r["src"] == "lib_random"]
    if lib:
        t = [float(r["fast_runtime_s"]) for r in lib]
        d = [float(r["deep_runtime_s"]) for r in lib]
        print(f"\nlibrary baseline: fast median {statistics.median(t):.2f} s, p95 {sorted(t)[int(.95 * (len(t) - 1))]:.2f} s;"
              f" deep median {statistics.median(d):.2f} s")
        for v in ("E3", "E6"):
            e = [float(r[f"{v}_runtime_s"]) for r in lib if not r["_short"]]
            print(f"  {v} alone on full tracks: median {statistics.median(e):.2f} s")


def score_s(expected: str, cat: str) -> str:
    from core.models import VerdictCategory
    return score(expected, VerdictCategory(cat))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run-corpora", "run-library", "report"])
    ap.add_argument("args", nargs="+")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "run-corpora":
        run_corpora(Path(a.args[0]), a.workers)
    elif a.cmd == "run-library":
        run_library(Path(a.args[0]), Path(a.args[1]), a.workers)
    else:
        report(Path(a.args[0]), [Path(p) for p in a.args[1:]])


if __name__ == "__main__":
    main()
