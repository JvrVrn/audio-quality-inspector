# Escalate borderline fast-mode verdicts

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 05, 12, 17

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

## Progress (2026-12-17, laptop; not resolved yet)

**Decided with the human.** Escalate only in the **veto zone**: a lossless file, not Fake, with a brickwall at 19.8–20.85 kHz, whose 99 % hole bound straddles the veto limits (hf 1.3 %, ratio 1.45) or can't be measured (no bound, or coverage < 0.1). An escalated file decodes **3 more windows** (35/62/90 %), 6 × 10 s in all.
- **Rejected:**
  - the ±0.15 kHz limit trigger: it fires on 17 % of random library tracks and changes none of them;
  - the grid trigger: no effect;
  - the weak-cliff and low-cliff triggers: they flip Fake → Genuine, which the strictness rule doesn't allow;
  - 6 more windows: never better than 3 overall.
- **Details:** [06-escalation-findings.md](../assets/06-escalation-findings.md). Prototype: `tests/proto_fast_escalation.py`.

**Built (TDD):**
- `core/decoder.py`: `decode_audio(..., window_fractions=)` with `FAST_WINDOW_FRACTIONS`. A track too short for windows is decoded whole.
- `core/analyzer.py`: `evaluate_track` → `_evaluate_track(track_info, mode, window_fractions)`. `_hole_bound_borderline()`, the `VETO_MAX_HF_HOLES` / `VETO_MAX_RATIO` constants and `ESCALATED_WINDOW_FRACTIONS` are new. The escalated pass never escalates again and keeps the fast result if it errors. Its explanation says the scan was widened.
- **Tests:** 6 verdict tests in `FastEscalationTests` (straddle and unmeasurable bounds escalate; a clean bound, a Fake verdict and deep mode don't; no second escalation) and 2 decoder tests in `EscalatedDecodeTests`. Each guard test was checked against a mutation of its guard. `test_analyzer_verdicts.py` passes 72/72 and `test_full_suite.py` 27/27.

**Gate so far:** `corpus/` is 250 → 250 ok in both modes, with no verdict changed. The holdout run and the runtime measurement were cut short (end of session) and moved to [Run the acceptance gate and runtime check for fast-mode escalation](17-escalation-gate.md), which must run next. Close this ticket once that one passes.

## Resolution

Adopted and built (2026-12-17), gate passed (2026-12-18) in [Run the acceptance gate and runtime check for fast-mode escalation](17-escalation-gate.md).

- **Trigger (agreed with the human):** the veto zone only. A fast lossless verdict that isn't Fake, with a brickwall at 19.8–20.85 kHz and a 99 % hole bound that straddles the veto limits (hf 1.3 %, ratio 1.45) or can't be measured, is decided again on 6 windows (`ESCALATED_WINDOW_FRACTIONS`, the usual 3 plus 35/62/90 %). The ±0.15 kHz limit, grid, weak-cliff and low-cliff triggers and the 9-window variant were rejected ([findings](../assets/06-escalation-findings.md)).
- **Gate:**

  | corpus | fast ok | deep ok |
  |---|---|---|
  | `corpus/` | 250 → 250 | 250 → 250 |
  | `corpus_holdout/` | 839 → 839 | 839 → 839 (desktop; 840 on the laptop, see 17) |

  No ok file lost. The only verdict change is the unscored Winston source, Suspicious → Genuine in fast. Tests: 72/72 and 27/27.
- **Library:** 11 of 122 early-digital tracks go Suspicious → Genuine in fast, toward deep, and none gets harsher. The random library sample doesn't trigger once.
- **Runtime:** unchanged on the random library sample (median gap +0.00 s). On the early-digital set 64/122 tracks escalate at +0.72 s each, so that set's median gap is +0.62 s (p95 +0.76 s), over the +0.3 s budget. The human accepted that cost only for early-digital collections like this one.
- **Not fixed by escalation:** the Django MP3 disagreements (V2, V2 → V0; and V2 → 320 on the laptop), Garbarek *Cego Aderaldo* (slope-gate fog), and the coverage-floor Clemencic/Villancicos cases.
