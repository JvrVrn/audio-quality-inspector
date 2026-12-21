"""Final check of the analyzer-precision map (throwaway): compare two run_corpus.py results.csv files.

Usage: .venv\\Scripts\\python.exe tests\\proto_final_check.py START.csv HEAD.csv [--md OUT.md]
Prints, per mode, the ok totals of both, every file that was ok and is now not ok (a lost file), the files
that became ok, and the per-category moves. Only rows with a scored label (not "unverified") count.
"""
import argparse
import csv
from collections import Counter


def load(path):
    with open(path, encoding="utf-8") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("start")
    ap.add_argument("head")
    args = ap.parse_args()
    a, b = load(args.start), load(args.head)
    common = [k for k in b if k in a and b[k]["expected"] != "unverified"]
    print(f"{len(common)} scored files in both ({len(b)} rows in HEAD, {len(a)} at the start)")
    for m in ("fast", "deep"):
        if f"{m}_score" not in next(iter(b.values())):
            continue
        ok_a = sum(a[k][f"{m}_score"] == "ok" for k in common)
        ok_b = sum(b[k][f"{m}_score"] == "ok" for k in common)
        lost = [k for k in common if a[k][f"{m}_score"] == "ok" and b[k][f"{m}_score"] != "ok"]
        won = [k for k in common if a[k][f"{m}_score"] != "ok" and b[k][f"{m}_score"] == "ok"]
        moves = Counter((a[k][f"{m}_cat"], b[k][f"{m}_cat"]) for k in common if a[k][f"{m}_cat"] != b[k][f"{m}_cat"])
        print(f"\n## {m}: {ok_a} -> {ok_b} ok of {len(common)}; {len(won)} became ok, {len(lost)} lost")
        for k in lost:
            print(f"  LOST {k} [{b[k]['expected']}] {a[k][f'{m}_verdict']} -> {b[k][f'{m}_verdict']}")
        for (x, y), n in sorted(moves.items()):
            print(f"  {x} -> {y}: {n}")


if __name__ == "__main__":
    main()
