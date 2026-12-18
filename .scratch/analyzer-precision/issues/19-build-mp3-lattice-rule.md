# Build the MP3 lattice rule into core/

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: 20

## Question

Port the lattice test from `tests/proto_mp3_lattice.py` into `core/` (a new module, or `core/mp3_grid.py` if that stays simple) and wire it into `evaluate_track` for MP3 containers, as decided in [Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md). Work with `/tdd`. It builds on the parity fix in [Fix the odd-subband parity in core/mp3_grid.py](20-fix-mp3-grid-parity.md).

- **Scan (MP3 containers only):**
  - stereo float decode (`decode_audio(..., stereo_out=...)`) and the container's grid from the zero-count search on a clip-free chunk, falling back to offset 48;
  - exact layer III filterbank per granule, L/R and M/S, bands ≥ sfb 6, sfb tables for 32/44.1/48 kHz (MPEG-2 rates: no data);
  - last-encode step = the smallest-RMS fit with max residual < 0.08 on the ladder `2^((j + 0.664) · 3/16)`;
  - a granule counts only if ≥ 90 % of its bands fit;
  - eligible band: ≥ 6 nonzero values, max |q| ≥ 3; hit when some Δ ≥ 4 lattice holds every nonzero value within 0.5/ratio + 0.02 with n ≥ 1.
  - Vectorise the ladder search; the prototype's Python loops take ~2.7 s per file.
- **Verdict:**
  - ≥ 100 eligible bands and hit ≥ 0.10 → Fake "Upscaled MP3 (re-encoded from a coarser MP3)". An existing Fake keeps its text.
  - A low hit or too few eligible bands changes nothing; the lattice never clears a file.
  - Lossless containers are not scanned.
- **Runtime:**
  - run the scan only when the MP3 container's verdict isn't already Fake;
  - fast mode stays within the map's +0.3 s per track, measured with `tests/run_worker_headless.py` on MP3 files; deep mode within its budget, and give the running totals;
  - choose the granule count for the budget, then re-measure the separation at that count on both tuning corpora and the V1–V5 ladder. Eligible bands scale with granules, so re-pick the 100-band floor and the 0.10 limit if the genuine maximum moves.
- **Records:** `AnalysisResult.lattice_hit` / `lattice_eligible`, and `run_corpus.py --features` columns.
- **Gate:** the map's acceptance gate. Expected: `corpus/` unchanged, holdout +34 (fast) and +34 (deep), no ok file lost. Verdict tests from real PyAV round trips:
  - genuine LAME CBR 320 and V2 → not flagged;
  - V2 → V0 and 128 → V0 → Fake;
  - an Upscale decoded from an excerpt (misaligned grids) → unchanged;
  - a container at a non-48 grid phase still recovers its lattice;
  - silence and short excerpts → no change.

Done when the rule is in `core/` with tests, the gate passes, and the answer gives the before/after per corpus, the measured runtimes, and the fate of the 8 sfb21-cliff 128 → V0 files of [Catch sfb21-cliff 128 → V0 Upscales with grid depth](16-sfb21-vbr-upscales.md).

**After the parity fix (2026-12-18):** `core/mp3_grid._hybrid` now makes the inversion parity relative to each granule's start frame, with `granule_parity=True` as the default. `tests/proto_mp3_lattice.hybrid_at` no longer applies its own flip, so port it as it stands. Don't re-add the `offset // 32` correction. The starts passed to `_hybrid` must be in frames of the same `_subbands` call, as they already are.

## Resolution

Resolved 2026-12-18 on the desktop. Gate, separation and runtime: [19-lattice-build-findings.md](../assets/19-lattice-build-findings.md). Per-file data: [19-lattice-build-corpora.csv](../assets/19-lattice-build-corpora.csv). Granule sweep: `tests/proto_lattice_granules.py` (throwaway).

**Built.** The scan is `core/mp3_lattice.py` (`lattice_scan`), the prototype's statistic vectorised with exact pre-filters on each band's largest values. Its values match the prototype's. `mp3_grid.granule_coefficients` runs the filterbank only on the chosen granules and keeps each granule's real frame parity. It is wired into `evaluate_track` for MP3 containers whose verdict isn't already Fake: ≥ 100 eligible bands and hit ≥ 0.10 → Fake "Upscaled MP3 (re-encoded from a coarser MP3)". A low hit or too few bands changes nothing. Lossless containers aren't scanned. Recorded as `lattice_hit` / `lattice_eligible`, plus `run_corpus.py --features` columns. 16 tests: 8 on real LAME round trips, 8 on the verdict.

- **Granules:** 150 in fast mode, 300 in deep. With ≥ 100 eligible bands, genuine files reach 0.042 (fast) and 0.038 (deep) across both tuning corpora, the rebuilt V1–V5 ladder and `corpus_final/`, so the floor and the limit stand. The only file flagged outside the fakes is the unverified Isaak CBR 256 source, already Fake.
- **Grid offset:** every tuning MP3 sits at offset 1 in the decoder's window positions (the prototype's 48 plus the 529-sample delay). The scan tries offset 1 and keeps it when ≥ 2 granules fit (none fit at a wrong offset); otherwise a 0.1 s Grid Contrast search finds it. A full search would have cost more than the scan.
- **Gate:** `corpus/` 250 → 250 in both modes, no verdict change. `corpus_holdout/` 862 → **897** (fast, +35) and 862 → **898** (deep, +36), no ok file lost, no other verdict change. The ticket expected +34. The extra catches are a fast/deep R. Johnson 128 → V0 split and the Skrillex 320/256 chains.
- **Runtime** (38 library MP3s, paired, idle machine): fast +0.098 s median (max +0.19), deep +0.37 s (+9.2 %). Earlier map rules cost MP3 containers nothing, so the map's totals for MP3 files are +0.10 s fast and +9.4 % deep, inside both budgets. The lossless totals in [Bring deep mode back within the runtime budget](21-deep-runtime-budget.md) are unchanged.
- **The 8 sfb21-cliff 128 → V0 files** of [Catch sfb21-cliff 128 → V0 Upscales with grid depth](16-sfb21-vbr-upscales.md) are all Fake now, in both modes (hits 0.34–0.90 on 1,007–6,038 eligible bands). The closest genuine files score ≤ 0.018: Torrent V1 0.018, Vangelis V2 0.011, Palestrina V2 0.013, and Django V1 has no data. That ticket closes as superseded.
- **Known misses that stay:** historic Django and R. Johnson Upscales (no eligible bands), and library-source Upscales (misaligned grids, hits 0.017–0.020).
- **Environment:** this machine's corpora were the 2026-12-08 copies. They were restored from the backup with the map's procedure and the ladder was rebuilt; `corpus_sealed/` was not touched.
