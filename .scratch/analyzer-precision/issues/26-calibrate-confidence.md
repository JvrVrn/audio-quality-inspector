# Check the thresholds and calibrate the confidences with a fitted model

Type: prototype
Status: open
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
