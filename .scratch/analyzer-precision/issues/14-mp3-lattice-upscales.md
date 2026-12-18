# Prototype the requantisation lattice test for Upscales

Type: prototype
Status: open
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
