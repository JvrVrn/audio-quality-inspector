"""Throwaway: compare proto_lone_cutoff_fakes.py's replay on the new core/ with the run before the change."""
import csv
import sys
from collections import Counter

before = {(x["album"], x["file"]): x for x in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
after = list(csv.DictReader(open(sys.argv[2], encoding="utf-8")))
moves, kinds, errors = Counter(), Counter(), 0
for x in after:
    b = before.get((x["album"], x["file"]))
    if b is None or x["error"] or b["error"]:
        errors += 1
        continue
    if b["cat"] != x["album_cat"]:
        moves[b["cat"], x["album_cat"]] += 1
        kinds[x["album_verdict"].split("(")[-1].rstrip(")") if "Suspicious" in x["album_verdict"] else x["album_verdict"]] += 1
    if x["cat"] == "suspicious" and x["album_cat"] == "suspicious" and "Cliff" in x["verdict"]:
        kinds["per file (window)"] += 1
print(len(after), "tracks;", errors, "missing or errors")
print("category moves (before -> after album step):", dict(moves))
win = sum("kHz Cliff" in x["verdict"] and x["cat"] == "suspicious" for x in after)
alb = sum(x["cat"] == "fake" and x["album_cat"] == "suspicious" and x["high_only"] == "True" for x in after)
med = sum(x["cat"] == "fake" and x["album_cat"] == "suspicious" and x["median_only"] == "True" for x in after)
gen = sum(b["cat"] == "genuine" and x["album_cat"] != "genuine" for k, b in before.items() for x in after if (x["album"], x["file"]) == k)
conf = Counter(x["album_verdict"] for x in after if x["album_cat"] == "fake")
print(f"window Suspicious per file: {win}; album step 19.4-19.8: {alb}; album step median: {med}; Genuine lost: {gen}")
print("lattice text now:", conf.get("Upscaled MP3 (re-encoded from a coarser MP3)", 0))
