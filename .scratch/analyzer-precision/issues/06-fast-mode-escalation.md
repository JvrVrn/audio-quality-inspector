# Escalate borderline fast-mode verdicts

Type: prototype
Status: open
Assignee: Javier Verón
Blocked by: 05, 12

## Question

Which fast-mode results count as borderline, and does decoding 3 more windows for just those files fix the fast/deep disagreements within the runtime budget?

- **Candidate triggers:** a **Cliff** within ±0.15 kHz of a verdict limit, an hf/ref interval from ticket 05 that straddles its limit, or an unmeasurable band on a lossless file with a **Cliff** at 19.8–20.85 kHz.
- **Known disagreements:** the Albéniz library MP3, Einaudi from256.wav, Django fromV2 24-bit, the Piaf and Winston V0 files.
- **Measure:** how many files trigger (share of each tuning corpus), how many disagreements resolve toward the deep verdict, and the median and p95 time in fast mode.

Re-list the disagreements after [Build the MP3-grid rule into core/](12-build-mp3-grid-rule.md). The grid scan, which uses the fast-mode windows, also scores Django fromV2 24-bit, Einaudi from256, and the Piaf and Winston V0 files at z 12–39.

Done when the human has agreed the triggers and window count. If it passes the acceptance gate and the runtime budget, implement it (decoder plus `evaluate_track`) with tests in the same ticket.

**After the grid build (2026-12-17):** the holdout's fast/deep disagreements fell from 10 to 4:
- Vangelis fromaac256 (FAIL fast / ok deep);
- Django V2 MP3 (FAIL / ok);
- Django V2 → 320 (FAIL / ok);
- Django V2 → V0 (ok / FAIL).

`corpus/` has none. No MP3 → lossless file disagrees any more, so the remaining triggers concern AAC and MP3 containers.

**After the hole bound (2026-12-17):** [Replace the measurable-band gate with a confidence bound](05-hole-confidence-gate.md) resolved Vangelis fromaac256 (now Fake in both modes), so 3 disagreements remain, all Django MP3 containers: V2, V2 → 320 and V2 → V0. The "hf/ref interval" trigger now exists as `HoleStats.hf_holes_upper` / `ratio_upper` (block jackknife, 99 %). Note that the bound's width is *not* binomial, so a straddle test has to use those fields, not a cell count.
