# Prototype the requantisation lattice test for Upscales

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 04

## Question

In an MP3 container, can a statistic on the last encode's quantised values tell an **Upscale** from a genuine encode where the coincident **Grid** can't? The statistic would be the share of ±1 values or a calibrated histogram.

- **Recovering the values:** PyAV's float decode allows this. Re-analyse on the container's own **Grid** with the exact layer III filterbank, the offset found by `tests/proto_mp3_grid.py`, then snap each band to the |x|^(4/3) · 2^(step/4) lattice, as `choon` and Derrien's LAC do. Then try:
  - Yang/Shi/Huang's ±1 count;
  - Bianchi's calibration: trim a few samples, re-encode at the observed bitrate, and take the χ² distance between the two histograms.
- **Targets:**
  - the CBR **Band-Limited Master** false hits (Mertens CBR 256, Victoria and Iotunn CBR 320; `corpus_final/`, report-only, no tuning);
  - 192 / V2 / library → 320 Upscales, which grid depth doesn't separate (see [04-mp3-grid-tables.md](../assets/04-mp3-grid-tables.md));
  - V2 → V0 Upscales (`corpus_holdout/`, 21–22 of 23 missed). [Catch MP3 → V0 Upscales](10-vbr-upscales.md) found no safe rule: 16 sit at 18.1–18.9 kHz and 221–245 kbps, only 6 kbps above the highest genuine V2 (Cream, 215 kbps), and 7 sit on sfb21 cliffs like a genuine V0. Grid depth doesn't separate them. The human chose to leave them to this ticket rather than adopt a bitrate-only Suspicious rule;
  - every genuine CBR 256/320, V0 and V2 file in both tuning corpora, and the V1–V5 ladder (`tests/proto_vbr_ladder.py`).
- **Check:** whether non-LAME library MP3s (FhG, Blade, Lavf, no-header 320) still fit the lattice.

Done when the human has seen the separation tables and decided whether a rule goes into `core/`, or that the CBR false hits stay known misses.

## Resolution

Resolved 2026-12-18 on the desktop. Measurements: [14-lattice-findings.md](../assets/14-lattice-findings.md). Per-file data: [14-lattice-corpora.csv](../assets/14-lattice-corpora.csv). Throwaway script: `tests/proto_mp3_lattice.py` (scan and `--batch`).

- **The statistic:** recover the last encode's lattice per band from the float decode on the container's own **Grid** (step = the smallest-RMS fit on the codec's 2^(3/16) ladder in |x|^(3/4) units, bands ≥ sfb 6, L/R or M/S per granule). Then count the eligible bands (≥ 6 nonzero values, max |q| ≥ 3) whose nonzero values also sit on an earlier lattice ≥ 1.68× coarser (Δ ≥ 4), within the second encode's rounding. That share is the **hit**.
- **Separation:** genuine files in both tuning corpora and `corpus_final/` score 0.00–0.033 (0.082 at most for Ferrier V4 with 146 eligible bands), across LAME CBR 128–320, V0–V5 and non-LAME library encoders. Synthetic Upscales score medians 0.18–0.55.
- **Decided (human, 2026-12-18):** MP3 containers with ≥ 100 eligible bands and hit ≥ 0.10 → Fake "Upscaled MP3". A low hit or no data never clears. In the prototype this catches 34/42 tuning FAILs (fast) and 34/43 (deep): 128 → V0 11/11, V2 → V0 20/21 (20/22 in deep), plus 3 CBR chains. No genuine file is flagged. Build in [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md).
- **Known misses that stay:**
  - The CBR **Band-Limited Master** false hits (Mertens CBR 256, Iotunn and Victoria CBR 320) score like genuine files (≤ 0.018), and so do library-source Upscales (0.014–0.026). Those are cut from excerpts, so the two grids don't align. The lattice can't clear them.
  - Historic narrow-band files (Django, R. Johnson) give no eligible bands.
- **Not used:** Yang's ±1 share is confounded with bitrate. Bianchi's calibration wasn't needed, because genuine files sit at 0.00–0.03 without a per-file reference.
- **Bug found:** `core/mp3_grid.py` inverts odd subbands on odd *absolute* frames, so the alias butterflies are wrong whenever the grid's `offset // 32` is even. Every untagged library MP3 (grid at 48 + 529 = offset 1) failed recovery until the prototype fixed it. The human chose to fix it first, in [Fix the odd-subband parity in core/mp3_grid.py](20-fix-mp3-grid-parity.md).
- **Runtime:** 2.4–3.1 s per file in the unvectorised prototype (300 granules). The build must vectorise it and re-check the separation at its own granule count.
