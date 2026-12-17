# Replace the measurable-band gate with a confidence bound

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 12

## Question

Does a confidence bound on the codec-hole rates beat the fixed gate (coverage ≥ 0.2 and ≥ 40 000 cells)? One option is to treat the hole counts as binomial and put an interval on the hf/ref ratio.

Use the cell counts and hole rates that `run_corpus.py --features` already records in both tuning corpora's `results.csv`. Test:

- whether the genuine short and quiet files (ratio up to 1.34 at ~14 000 cells) stay clear of the FAKE bound;
- whether Hedges V0 in fast mode (39 517 cells, ratio 3.3), Miles Davis V0 in fast mode and the `short/` V0 files become catchable;
- which side of the interval each rule should use: the lower bound for the codec-hole FAKE rule, the upper bound for the smooth-lowpass veto;
- whether pooling cells across the whole track in deep mode is worth its runtime.

Re-measure after [Build the MP3-grid rule into core/](12-build-mp3-grid-rule.md). The grid already catches Hedges V0 in fast mode, the short V0 files and BADBADNOTGOOD V0 (z 54–85). This ticket's remaining value is in non-MP3 cases and in the hole rules the grid doesn't replace.

Done when the human has seen the before/after table for both tuning corpora and agreed the bound and confidence level. If it passes the acceptance gate, implement it in `core/analyzer.py` with verdict tests in the same ticket.

**After the grid build (2026-12-17):** the grid now catches Hedges V0 in fast mode (z 27), the short V0 files and BADBADNOTGOOD V0. The hole rules still matter for AAC/Opus (no grid) and for the quiet historic MP3 fakes, where the grid is weak: Ferrier from320 has z ≤ 1.3 and from256 has 5.5 fast but 0.7 deep. Per-file grid z: [12-grid-build-corpora.csv](../assets/12-grid-build-corpora.csv).

## Resolution

Adopted and built (2026-12-17, laptop clone). The human chose the 99 % bound with a 0.1 coverage floor, for the smooth-lowpass veto only. Details: [05-hole-bound-findings.md](../assets/05-hole-bound-findings.md). Per-file data: [replay](../assets/05-hole-bound-replay.csv), [library](../assets/05-hole-bound-library.csv), [block statistics](../assets/05-hole-blocks-corpora.csv). Prototype: `tests/proto_hole_bound.py`.

- **The hole counts aren't binomial.** The variance is 1–190 × binomial and grows with length, because the hole rate changes from one section of a track to the next. The bound is therefore a **delete-one-block jackknife** (blocks of 64 active frames, at least 4 blocks), not a binomial interval with a fixed design effect.
- **Built in `core/analyzer.py`:**
  - `HoleStats.hf_holes_upper` / `ratio_upper` hold the one-sided 99 % (z 2.326) upper bounds; they are `None` with fewer than 4 blocks.
  - `_is_smooth_mastering_lowpass` now needs coverage ≥ 0.1, upper hf < 1.3 % and upper ratio < 1.45, plus slope < 60 as before. The 40 000-cell gate and the 0.2 coverage gate no longer apply to the veto.
  - **Unchanged:** `_has_codec_holes`, the early-digital "too quiet to check" branch and the MP3 rules keep the fixed gate. A lower bound there changes no file in either corpus, so the stricter gate stays.
  - `run_corpus.py --features` records `hf_upper` / `ratio_upper`.
- **Tests:** 4 verdict tests and 1 feature test:
  - Winston's tight, clean bound vetoes;
  - a clean bound at coverage 0.026 (Ferrier from320) doesn't;
  - Vangelis fromaac256's clean point estimate with an upper bound of 1.34 % doesn't;
  - the bound tightens with length and is `None` under 4 blocks.

  The Zappa and Dua Lipa fixtures carry their measured bounds. `test_analyzer_verdicts.py` passes 64/64 and `test_full_suite.py` 27/27.

**Gate:** no ok file went not ok.

| corpus | fast ok | deep ok |
|---|---|---|
| `corpus/` | 250 → 250 | 250 → 250 |
| `corpus_holdout/` | 831 → **839**/910 | 833 → **840**/910 |

- **Newly ok:** genuine Vangelis (`.flac`, `.wav`, ALAC, 12 s) and Winston (`.flac`, `.wav`, ALAC), Suspicious → Genuine in both modes. Vangelis fromaac256 goes Genuine → Fake (fast only), because its upper bound fails the veto.
- **Accepted loss:** Winston fromaac256 goes partial → FAIL (Suspicious → Genuine). Its holes match its master's, and only an AAC grid can catch it ([Prototype the AAC-grid variant](13-aac-grid-prototype.md)).
- **Library (122 full tracks in the veto range with an unmeasurable band):** 41 of 105 (fast) and 47 of 101 (deep) Suspicious early-digital tracks become Genuine (Band-Limited Master): Bach, Bill Douglas, Winston, Stolzman, Clemencic and others. Nothing gets a harsher verdict, and the one Fake stays Fake.
- **Trade-off to remember:** 18 corpus fake file-modes (Torrent and Skrillex 10 s from320, Nick Cave 320, Torrent/Django Opus) now pass the veto. Only the codec-edge rule (8) or the grid (10) keeps them Fake.
- **Runtime:** the jackknife adds < 1 ms per track in fast mode and ~4 ms in deep mode (median, holdout library FLACs). Deep-mode pooling isn't worth it: deep changes match fast.
