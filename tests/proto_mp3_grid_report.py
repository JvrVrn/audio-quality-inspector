"""Throwaway: summarise tests/test_samples/<corpus>/grid_results.csv from proto_mp3_grid.py into
separation tables (markdown on stdout). Usage:
  .venv/Scripts/python.exe tests/proto_mp3_grid_report.py corpus corpus_holdout [--feat k4_all]
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import numpy as np

SAMPLES = Path(__file__).resolve().parent / "test_samples"


def group(r: dict) -> str:
    f, ch, exp = r["file"], r["chain"], r["expected"]
    top = f.split("/")[0]
    if top == "_sources":
        return "source: " + re.sub(r"~\d+ kbps", "", ch).strip()
    if top == "short":
        return "short: " + ch
    if top == "synthetic":
        return f"synthetic ({exp})"
    if top == "genuine_lossless":
        return "genuine lossless" + (" (resampled)" if "resample" in ch else "")
    if top == "genuine_mp3":
        return "genuine " + ch.replace("lossless -> ", "")
    if top == "genuine_m4a":
        return "genuine " + ch.replace("lossless -> ", "")
    if top == "fake_lossless":
        c = re.sub(r"\(.*?\)", "", ch).strip()
        c = re.sub(r"library mp3 ~\d+ -> mp3 320 -> \w+", "library mp3 -> mp3 320 -> lossless", c)
        c = re.sub(r"library mp3 ~(\d+) -> (flac|wav)", lambda m: "library mp3 " + ("<=192" if int(m[1]) <= 192 else ">192") + " -> lossless", c)
        c = re.sub(r"library aac ~\d+ -> flac", "library aac -> flac", c)
        return "transcode: " + c
    if top == "fake_mp3":
        c = re.sub(r"library mp3 ~\d+", "library mp3", ch)
        return "upscale: " + c
    return top


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpora", nargs="+")
    ap.add_argument("--feat", default="k4_all")
    ap.add_argument("--thr", type=float, nargs="+", default=[4.0, 6.0, 8.0])
    ap.add_argument("--stat", default="cz", help="cz = z of the window-combined curve; z = median of per-window z")
    ap.add_argument("--hard", action="store_true", help="also list the named hard cases")
    ap.add_argument("--upscale", action="store_true", help="also tabulate the container-grid drop for MP3 files")
    a = ap.parse_args()
    rows = []
    for c in a.corpora:
        for r in csv.DictReader(open(SAMPLES / c / "grid_results.csv", encoding="utf-8")):
            r["corpus"] = c
            rows.append(r)
    feat = a.feat
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(group(r), []).append(r)
    st = a.stat
    print(f"Feature `{feat}_{st}`; agree = windows whose best offset matches.\n")
    hdr = "| group | n | min z | p10 | median | max | " + " | ".join(f"z>={t:g}" for t in a.thr) + " | all windows agree | z2 median | z2 max |"
    print(hdr)
    print("|" + "---|" * (hdr.count("|") - 1))
    for g in sorted(groups):
        rs = [r for r in groups[g] if not r.get("error")]
        z = np.array([fnum(r[f"{feat}_{st}"]) for r in rs])
        z2 = np.array([fnum(r[f"{feat}_{st}2"]) for r in rs])
        agree = sum(int(r[f"{feat}_agree"]) == int(r["n_win"]) for r in rs)
        cells = " | ".join(f"{int((z >= t).sum())}" for t in a.thr)
        print(f"| {g} | {len(rs)} | {np.nanmin(z):.1f} | {np.nanpercentile(z, 10):.1f} | {np.nanmedian(z):.1f} | "
              f"{np.nanmax(z):.1f} | {cells} | {agree} | {np.nanmedian(z2):.1f} | {np.nanmax(z2):.1f} |")
    if a.hard:
        pat = re.compile(r"miles|badbad|skrillex|django|rjohnson|horowitz|hedges|ferrier|einaudi|garbarek")
        print(f"\nHard cases (lossless containers), `{feat}_{st}` and per band:\n")
        print("| file | chain | rms dB | all | low | mid | high | k2 all | k2 high | agree |")
        print("|---|---|---|---|---|---|---|---|---|")
        for r in sorted(rows, key=lambda r: r["file"]):
            if pat.search(r["file"]) and not r["file"].endswith((".mp3", ".m4a")) and "aac" not in r["chain"] and "opus" not in r["chain"]:
                k = feat.split("_")[0]
                print(f"| {r['corpus']}/{r['file']} | {r['chain']} | {fnum(r['rms_db_min']):.1f} | {fnum(r[k + '_all_' + st]):.1f} | "
                      f"{fnum(r[k + '_low_' + st]):.1f} | {fnum(r[k + '_mid_' + st]):.1f} | {fnum(r[k + '_high_' + st]):.1f} | "
                      f"{fnum(r['k2_all_' + st]):.1f} | {fnum(r['k2_high_' + st]):.1f} | {r[k + '_all_agree']}/{r['n_win']} |")
    if a.upscale:
        print(f"\nMP3 containers: depth of the container's own grid (`{feat}_cdrop` = 1 - count at best offset / median count), "
              "and the second-best offset's z:\n")
        print("| group | n | drop min | p10 | median | p90 | max | z2 max |")
        print("|---|---|---|---|---|---|---|---|")
        for g in sorted(groups):
            rs = [r for r in groups[g] if r["file"].endswith(".mp3") and not r.get("error")]
            if not rs:
                continue
            d = np.array([fnum(r[f"{feat}_cdrop"]) for r in rs])
            z2 = np.array([fnum(r[f"{feat}_cz2"]) for r in rs])
            print(f"| {g} | {len(rs)} | {d.min():.3f} | {np.percentile(d, 10):.3f} | {np.median(d):.3f} | "
                  f"{np.percentile(d, 90):.3f} | {d.max():.3f} | {z2.max():.1f} |")
    errs = [r for r in rows if r.get("error")]
    if errs:
        print("\nErrors:")
        for r in errs:
            print("-", r["corpus"], r["file"], r["error"])


if __name__ == "__main__":
    main()
