# Prototype the MP3-grid quantisation feature

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 03

## Question

Does a measure of MP3 quantisation, taken on decoded audio at the best grid offset, separate **Genuine** files from MP3-derived ones where today's features can't?

Use the feature [How published methods detect an earlier MP3 encode](03-mp3-double-compression-research.md) recommends (grid contrast on the exact MP3 filterbank, stereo decode), as a throwaway script under `tests/`, run on `corpus/` and `corpus_holdout/` only. Report its distribution for:

- **genuine lossless** against **Transcodes** from 128 kbps, 320 kbps and V0, including the cases that are still hard today (Miles Davis and BADBADNOTGOOD V0, Skrillex 320, Django and Robert Johnson, the Horowitz 128 and 192 kbps transcodes);
- **genuine CBR MP3s** against **Upscales**, including Mertens CBR 256 and Victoria and Iotunn CBR 320. Log the best and second-best offsets for each: a gapless LAME → LAME chain may put both grids at the same phase (see the research resolution), so first check which case `build_corpus.py` produces;
- **short excerpts**, and quiet files after dither;
- the **runtime** per track in fast and deep mode, against the map's budget.

Done when the human has seen the separation plots or tables and decided whether the feature goes into `core/`, and as what kind of evidence (upgrade **Suspicious** only, or a rule of its own). Record that decision and the measured margins in the answer.

## Resolution

Resolved 2026-12-17. Measurements: [04-mp3-grid-tables.md](../assets/04-mp3-grid-tables.md). Throwaway scripts: `tests/proto_mp3_grid.py` (the scan) and `tests/proto_mp3_grid_report.py` (the tables).

**The feature works for Transcodes.** It is a **Grid Contrast** on the exact layer III filterbank, with the window taken from FFmpeg's ISO table. Two details were confirmed empirically: the encoder butterfly sign is −1, and odd subbands need frequency inversion. The statistic counts coefficients above 2 × the 16-bit rounding noise, as min(L+R, M+S) per granule. The count curves of the three fast-mode windows are summed on absolute offsets, and the robust z is taken against the ±16 neighbouring offsets. The search runs on the loudest **clip-free** stretch of each window. Clipping after the MP3 decode erased the grid on loud masters: Skrillex 320 → FLAC went from z 0.9 to 43.

Measured margins at the budget-sized config (3 × 0.25 s, k = 2, all bands):

| class | n | z |
|---|---|---|
| genuine lossless containers | 152 | max **1.86** |
| AAC / Opus transcodes (no MP3 grid) | 123 | max **1.74** |
| MP3-derived lossless fakes | 348 | **343 at z ≥ 6**, 344 at z ≥ 4 |

- **Below 6:** quiet historic Ferrier 256/320/V0 (−22 dB RMS), all still `ok` today, and Garbarek 10 s 320 (z 3.8, `partial` today). The resampled 96 kHz chain has no grid, as expected.
- **Fixes:** every MP3 fake that is not `ok` today has z ≥ 6 (23 in fast mode, 27 in deep). That includes BADBADNOTGOOD V0, Skrillex 320, Horowitz 128/192/320, Hedges V0, Robert Johnson V0, Goodman, Albéniz and Nick Cave 320, and the short V0 and 128 files.
- **The per-band counts:** the high band helps quiet material on a 1 s search but is noisy on 0.25 s (genuine max 5.0). Use all bands.

**Decided with the human:**

- **Lossless containers.** Grid z ≥ 6 is a **rule of its own**: Fake "Transcoded from MP3", whatever the **Cutoff**. 4 ≤ z < 6 may turn a Genuine verdict into **Suspicious**, never Fake. A missing grid **never** clears a Suspicious verdict, because AAC, Opus and resampled transcodes show none either.
- **MP3 containers and Upscales.** The grid doesn't help here. Every LAME encode in the corpus lands on absolute offset 48, so the earlier grid inside an Upscale **coincides** with the container's own: the second-best offset's z is ≤ 7.7 for both genuine MP3s and Upscales.
  - Grid depth separates 128 → 320 (drop 0.27–0.58) and 128 → V0 (0.37–0.57) from genuine CBR 320 (≤ 0.24) and V0 (≤ 0.31). It does not separate 192 / V2 / library → 320.
  - Genuine Mertens CBR 256 and Victoria and Iotunn CBR 320 (`corpus_final/`, report-only) measure drop 0.15–0.18, inside the Upscale range.
  - Next step: a new prototype ticket for the research's lattice / ±1 fallback.
- **Runtime.** The scan takes 0.44 s per track single-threaded at 3 × 0.25 s, over the 0.3 s fast budget. A full search on one window plus a confirm-only score on the other two is estimated at ~0.2 s; the build ticket must measure it. Deep mode at 8 × 0.25 s ≈ 1.2 s fits. The stereo decode adds ~0.05 s per 50 s file.
