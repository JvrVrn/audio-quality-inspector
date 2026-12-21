# Check the thresholds and calibrate the confidences with a fitted model

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

Item 7 of `HANDOFF-analyzer-next-steps.md`, as a measuring tool only (see the map's **Out of scope**). Now that every rule on this map is built, two questions:

1. **Do the hand thresholds sit near the optimum?** Fit a small, readable model (logistic regression or a depth-3 tree) on the `--features` rows of `corpus/` + `corpus_holdout/`, both modes, and compare its splits with the thresholds in `core/analyzer.py` (cutoff bands, slope 60, hole bounds, grid z 4/6, lattice 0.10, edge window). Report each threshold that the data would move, and by how much it would change verdicts. Don't change a threshold here: a proposed move becomes its own ticket, under the map's strictness and acceptance rules.
2. **What should the fixed confidences become?** `evaluate_track` hands out ~20 hand-set values (0.6, 0.75, 0.8, 0.85–0.98). For each verdict path (rule × category), measure how often it is right on the tuning corpora, and propose calibrated values (or a small table keyed by rule). Say whether the confidences should be rewritten in `core/`, and if so whether that is small enough to do in this ticket.

**Data:**

- The `results.csv` files predate the lattice columns and the latest rules (the desktop copies have no `lattice_*` columns, and `corpus_final/results.csv` has an older column set). Re-run `tests/run_corpus.py --features` first.
- Test the fitted model on `corpus_final/` (seen once: it may be reported, not tuned on). Never touch `corpus_sealed/`.
- The model needs to know which rule fired, not only the verdict. Record the rule or path if `run_corpus.py` doesn't already.

**Also check:** **Cutoff stability across windows** as a candidate feature. A master's low-pass drifts about 0.7 kHz with content and LAME's doesn't ([15 findings](../assets/15-band-limited-findings.md)). Does it separate the remaining Suspicious band-limited and emptied-top-band cases?

## Resolution

Resolved 2026-12-21 on the desktop clone, with the human. Measurements, method and margins: [26-calibration-findings.md](../assets/26-calibration-findings.md). Prototypes: `tests/proto_calibration.py` (per-path precision, threshold margins, depth-3 tree and logistic regression, all in numpy) and `tests/proto_cutoff_stability.py`. `tests/run_corpus.py` now records each mode's confidence.

**Answer:**

- **Thresholds.** The fitted models don't beat the rules out of sample (`corpus_final/`):

  | family | rules | best model |
  |---|---|---|
  | lossless | 0.996 | 0.983 |
  | MP3 | 0.963 | 0.959 |

  Every threshold keeps its margin on the tuning corpora. The trees put the lattice split at ~0.07, but moving it changes no verdict on any corpus. Out of sample, the errors fall on paths already known to be weak: the 19.4–19.8 kHz 320k cliff (3/8 right), the 256k CBR cliff (0/2), Victoria's 12 s excerpt just over the veto's hole bound, and misaligned library Upscales passing as Genuine.
- **Confidences.** The tuning corpora can't calibrate them, because every path is ~100 % right in-sample, and per-source intervals can't separate any two paths above ~0.9. The hand values are mostly ordered right. Out of sample there are two inversions (the 256k cliff Fake at 0.86, and Genuine 320 at 0.92 above Genuine < 320 at 0.90). The album rescue kept the replaced Suspicious confidence. Confidence shows up only in the exports.
- **Cutoff stability.** Not a feature. Masters are as steady as LAME: the chunk IQR median is 0.027 kHz on 39 corpus master rows and 0.052 kHz on 42 library masters, against 0.024 kHz on 278 fakes. The drift from ticket 15 belongs to Thank You Scientist.

**Decided by the human** (both recommendations accepted):

1. A small confidence fix in this ticket, with no verdict change:
   - the 224/256k CBR cliff Fake goes 0.86 → **0.75**, matching the 320k cliff;
   - Genuine 320 kbps goes 0.92 → **0.90**;
   - the album rescue to Genuine Lossless (Acoustic / Warm Master) now sets **0.85**.
2. No threshold tickets. The weak out-of-sample paths stay known, and `corpus_final/` stays report-only.

**Built** in `core/analyzer.py`, test-first: 4 tests in `ConfidenceCalibrationTests`, 3 of which failed before the change. `CLAUDE.md` notes the 256k cliff's confidence.

**Gate:**

- **Corpora:** `corpus/` 250 / 250 and `corpus_holdout/` 897 / 898 ok (fast / deep, desktop), no category changed in either. The confidence changes are 30 + 111 Genuine 320 file-modes (0.92 → 0.90) and 8 `corpus/` Upscales on the 256k cliff (0.86 → 0.75).
- **Test suites:** both pass (154 verdict tests, 27 full-suite tests).
- **Runtime:** unchanged, because nothing new is computed.
