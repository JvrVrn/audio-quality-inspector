# Score the Sealed Set and close the map

Type: task
Status: open
Assignee: none
Blocked by: 26

## Question

This is the map's last step, run once every rule and confidence change is in `core/`.

- Score `corpus_sealed/` **once** with `tests/run_corpus.py --features` in both modes, and report it as is. Don't tune anything on it afterwards.
- Re-run the acceptance gate a last time: `corpus/` at ≥ 246/250 with no ok file lost since the map's start, `corpus_holdout/` no worse, and `corpus_final/` reported.
- Measure runtime against the budget with `tests/run_worker_headless.py` on the Windows laptop, as [Bring deep mode back within the runtime budget](21-deep-runtime-budget.md) did. Fast may cost at most ~+0.3 s per track, and deep at most ~+30 %.
- Rewrite `HANDOFF-analyzer-next-steps.md` for what the map built and what it left as known misses, and keep `CLAUDE.md` and `GLOSSARY.md` in step with it.
