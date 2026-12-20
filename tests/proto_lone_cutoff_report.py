"""Throwaway: summarise proto_lone_cutoff_fakes.py: which Cutoff Fakes would an album check soften?"""
import csv
import sys
from collections import Counter, defaultdict

f = lambda v: float(v) if v not in ("", None) else None  # noqa: E731
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
albums = defaultdict(list)
for x in rows:
    albums[x["album"]].append(x)
lone, groups, lattice = [], Counter(), Counter()
for a, v in albums.items():
    ok = sum(x["cat"] == "genuine" and (f(x["nominal"]) or 0) >= 300 for x in v)
    for x in v:
        if "Fake 320k from" not in x["verdict"] or x["median_only"] == "True":
            continue
        band = "<=16.8" if f(x["cutoff_khz"]) <= 16.8 else "16.8-19.8"
        hit = f(x["hit"]) is not None and f(x["elig"]) >= 100 and f(x["hit"]) >= 0.10
        lattice[band, hit] += 1
        share = ok / max(1, len(v) - 1)
        g = "folder < 3" if len(v) < 3 else "<= 20 %" if share <= .2 else "20-60 %" if share < .6 else ">= 60 %"
        groups[band, g, "lattice" if hit else "no lattice"] += 1
        if len(v) >= 3 and share >= .6:
            lone.append((band, hit, round(share, 2), x["cutoff_khz"], x["hit"], a, x["file"]))
print(len(rows), "tracks", len(albums), "albums", "errors", sum(bool(x["error"]) for x in rows), Counter(x["cat"] for x in rows))
print("lattice fires:", dict(lattice))
for k, v in sorted(groups.items()):
    print(k, v)
for x in sorted(lone):
    print(x)
