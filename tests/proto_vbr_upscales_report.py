"""Throwaway prototype for the "Catch MP3 -> V0 Upscales" wayfinder ticket: simulates the
candidate VBR Upscale rules on every MP3 in corpus/, corpus_holdout/ and the V1/V3/V4/V5 ladder,
and prints the before/after tables used in the ticket's findings asset.

Inputs: <corpus>/vbr_upscale_features.csv (proto_vbr_upscales.py), grid_results*.csv
(proto_mp3_grid.py, 3 x 1 s, k = 2) and _proto_vbr_ladder/ladder_results.csv (proto_vbr_ladder.py).

    .venv\\Scripts\\python.exe tests\\proto_vbr_upscales_report.py
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

S = Path(__file__).resolve().parent / "test_samples"

# Rule A: a 128k-style lowpass (above LAME's sfb21 edge, at or below the 128k / V5 lowpass)
# in a VBR file at a bitrate no V5 reaches, with the 128k encode's 12-16 kHz holes.
A_CUT = (16.2, 16.85)
A_KBPS = 170
A_HOLES = 2.0
# Rule B: an sfb21 cliff (which genuine V0-V3 also show) plus 128k holes plus a deep container grid.
B_CUT = (15.9, 16.2)
B_KBPS = 180
B_HOLES = 3.0
B_DROP = 0.33
# Rule D: a V2/V3 lowpass at a bitrate above any genuine V2/V3 -> Suspicious.
D_CUT = (17.9, 18.95)
D_KBPS = 220
MIN_CELLS = 40000


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_rows() -> list[dict]:
    grid = {}
    for c, name in [("corpus", "grid_results.csv"), ("corpus_holdout", "grid_results.csv"),
                    ("corpus_holdout", "grid_results_thankyouscientist.csv"), ("_proto_vbr_ladder", "grid_results.csv")]:
        p = S / c / name
        if p.exists():
            for g in csv.DictReader(open(p, encoding="utf-8")):
                grid[(c, g["file"])] = _f(g.get("k2_all_drop"))
    rows = []
    for c in ("corpus", "corpus_holdout"):
        for r in csv.DictReader(open(S / c / "vbr_upscale_features.csv", encoding="utf-8")):
            rows.append(dict(src=c, file=r["file"], expected=r["expected"], chain=r["chain"], mode=r["mode"],
                             kbps=_f(r["kbps"]), drop=grid.get((c, r["file"])),
                             **{m: dict(cat=r[f"{m}_verdict"], score=r[f"{m}_score"], cut=_f(r[f"{m}_cutoff_khz"]),
                                        bw=r["fast_brickwall"] == "True", ref=_f(r[f"{m}_ref_holes"]))
                                for m in ("fast", "deep")}))
    p = S / "_proto_vbr_ladder" / "ladder_results.csv"
    for r in csv.DictReader(open(p, encoding="utf-8")):
        rows.append(dict(src="ladder", file=r["file"], expected="genuine", chain=f"lossless -> mp3 VBR V{r['level']} (ladder)",
                         mode=r["mode"], kbps=_f(r["kbps"]), drop=grid.get(("_proto_vbr_ladder", r["file"])),
                         **{m: dict(cat=r[f"{m}_verdict"], score="ok" if r[f"{m}_cat"] == "genuine" else "FAIL",
                                    cut=_f(r[f"{m}_cutoff_khz"]), bw=r[f"{m}_brickwall"] == "True",
                                    ref=_f(r[f"{m}_ref_holes"]), cells=_f(r[f"{m}_ref_cells"]))
                            for m in ("fast", "deep")}))
    return rows


def rule(row: dict, m: str, with_b: bool, with_d: bool) -> str | None:
    """'fake' / 'suspicious' when a candidate rule fires, else None."""
    if row["mode"] not in ("VBR", "ABR") or row["kbps"] is None:
        return None
    d = row[m]
    if not d["bw"] or d["cut"] is None:
        return None
    k, cut, ref = row["kbps"], d["cut"], d["ref"] or 0.0
    if A_CUT[0] < cut <= A_CUT[1] and k >= A_KBPS and ref >= A_HOLES:
        return "fake"
    if with_b and B_CUT[0] <= cut <= B_CUT[1] and k >= B_KBPS and ref >= B_HOLES and (row["drop"] or 0) >= B_DROP:
        return "fake"
    if with_d and D_CUT[0] <= cut <= D_CUT[1] and k >= D_KBPS:
        return "suspicious"
    return None


def rescore(expected: str, old: str, new_cat: str | None) -> str:
    if new_cat is None or expected == "unverified":
        return old if expected != "unverified" else "info"
    if expected == "fake":
        return "ok" if new_cat == "fake" else "partial"
    return "FAIL"  # a genuine file flagged


def main() -> None:
    rows = load_rows()
    configs = [("A", False, False), ("A+B", True, False), ("A+B+D", True, True)]
    for m in ("fast", "deep"):
        print(f"\n## {m} mode: score per chain (VBR/ABR rows only change)\n")
        chains = sorted({(r["src"], r["chain"]) for r in rows if r["mode"] in ("VBR", "ABR")})
        print("| corpus | chain | n | before | " + " | ".join(c[0] for c in configs) + " |")
        print("|---|---|---|---|" + "---|" * len(configs))
        for src, ch in chains:
            sub = [r for r in rows if r["src"] == src and r["chain"] == ch]
            def fmt(cnt: Counter) -> str:
                return " / ".join(f"{cnt[k]}" for k in ("ok", "partial", "FAIL")) if sub[0]["expected"] != "unverified" else \
                    f"{sum(1 for _ in sub)} info"
            before = Counter(r[m]["score"] for r in sub)
            cells = []
            for _, wb, wd in configs:
                cells.append(fmt(Counter(rescore(r["expected"], r[m]["score"], rule(r, m, wb, wd)) for r in sub)))
            print(f"| {src} | {ch} | {len(sub)} | {fmt(before)} | " + " | ".join(cells) + " |")
        print(f"\n### {m}: every row any rule fires on\n")
        print("| corpus | file | expected | kbps | cutoff | 12-16 holes % | drop | before | A+B+D |")
        print("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            nc = rule(r, m, True, True)
            if nc:
                d = r[m]
                print(f"| {r['src']} | {r['file'].split('/')[-1]} | {r['expected']} | {r['kbps']:.0f} | {d['cut']:.2f} | "
                      f"{d['ref']:.2f} | {'' if r['drop'] is None else round(r['drop'], 3)} | "
                      f"{d['cat']} | {nc} |")


if __name__ == "__main__":
    main()
