"""Throwaway prototype for the "Catch MP3 -> V0 Upscales" wayfinder ticket.

Joins results.csv (per-file features from run_corpus.py --features), grid_results.csv
(container-grid depth from proto_mp3_grid.py, 3 x 1 s, k = 2) and the container's header
(nominal kbps, bitrate mode) for every MP3 in a corpus, and writes one CSV per corpus.

    .venv\\Scripts\\python.exe tests\\proto_vbr_upscales.py corpus corpus_holdout
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.metadata import get_track_info  # noqa: E402

SAMPLES = ROOT / "tests" / "test_samples"

KEEP = [
    "fast_verdict", "deep_verdict", "fast_score", "deep_score",
    "fast_cutoff_khz", "deep_cutoff_khz", "fast_brickwall", "fast_slope",
    "fast_bw_p50_khz", "fast_slope_p50", "deep_bw_p50_khz", "deep_slope_p50",
    "fast_hf_holes", "fast_ref_holes", "fast_ratio", "fast_measurable",
    "deep_hf_holes", "deep_ref_holes", "deep_ratio",
]


def main(corpora):
    for corp in corpora:
        base = SAMPLES / corp
        rows = list(csv.DictReader(open(base / "results.csv", encoding="utf-8")))
        grid = {}
        gpath = base / "grid_results.csv"
        if gpath.exists():
            for g in csv.DictReader(open(gpath, encoding="utf-8")):
                grid[g["file"]] = g
        out = []
        for r in rows:
            if not r["file"].lower().endswith(".mp3"):
                continue
            ti = get_track_info(str(base / r["file"]))
            g = grid.get(r["file"], {})
            rec = {
                "corpus": corp, "file": r["file"], "expected": r["expected"], "chain": r["chain"],
                "mode": ti.bitrate_mode or "", "kbps": ti.nominal_bitrate_kbps,
                "sr": ti.sample_rate, "dur": round(ti.duration_seconds or 0, 1),
                "grid_drop": g.get("k2_all_drop", ""), "grid_z": g.get("k2_all_z", ""),
                "grid_off": g.get("k2_all_off", ""),
            }
            rec.update({k: r.get(k, "") for k in KEEP})
            out.append(rec)
        dest = base / "vbr_upscale_features.csv"
        with open(dest, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
            w.writeheader()
            w.writerows(out)
        print(f"{corp}: {len(out)} MP3 rows -> {dest}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["corpus", "corpus_holdout"])
