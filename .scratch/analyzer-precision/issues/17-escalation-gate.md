# Run the acceptance gate and runtime check for fast-mode escalation

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

Does the fast-mode escalation built for [Escalate borderline fast-mode verdicts](06-fast-mode-escalation.md) pass the map's acceptance gate and runtime budget? The code is already committed. Its behaviour: a fast lossless verdict that isn't Fake, with a brickwall at 19.8–20.85 kHz and a hole bound that straddles the veto limits or can't be measured, is decided again on 6 windows (`ESCALATED_WINDOW_FRACTIONS`).

**Run this ticket next.** It is the only thing between ticket 06 and its resolution. Close it, then close 06 with the numbers below.

Checklist (AFK):

1. **`corpus/`:** done on 2026-12-17 on the laptop. 250 → 250 ok in both modes, with no per-file verdict change. Re-run only if `core/` has changed since commit "Build fast-mode escalation…".
2. **`corpus_holdout/`:** `tests/run_corpus.py --root tests/test_samples/corpus_holdout --features`. Before running, snapshot `results.csv`, then compare per file:
   - expected: fast 839 and deep 840 unchanged;
   - the unscored `_sources/flac_piano_winston.flac` goes Suspicious → Genuine in fast;
   - no ok file goes not ok.

   The prototype predicts exactly this ([findings](../assets/06-escalation-findings.md)).
3. **Tests:** `tests/test_full_suite.py` and `tests/test_analyzer_verdicts.py` (72/72 and 27/27 on the laptop).
4. **Runtime:** `tests/run_worker_headless.py FOLDER --mode fast` at HEAD and at the commit before the escalation (a clean `git worktree`), on two folders:
   - the random library sample listed in [06-random-library-list.txt](../assets/06-random-library-list.txt). Paths are relative to the music share; copy them out read-only. The veto-zone trigger should fire on none of them, so expect no change;
   - the early-digital set (the files in [05-hole-bound-library.csv](../assets/05-hole-bound-library.csv)). Expect about half to escalate, at roughly +0.6 s each on the laptop.

   Report the median and p95 per-track gap. The budget is ≤ +0.3 s per track in fast mode. If the early-digital median goes over it, say so: the human accepted that cost only for collections of that kind.
5. **Library check:** in the fast run on the early-digital set, about 11 tracks should go Suspicious → Genuine, matching deep, and none should go to a harsher verdict.

Done when the numbers are recorded in a resolution here and in 06's resolution, 06 is closed, and the map's Decisions-so-far entry for 06 is written.

## Resolution

**Passed** (2026-12-18, desktop clone, Windows, at commit "Build fast-mode escalation…"). Per-track runtime and verdicts: [17-escalation-runtime.csv](../assets/17-escalation-runtime.csv).

1. **`corpus/`:** not re-run; `core/` hasn't changed since the laptop run (250 → 250 in both modes, no verdict changed).
2. **`corpus_holdout/`:** run at the commit before the escalation (a `git worktree`) and at HEAD, both on this machine, then compared per file.
   - fast 839 → 839, deep 839 → 839, no ok file lost;
   - the only change in either mode is the unscored `_sources/flac_piano_winston.flac`, Suspicious → Genuine (Band-Limited Master) in fast, as predicted.
   - **Platform note:** deep is 839 here at *both* commits, against 840 on the laptop. The difference is `fake_mp3/historic_django_V2to320.mp3`, which is FAIL (Genuine 320 kbps) in deep on Windows. It predates the escalation, which only touches lossless containers. Fast/deep disagreements here: Django V2 (FAIL fast / ok deep) and Django V2 → V0 (ok / FAIL).
3. **Tests:** `test_analyzer_verdicts.py` 72/72, `test_full_suite.py` 27/27.
4. **Runtime** (`run_worker_headless`-style headless worker, fast, single process, best of 2 interleaved runs per track, files copied out of the share):

   | folder | tracks | escalated | base median / p95 | HEAD median / p95 | per-track gap median / p95 |
   |---|---|---|---|---|---|
   | random library sample | 110 | 0 | 0.22 / 0.47 s | 0.22 / 0.47 s | +0.00 / +0.02 s |
   | early-digital set | 122 | 64 | 0.42 / 0.47 s | 1.01 / 1.20 s | **+0.62 / +0.76 s** |

   An escalated track costs +0.72 s (median). **The early-digital median gap is over the +0.3 s budget**, because 52 % of that set escalates. The human accepted that cost for collections of that kind only; on the random library sample the trigger fires on nothing and runtime is unchanged.
5. **Library check:** in fast, 11 early-digital tracks go Suspicious → Genuine (Bill Douglas, Fauré, Winston ×2, Garbarek ×4, Les Luthiers, Stolzman ×2), the same 11 the prototype listed as moving toward deep. None goes to a harsher verdict. Suspicious count 64 → 53. The random sample is unchanged (103 Genuine, 7 Fake).
