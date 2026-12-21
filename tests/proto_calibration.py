"""Prototype for ticket 26 (calibrate confidences, check thresholds). Throwaway: never imported by core/.

Reads <corpus>/results.csv (run_corpus.py --features, with the confidence column) and the manifest's origins
for corpus/ and corpus_holdout/ (train) and corpus_final/ (test: report only, never tuned on).

  A. per verdict path (category, normalised verdict text, confidence): how often it is right, on how many
     sources, and its likelihood ratio, so a precision can be read off at any share of fakes;
  B. per hand threshold: the genuine and fake values on the rows the rule judges, and where the threshold
     sits between them;
  C. a depth-3 CART tree and an L2 logistic regression (numpy, no sklearn), trained on train and scored on
     test, next to the shipped rules' own Fake / not-Fake accuracy.

Usage: .venv\\Scripts\\python.exe -X utf8 tests\\proto_calibration.py [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.metadata import get_track_info  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "test_samples"
TRAIN = ["corpus", "corpus_holdout"]
TEST = ["corpus_final"]
FEATS = ["cutoff_khz", "brickwall", "slope", "hf_holes", "ref_holes", "ratio", "coverage", "measurable",
         "hf_upper", "ratio_upper", "bw_p50_khz", "slope_p50", "rule1", "rule2", "floor_step_khz",
         "floor_step_db", "edge_khz", "edge_drop_db", "edge_blocks", "edge_iqr_hz", "grid_z", "aac_z",
         "lattice_hit", "lattice_eligible"]


def num(v):
    if v in (None, "", "None"):
        return None
    if v in ("True", "False"):
        return 1.0 if v == "True" else 0.0
    try:
        return float(v)
    except ValueError:
        return None


def source_codec(chain: str) -> str:
    m = re.search(r"\b(mp3|aac|opus)\b", chain)
    return m.group(1) if m else ""


_info_cache: dict = {}


def info(path: Path):
    if path not in _info_cache:
        try:
            _info_cache[path] = get_track_info(path)
        except Exception:  # noqa: BLE001
            _info_cache[path] = None
    return _info_cache[path]


def load(name: str) -> list[dict]:
    root = SAMPLES / name
    origin = {e["file"]: e.get("origin", "") for e in json.loads((root / "manifest.json").read_text("utf-8"))}
    rows = []
    with open(root / "results.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["expected"] == "unverified":
                continue
            ti = info(root / r["file"])
            for m in ("fast", "deep"):
                if f"{m}_cat" not in r:
                    continue
                rec = dict(corpus=name, file=r["file"], origin=origin.get(r["file"], r["file"]), expected=r["expected"],
                           chain=r["chain"], mode=m, src=source_codec(r["chain"]) if r["expected"] == "fake" else "",
                           cat=r[f"{m}_cat"], verdict=r[f"{m}_verdict"], score=r[f"{m}_score"],
                           conf=num(r.get(f"{m}_confidence")),
                           lossless=bool(ti and ti.is_lossless), container=(ti.container if ti else ""),
                           kbps=(ti.nominal_bitrate_kbps if ti else None), brmode=(ti.bitrate_mode if ti else None),
                           sr=(ti.sample_rate if ti else None))
                for k in FEATS:
                    rec[k] = num(r.get(f"{m}_{k}"))
                rows.append(rec)
    return rows


def is_fake(r) -> bool | None:
    if r["expected"] == "fake":
        return True
    if r["expected"] in ("genuine", "not_fake"):
        return False
    return None  # inconclusive


def family(r) -> str:
    return "lossless" if r["lossless"] else ("mp3" if r["container"] == "MP3" else "lossy-other")


def path_key(r) -> str:
    v = re.sub(r"^(Fake|Suspicious) (?!Lossless\b)(\S+) \(", r"\1 <C> (", r["verdict"])
    v = re.sub(r"(?<![A-Za-z])\d+(\.\d+)?", "#", v)
    conf = "?" if r["conf"] is None else f"{r['conf']:.2f}"
    return f"{family(r)} | {r['cat']} | {v} | {conf}"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


# ----------------------------------------------------------------------------------------------- A
def section_a(rows: list[dict], label: str, out: Path | None) -> list[str]:
    lab = [r for r in rows if is_fake(r) is not None]
    groups = defaultdict(list)
    for r in lab:
        groups[path_key(r)].append(r)
    lines = [f"### A. Verdict paths on {label}", "",
             "Right = Fake on a fake, Genuine on a genuine; for Suspicious paths `right` is the share of fakes. "
             "The CIs are 95 % Wilson intervals over rows and over distinct sources (a source counts as wrong "
             "if any of its rows is).", "",
             "| family | cat | verdict | conf | n | sources | fakes | genuines | right | CI rows | wrong sources | CI sources |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    table = []
    for key, rs in sorted(groups.items(), key=lambda kv: (kv[0].split(" | ")[0], kv[0].split(" | ")[1], -len(kv[1]))):
        fam, cat, verdict, conf = key.split(" | ")
        nf = sum(1 for r in rs if is_fake(r))
        ng = len(rs) - nf
        n = len(rs)
        ok = (lambda r: is_fake(r)) if cat in ("fake", "suspicious") else (lambda r: not is_fake(r))
        k = sum(1 for r in rs if ok(r))
        srcs = defaultdict(lambda: True)
        for r in rs:
            srcs[r["origin"]] &= bool(ok(r))
        ns, ks = len(srcs), sum(srcs.values())
        lo, hi = wilson(k, n)
        slo, shi = wilson(ks, ns)
        table.append(dict(family=fam, cat=cat, verdict=verdict, conf=conf, n=n, sources=ns, fakes=nf, genuines=ng,
                          right=round(k / n, 3), ci_lo=round(lo, 3), ci_hi=round(hi, 3), wrong_sources=ns - ks,
                          src_ci_lo=round(slo, 3), src_ci_hi=round(shi, 3)))
        lines.append(f"| {fam} | {cat} | {verdict} | {conf} | {n} | {ns} | {nf} | {ng} | {k / n:.3f} | "
                     f"{lo:.2f}–{hi:.2f} | {ns - ks} | {slo:.2f}–{shi:.2f} |")
    lines += ["", "Per family: what a genuine file and a fake file get (rows; 95 % Wilson CI on the error rates), and the "
              "precision of a Fake verdict if 10 % / 30 % of the family's files were fakes (point, and with the "
              "false-alarm rate at its upper bound).", "",
              "| family | genuine rows | → Fake | → Suspicious | fake rows | → Genuine | → Suspicious | Fake precision @10 % | @30 % |",
              "|---|---|---|---|---|---|---|---|---|"]
    for fam in sorted({family(r) for r in lab}):
        g = [r for r in lab if family(r) == fam and not is_fake(r)]
        f_ = [r for r in lab if family(r) == fam and is_fake(r)]
        gf = sum(r["cat"] == "fake" for r in g)
        gs = sum(r["cat"] == "suspicious" for r in g)
        fg = sum(r["cat"] == "genuine" for r in f_)
        fs = sum(r["cat"] == "suspicious" for r in f_)
        fp = gf / len(g) if g else float("nan")
        fp_hi = wilson(gf, len(g))[1] if g else float("nan")
        tp = sum(r["cat"] == "fake" for r in f_) / len(f_) if f_ else float("nan")

        def prec(pi, fpr):
            return pi * tp / (pi * tp + (1 - pi) * fpr) if f_ and g and (pi * tp + (1 - pi) * fpr) > 0 else float("nan")
        lines.append(f"| {fam} | {len(g)} | {gf} (≤ {fp_hi:.3f}) | {gs} | {len(f_)} | {fg} "
                     f"(≤ {wilson(fg, len(f_))[1] if f_ else float('nan'):.3f}) | {fs} | "
                     f"{prec(.1, fp):.3f} (≥ {prec(.1, fp_hi):.3f}) | {prec(.3, fp):.3f} (≥ {prec(.3, fp_hi):.3f}) |")
    lines.append("")
    if out:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
            w.writeheader()
            w.writerows(table)
    return lines


# ----------------------------------------------------------------------------------------------- B
def q(vals, p):
    return float(np.quantile(vals, p)) if vals else float("nan")


def check(rows, name, subset, feat, fake_if, thresholds, relevant=lambda r: True, note=""):
    """fake_if: '>=' or '<=' (the side of the threshold the rule calls fake)."""
    sub = [r for r in rows if subset(r) and r[feat] is not None and is_fake(r) is not None]
    gen = sorted(r[feat] for r in sub if not is_fake(r))
    fak = sorted(r[feat] for r in sub if is_fake(r) and relevant(r))
    ge = lambda v, t: v >= t if fake_if == ">=" else v <= t  # noqa: E731
    out = []
    for t in thresholds:
        g_bad = sum(ge(v, t) for v in gen)
        f_miss = sum(not ge(v, t) for v in fak)
        out.append(f"{t:g}: {g_bad} genuine on the fake side, {f_miss}/{len(fak)} relevant fakes on the genuine side")
    if fake_if == ">=":
        g_edge = gen[-1] if gen else float("nan")
        f_edge = fak[0] if fak else float("nan")
        sep = g_edge < f_edge
        g_desc = f"genuine max {g_edge:.3g} (p99 {q(gen, .99):.3g})"
        f_desc = f"fake min {f_edge:.3g}, p05 {q(fak, .05):.3g}, median {q(fak, .5):.3g}"
        zero_fp = g_edge
        zero_fp_misses = sum(v <= g_edge for v in fak)
    else:
        g_edge = gen[0] if gen else float("nan")
        f_edge = fak[-1] if fak else float("nan")
        sep = g_edge > f_edge
        g_desc = f"genuine min {g_edge:.3g} (p01 {q(gen, .01):.3g})"
        f_desc = f"fake max {f_edge:.3g}, p95 {q(fak, .95):.3g}, median {q(fak, .5):.3g}"
        zero_fp = g_edge
        zero_fp_misses = sum(v >= g_edge for v in fak)
    gap = f"separable: any threshold between {min(g_edge, f_edge):.3g} and {max(g_edge, f_edge):.3g} gives the same split" if sep \
        else f"overlap: the most aggressive threshold with no genuine on the fake side ({fake_if} beyond {zero_fp:.3g}) loses {zero_fp_misses}/{len(fak)}"
    lines = [f"**{name}** (`{feat}`, fake if {fake_if}; {len(gen)} genuine, {len(fak)} relevant fake rows){' — ' + note if note else ''}",
             f"- {g_desc}; {f_desc}", f"- {gap}"] + [f"- at {o}" for o in out] + [""]
    return lines


def section_b(rows: list[dict], label: str) -> list[str]:
    LL = lambda r: r["lossless"]  # noqa: E731
    MP3 = lambda r: r["container"] == "MP3"  # noqa: E731
    bw = lambda r: r["brickwall"] == 1.0  # noqa: E731
    zone = lambda lo, hi: (lambda r: LL(r) and bw(r) and r["cutoff_khz"] is not None and lo <= r["cutoff_khz"] <= hi)  # noqa: E731
    L = [f"### B. Thresholds on {label}", ""]
    L += check(rows, "MP3 grid (lossless)", LL, "grid_z", ">=", [4, 6], relevant=lambda r: r["src"] == "mp3",
               note="relevant fakes: MP3 sources")
    L += check(rows, "AAC grid (lossless)", LL, "aac_z", ">=", [4, 6], relevant=lambda r: r["src"] == "aac",
               note="relevant fakes: AAC sources")
    L += check(rows, "Brickwall Fake 0.98 (lossless)", lambda r: LL(r) and bw(r), "cutoff_khz", "<=", [16.8])
    L += check(rows, "Veto hole bound, 19.6–20.85 kHz brickwall", zone(19.6, 20.85), "hf_upper", ">=", [1.3])
    L += check(rows, "Veto ratio bound, 19.6–20.85 kHz brickwall", zone(19.6, 20.85), "ratio_upper", ">=", [1.45])
    L += check(rows, "Veto slope, 19.6–19.8 kHz brickwall", zone(19.6, 19.8), "slope", ">=", [60])
    L += check(rows, "Veto slope, > 20.85 kHz brickwall", zone(20.85, 30), "slope", ">=", [60])
    full = lambda r: LL(r) and not bw(r) and (r["cutoff_khz"] or 0) >= 19.5 and r["measurable"] == 1.0 and (r["hf_holes"] or 0) >= 1.5  # noqa: E731
    L += check(rows, "Codec holes, full band (hf ≥ 1.5 %)", full, "ratio", ">=", [2.0])
    L += check(rows, "Noise-floor step (lossless, no brickwall)", lambda r: LL(r) and not bw(r), "floor_step_khz", "<=", [19.6])
    steady = lambda r: LL(r) and (r["edge_drop_db"] or 0) >= 9 and (r["edge_blocks"] or 0) >= 3 and (r["edge_iqr_hz"] or 1e9) <= 60  # noqa: E731
    L += [f"**Codec edge (steady edges on lossless)**: Fake window 20.02–20.12, Suspicious 19.98–20.02 kHz"]
    for cls, flt in (("genuine", lambda r: is_fake(r) is False), ("fake", lambda r: is_fake(r) is True)):
        vals = sorted(r["edge_khz"] for r in rows if steady(r) and flt(r) and r["edge_khz"] is not None)
        near = [v for v in vals if 19.9 <= v <= 20.25]
        L.append(f"- {cls}: {len(vals)} steady edges, {len(near)} at 19.9–20.25 kHz: "
                 f"{', '.join(f'{v:.3f}' for v in near[:40])}{' …' if len(near) > 40 else ''}")
    L.append("")
    eligible = lambda r: MP3(r) and (r["lattice_eligible"] or 0) >= 100  # noqa: E731
    L += check(rows, "MP3 lattice (MP3, ≥ 100 eligible bands)", eligible, "lattice_hit", ">=", [0.10],
               relevant=lambda r: "-> mp3" in r["chain"], note="relevant fakes: Upscales")
    hi = lambda r: MP3(r) and (r["kbps"] or 0) >= 300 and bw(r)  # noqa: E731
    L += check(rows, "320k cliff (MP3 ≥ 300 kbps, brickwall)", hi, "cutoff_khz", "<=", [16.8, 18.95, 19.4, 19.8])
    L += check(rows, "320k CBR 44.1 kHz cliff", lambda r: hi(r) and r["brmode"] == "CBR" and r["sr"] == 44100,
               "cutoff_khz", "<=", [18.95, 19.4, 19.8])
    L += check(rows, "320k median cliff (MP3 ≥ 300 kbps)", lambda r: MP3(r) and (r["kbps"] or 0) >= 300 and (r["slope_p50"] or 0) >= 35,
               "bw_p50_khz", "<=", [17.5])
    L += check(rows, "256k CBR cliff (MP3 240–300 kbps CBR, brickwall)",
               lambda r: MP3(r) and 240 <= (r["kbps"] or 0) < 300 and r["brmode"] == "CBR" and bw(r), "cutoff_khz", "<=", [16.8, 19.0])
    return L


# ----------------------------------------------------------------------------------------------- C
def matrix(rows, cols):
    X = np.array([[(-1.0 if r[c] is None else float(r[c])) for c in cols] for r in rows])
    y = np.array([1 if is_fake(r) else 0 for r in rows])
    return X, y


def gini(y, w):
    s = w.sum()
    if s == 0:
        return 0.0
    p = (w * y).sum() / s
    return 2 * p * (1 - p)


def grow(X, y, w, cols, depth, min_leaf=5):
    p = (w * y).sum() / max(w.sum(), 1e-12)
    node = dict(p=p, n=len(y), nf=int(y.sum()))
    if depth == 0 or len(set(y)) < 2:
        return node
    best = None
    base = gini(y, w) * w.sum()
    for j in range(X.shape[1]):
        vals = np.unique(X[:, j])
        if len(vals) < 2:
            continue
        cand = (vals[:-1] + vals[1:]) / 2
        if len(cand) > 200:
            cand = np.unique(np.quantile(X[:, j], np.linspace(0.005, 0.995, 200)))
        for t in cand:
            left = X[:, j] <= t
            if left.sum() < min_leaf or (~left).sum() < min_leaf:
                continue
            g = gini(y[left], w[left]) * w[left].sum() + gini(y[~left], w[~left]) * w[~left].sum()
            if best is None or g < best[0]:
                best = (g, j, t)
    if best is None or best[0] >= base - 1e-9:
        return node
    _, j, t = best
    left = X[:, j] <= t
    node.update(feat=cols[j], j=j, t=float(t),
                L=grow(X[left], y[left], w[left], cols, depth - 1, min_leaf),
                R=grow(X[~left], y[~left], w[~left], cols, depth - 1, min_leaf))
    return node


def predict(node, x):
    while "feat" in node:
        node = node["L"] if x[node["j"]] <= node["t"] else node["R"]
    return node["p"]


def show(node, indent=""):
    if "feat" not in node:
        return [f"{indent}→ P(fake) {node['p']:.2f} ({node['nf']} fake of {node['n']})"]
    return ([f"{indent}{node['feat']} ≤ {node['t']:.3g}:"] + show(node["L"], indent + "    ")
            + [f"{indent}{node['feat']} > {node['t']:.3g}:"] + show(node["R"], indent + "    "))


def logreg(X, y, lam=1.0, iters=4000, lr=0.1):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = np.zeros(Z.shape[1])
    b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        g = Z.T @ (p - y) / len(y) + lam * w / len(y)
        w -= lr * g
        b -= lr * (p - y).mean()
    return lambda Xn: 1 / (1 + np.exp(-(((Xn - mu) / sd) @ w + b))), w


def section_c(train, test) -> list[str]:
    L = ["### C. Depth-3 tree and logistic regression (Fake vs not Fake)", ""]
    specs = {
        "lossless": (lambda r: r["lossless"],
                     ["cutoff_khz", "brickwall", "slope", "hf_upper", "ratio_upper", "hf_holes", "ratio", "bw_p50_khz",
                      "slope_p50", "floor_step_khz", "edge_khz", "edge_drop_db", "grid_z", "aac_z"]),
        "mp3": (lambda r: r["container"] == "MP3",
                ["cutoff_khz", "brickwall", "slope", "bw_p50_khz", "slope_p50", "ref_holes", "hf_holes", "ratio",
                 "lattice_hit", "lattice_eligible", "kbps"]),
    }
    for fam, (flt, cols) in specs.items():
        tr = [r for r in train if flt(r) and is_fake(r) is not None]
        te = [r for r in test if flt(r) and is_fake(r) is not None]
        if not tr:
            continue
        Xtr, ytr = matrix(tr, cols)
        Xte, yte = matrix(te, cols)
        rules_tr = np.mean([(r["cat"] == "fake") == bool(is_fake(r)) for r in tr])
        rules_te = np.mean([(r["cat"] == "fake") == bool(is_fake(r)) for r in te]) if te else float("nan")
        L += [f"**{fam}** — {len(tr)} train rows ({int(ytr.sum())} fake), {len(te)} test rows ({int(yte.sum())} fake). "
              f"Shipped rules, Fake vs not: train {rules_tr:.3f}, test {rules_te:.3f}.", ""]
        for wname, w in (("unweighted", np.ones(len(ytr))),
                         ("genuine errors ×5", np.where(ytr == 0, 5.0, 1.0))):
            tree = grow(Xtr, ytr, w, cols, 3)
            acc_tr = np.mean([(predict(tree, x) >= 0.5) == bool(t) for x, t in zip(Xtr, ytr)])
            acc_te = np.mean([(predict(tree, x) >= 0.5) == bool(t) for x, t in zip(Xte, yte)]) if te else float("nan")
            fp_te = sum((predict(tree, x) >= 0.5) and not t for x, t in zip(Xte, yte))
            L += [f"Tree ({wname}): train {acc_tr:.3f}, test {acc_te:.3f} ({fp_te} genuine test rows called fake)", "```"]
            L += show(tree) + ["```", ""]
        f, wts = logreg(Xtr, ytr)
        acc_tr = np.mean((f(Xtr) >= 0.5) == ytr)
        acc_te = np.mean((f(Xte) >= 0.5) == yte) if te else float("nan")
        order = np.argsort(-np.abs(wts))
        L += [f"Logistic regression (standardised, L2): train {acc_tr:.3f}, test {acc_te:.3f}. Largest weights: "
              + ", ".join(f"{cols[i]} {wts[i]:+.2f}" for i in order[:6]), ""]
        # Disagreements between the shipped rules and the tree on test rows.
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None, help="folder for the per-path CSVs")
    args = ap.parse_args()
    train = [r for c in TRAIN for r in load(c)]
    test = [r for c in TEST for r in load(c)]
    lines = ["# Calibration prototype", ""]
    lines += section_a(train, "the tuning corpora (corpus/ + corpus_holdout/, both modes)",
                       args.out / "26-paths-train.csv" if args.out else None)
    lines += section_a(test, "corpus_final/ (report only)", args.out / "26-paths-final.csv" if args.out else None)
    lines += section_b(train, "the tuning corpora")
    lines += section_b(test, "corpus_final/ (report only)")
    lines += section_c(train, test)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
