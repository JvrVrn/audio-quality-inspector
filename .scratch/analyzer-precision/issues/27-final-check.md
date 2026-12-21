# Score the Sealed Set and close the map

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: 26

## Question

This is the map's last step, run once every rule and confidence change is in `core/`.

- Score `corpus_sealed/` **once** with `tests/run_corpus.py --features` in both modes, and report it as is. Don't tune anything on it afterwards.
- Re-run the acceptance gate a last time: `corpus/` at ≥ 246/250 with no ok file lost since the map's start, `corpus_holdout/` no worse, and `corpus_final/` reported.
- Measure runtime against the budget with `tests/run_worker_headless.py` on the Windows laptop, as [Bring deep mode back within the runtime budget](21-deep-runtime-budget.md) did. Fast may cost at most ~+0.3 s per track, and deep at most ~+30 %.
- Rewrite `HANDOFF-analyzer-next-steps.md` for what the map built and what it left as known misses, and keep `CLAUDE.md` and `GLOSSARY.md` in step with it.

## Resolution

Resolved 2026-12-21 on the desktop clone, at `0bfc5ed` (the last change to `core/`). Findings, tables and the runtime method: [27-final-check-findings.md](../assets/27-final-check-findings.md). Sealed Set results: [27-sealed-results.md](../assets/27-sealed-results.md) and [27-sealed-results.csv](../assets/27-sealed-results.csv). Per-file moves since the map's start: [27-start-vs-head-moves.csv](../assets/27-start-vs-head-moves.csv). Comparison tool: `tests/proto_final_check.py` (throwaway).

**Acceptance gate: passed.** The map's start (`fae6540`) and HEAD were scored per file on the same corpora.

| corpus | fast ok | deep ok | ok files lost |
|---|---|---|---|
| `corpus/` | 246 → **250** of 250 | 246 → **250** | 0 |
| `corpus_holdout/` | 783 → **897** of 910 | 775 → **898** | 0 |
| `corpus_final/` (report only) | 421 → **427** of 441 | 422 → **426** | 1, the intended 19.06 kHz V0 → 320 Suspicious from [24](24-lame-emptied-top-band.md) |

No genuine file is called Fake on either tuning corpus. On `corpus_final/` that count falls from 8 to 5 (fast) and from 7 to 4 (deep): the CBR Band-Limited Masters and Victoria's 12 s excerpt. Test suites: 154/154 and 27/27. Headless worker: 0 errors.

**Sealed Set, scored once, as is:** **794 / 804 ok fast (98.8 %)** and **789 / 804 deep (98.1 %)**, with no partials and no errors.

- **Genuine called Fake:** 3 file-modes, all deep: Vollenweider's master in FLAC, WAV and ALAC. Its 99 % hf-hole bound is 1.31 % against the veto's 1.30 % limit, with no grid and no codec edge.
- **Genuine called Suspicious:** Fauré in deep mode (a slope-15 cutoff at 17.85 kHz on an almost empty band) and two 8 s excerpts.
- **Fake called Genuine:**
  - 5 library-source MP3 Upscales whose grids don't align;
  - 2 Dylan chains that are mislabelled: MPEG-2 at 22.05 kHz stops at 160 kbps, so "→ 320" is really 160 → 160;
  - 1 AAC 256 → FLAC that the fast AAC search missed (z 0.33 fast, 37 deep).

Nothing was tuned afterwards.

**Runtime**, on the desktop only (the human's choice; the laptop wasn't available), paired against the map's start:

- **Lossless:** +0.19 s fast and +7 % deep. Against ticket 21's build, measured on the laptop at +0.28 s and +1 %, HEAD adds +0.02 s fast and nothing deep. The laptop estimate is therefore about **+0.3 s fast** (at the budget's edge) and **~+0 % deep**.
- **MP3:** ±0.00 s fast and −18 % deep.
- **MP3 cliff Fakes** with the lattice: +0.00 s fast and +8 % deep against the start, about +0.1 s more on the laptop than at ticket 21.
- **Not measured on the laptop at HEAD:** the escalation cost on early-digital collections (+0.6 s, accepted in ticket 17).

**Docs:**

- `HANDOFF-analyzer-next-steps.md` is rewritten: where it stands, tools, every rule with its margins, eight known misses, undecided leads, and the validation gate.
- `CLAUDE.md` gains the corpus commands, fast-mode escalation and a pointer to the handoff.
- `GLOSSARY.md`: a Sealed Set becomes seen once scored.

**The map is done.** No open ticket or fog is left. The Sealed Set's one direct lead goes to the handoff as an undecided lead for a fresh effort, rather than a ticket on this map: a margin band around the veto's hole bound that would make knife-edge masters Suspicious.
