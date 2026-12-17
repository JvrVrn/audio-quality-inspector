# MP3-grid prototype: measurements

Asset for [Prototype the MP3-grid quantisation feature](../issues/04-mp3-grid-prototype.md). Measured 2026-12-17 on `corpus/` and `corpus_holdout/` (1 187 files). Three Band-Limited Master albums from `corpus_final/` were scanned **report-only**, with no tuning on them.

- **Scripts (throwaway):** `tests/proto_mp3_grid.py` (the scan) and `tests/proto_mp3_grid_report.py` (these tables).
- **Per-file results:** `tests/test_samples/<corpus>/grid_results.csv`, from 3 windows × 1 s with floors k = 1, 2, 4. `grid_results_fast025.csv` holds the budget-sized config: 3 windows × 0.25 s, k = 2.

## What the scan does

- **Filterbank:** the exact MPEG-1 layer III analysis filterbank, long blocks only. The window comes from FFmpeg's `ff_mpa_enwindow`, which is the ISO table exactly, read out of PyAV's avcodec DLL. Two checks were made empirically:
  - the encoder alias butterfly is the inverse of the decoder's (sign −1): z 29 vs 16 with the other sign or with none;
  - frequency inversion of odd subbands is needed: z 29 vs 5 without it.
- **Count:** for every offset 0–575, count the hybrid coefficients above k × the 16-bit rounding noise. Per granule, take the smaller of the L+R and M+S counts.
- **Score:** robust z of each offset against its ±16 neighbours.
- **Windows:** the app's fast-mode windows (10 s at 20/50/75 %, or the whole file when it is under 45 s). In each, search the loudest **clip-free** stretch, then **sum the three count curves on absolute offsets** before scoring ("combined z").
- **Clip-aware:** granules whose analysis support touches a sample at full scale are dropped. The stretch picker scores energy × clean share. Loud masters (Skrillex) clip after the MP3 decode, and the clipping erased the grid: Skrillex 320 → FLAC went from z 0.9 to 43.
- **Bands:** per-band counts (< 6 kHz, 6–16 kHz, > 16 kHz) were also logged. The high band helps quiet material at the long search, but it gets noisy at the short one: genuine max 5.0. **The all-band k = 2 statistic is the robust choice.**

## Separation (budget config: 3 × 0.25 s, k = 2, combined z, all bands)

| class | n | max z | MP3 fakes caught at z ≥ 4 / 6 / 8 |
|---|---|---|---|
| genuine lossless containers (excerpts, WAV, ALAC, 24-bit, resampled, short, synthetic, full library tracks) | 152 | **1.86** | — |
| AAC and Opus → lossless transcodes (no MP3 grid, as expected) | 123 | **1.74** | — |
| MP3-derived lossless fakes (excluding the 96 kHz resample) | 348 | — | 344 / **343** / 334 |

With 3 × 1 s and k = 2, the genuine max is 1.42, the AAC/Opus max 1.47, and 344 / 340 / 334 of the fakes are caught.

**Below z 6 at the budget config** (all quiet historic material, and every one is still `ok` today through the **Cliff** rules): Ferrier 256 / 320 / V0 (z 1.1–5.1, −22 dB RMS). Garbarek 10 s 320 (z 3.8, −25 dB) is `partial` today. The 96 kHz resample of Amarok has no grid, as expected.

**MP3-derived fakes that are not `ok` today but have grid z ≥ 6:** all 23 in fast mode (18 FAIL, 5 partial) and all 27 in deep mode. They include:
- BADBADNOTGOOD V0 (z 65)
- Skrillex 320 → FLAC/WAV (43) and Skrillex 12 s V0 (85)
- Hedges V0 and 12 s V0 (54–56)
- Horowitz 128 / 192 / 320 (26 / 13 / 11)
- Robert Johnson V0 (13)
- Goodman, Albéniz and Nick Cave library 320 (22–50)
- Django 6 s 128 (44), Garbarek 6 s 128 (25), Occulta 12 s V0 (11), Amarok 12 s V0 (7)
- deep only: Django fromV2 24-bit (34), Einaudi from256 (16), Piaf and Winston V0 (39 / 12), Torrent 192 (32)

**Genuine lossless files that fail today** (Vangelis and Winston, "Suspicious … ~320k"): no grid (z ≤ 1.2). A missing grid is **not** proof of genuine: AAC, Opus and resampled chains have none either.

## MP3 containers and Upscales

- **Every LAME encode in the corpus lands on the same absolute offset (48),** the intermediate encode of every Upscale included. `build_corpus.py` decodes gaplessly, so the two grids **coincide**. The second-best offset never stands out: z2 ≤ 7.7 for both genuine MP3s and Upscales. A second-grid search can't see these Upscales.
- **The depth of the container's grid** (`drop` = 1 − count at best offset / median count, k = 2, 3 × 1 s) mostly re-measures how sparse the first encode left the spectrum:

| group | n | drop min | median | max |
|---|---|---|---|---|
| genuine CBR 320 | 31 | 0.003 | 0.164 | 0.235 |
| genuine CBR 256 | 31 | 0.026 | 0.199 | 0.274 |
| genuine V0 | 31 | 0.053 | 0.205 | 0.314 |
| upscale 128 → 320 | 31 | 0.272 | 0.446 | 0.584 |
| upscale 160 → 320 | 31 | 0.190 | 0.339 | 0.496 |
| upscale 192 → 320 | 31 | 0.126 | 0.271 | 0.415 |
| upscale V2 → 320 | 31 | 0.162 | 0.284 | 0.380 |
| upscale library MP3 → 320 | 15 | 0.044 | 0.130 | 0.188 |
| upscale 128 → V0 | 22 | 0.372 | 0.436 | 0.574 |

- **Band-Limited Master false hits (`corpus_final/`, report-only):** genuine Mertens CBR 256 (drop 0.146), Victoria CBR 320 (0.175) and Iotunn CBR 320 (0.178) sit inside the 192/V2 → 320 Upscale range. **Grid contrast can't clear them.** The route left is the lattice / ±1 histogram on the container's own grid (the research's second prototype).

## Runtime (single thread, idle CPU, 50 s files)

| config | scan per track |
|---|---|
| 3 × 1 s, k = 1/2/4 | 2.54 s |
| 3 × 1 s, k = 2 | 1.95 s |
| 3 × 0.5 s, k = 2 | 1.02 s |
| 3 × 0.25 s, k = 2 | **0.44 s** |

- **Extra decode cost:** a full stereo decode of a 50 s file takes 0.05 s. The app now decodes mono, so stereo is needed for the L/R and M/S counts.
- **Against the budget:** 0.44 s is over the +0.3 s fast-mode budget. A sketched way under it, not measured: search all 576 offsets on one window only, then score the other two windows only at granule starts within ±1 of the found offset's class (3/18 of the work), for an estimated ~0.2 s. BLAS threads, which the prototype pins to 1, would also help.
- **Deep mode:** 8 windows × 0.25 s ≈ 1.2 s fits the +30 % (~1.5 s) budget.

## Group table (budget config, k2_all combined z)

Feature `k2_all_cz`; agree = windows whose best offset matches.

| group | n | min z | p10 | median | max | z>=4 | z>=6 | z>=8 | all windows agree | z2 median | z2 max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| genuine aac 256 m4a | 22 | 0.1 | 0.1 | 0.5 | 1.2 | 0 | 0 | 0 | 0 | 0.4 | 1.1 |
| genuine alac m4a (16-bit) | 22 | 0.1 | 0.2 | 0.4 | 1.1 | 0 | 0 | 0 | 0 | 0.3 | 0.8 |
| genuine lossless | 65 | 0.1 | 0.1 | 0.4 | 1.1 | 0 | 0 | 0 | 0 | 0.3 | 0.9 |
| genuine lossless (resampled) | 2 | 0.1 | 0.2 | 0.2 | 0.3 | 0 | 0 | 0 | 0 | 0.2 | 0.3 |
| genuine mp3 CBR 128 | 31 | 22.5 | 39.1 | 70.4 | 113.8 | 31 | 31 | 31 | 31 | 2.8 | 7.7 |
| genuine mp3 CBR 192 | 31 | 13.5 | 23.6 | 55.3 | 84.2 | 31 | 31 | 31 | 31 | 1.7 | 3.3 |
| genuine mp3 CBR 256 | 31 | 6.8 | 17.1 | 33.0 | 56.2 | 31 | 31 | 30 | 31 | 1.2 | 3.3 |
| genuine mp3 CBR 320 | 31 | 0.9 | 14.4 | 28.2 | 47.1 | 30 | 30 | 30 | 30 | 1.2 | 2.0 |
| genuine mp3 VBR V0 | 31 | 9.1 | 18.1 | 35.8 | 60.8 | 31 | 31 | 31 | 31 | 0.9 | 3.2 |
| genuine mp3 VBR V2 | 31 | 12.8 | 29.5 | 50.8 | 82.0 | 31 | 31 | 31 | 31 | 1.5 | 3.3 |
| short: 10 s lossless -> mp3 CBR 320 | 22 | 1.8 | 9.3 | 23.4 | 49.4 | 21 | 21 | 20 | 22 | 1.6 | 4.0 |
| short: 10 s mp3 320 -> flac | 22 | 3.8 | 7.6 | 16.4 | 35.4 | 21 | 21 | 19 | 22 | 1.3 | 2.4 |
| short: 12 s mp3 128 -> mp3 320 | 22 | 23.3 | 27.4 | 60.0 | 95.2 | 22 | 22 | 22 | 22 | 3.0 | 7.2 |
| short: 12 s mp3 V0 -> flac | 22 | 7.3 | 8.0 | 16.3 | 51.3 | 22 | 22 | 19 | 22 | 1.1 | 2.8 |
| short: 12 s wav | 22 | 0.1 | 0.2 | 0.7 | 1.8 | 0 | 0 | 0 | 22 | 0.5 | 1.7 |
| short: 6 s mp3 128 -> flac | 22 | 20.3 | 27.3 | 45.6 | 78.8 | 22 | 22 | 22 | 22 | 2.1 | 3.1 |
| short: 8 s flac | 22 | 0.1 | 0.2 | 0.7 | 1.9 | 0 | 0 | 0 | 22 | 0.6 | 1.8 |
| source: library aac | 5 | 0.3 | 0.3 | 0.6 | 1.4 | 0 | 0 | 0 | 0 | 0.6 | 1.3 |
| source: library flac (full track) | 31 | 0.1 | 0.1 | 0.3 | 1.3 | 0 | 0 | 0 | 0 | 0.3 | 1.2 |
| source: library mp3 | 28 | 22.7 | 26.4 | 44.2 | 88.5 | 28 | 28 | 28 | 28 | 1.1 | 4.0 |
| synthetic (fake) | 8 | 17.3 | 17.6 | 56.7 | 95.1 | 8 | 8 | 8 | 7 | 0.7 | 1.1 |
| synthetic (genuine) | 8 | 0.1 | 0.1 | 0.1 | 98.7 | 2 | 2 | 2 | 3 | 0.1 | 0.7 |
| synthetic (inconclusive) | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 | 0 | 1 | 0.0 | 0.0 |
| synthetic (not_fake) | 3 | 0.3 | 0.5 | 1.2 | 1.9 | 0 | 0 | 0 | 0 | 1.2 | 1.7 |
| transcode: aac 128 -> flac | 31 | 0.4 | 0.5 | 0.7 | 1.7 | 0 | 0 | 0 | 0 | 0.6 | 1.7 |
| transcode: aac 256 -> flac | 22 | 0.1 | 0.1 | 0.4 | 1.1 | 0 | 0 | 0 | 0 | 0.4 | 1.1 |
| transcode: library aac -> flac | 5 | 0.4 | 0.5 | 0.6 | 1.1 | 0 | 0 | 0 | 0 | 0.6 | 0.8 |
| transcode: library mp3 -> mp3 320 -> lossless | 2 | 15.6 | 16.1 | 18.2 | 20.7 | 2 | 2 | 2 | 2 | 1.4 | 1.4 |
| transcode: library mp3 <=192 -> lossless | 16 | 23.9 | 31.7 | 46.7 | 65.4 | 16 | 16 | 16 | 16 | 0.9 | 1.7 |
| transcode: library mp3 >192 -> lossless | 40 | 14.8 | 16.0 | 24.6 | 41.6 | 40 | 40 | 40 | 40 | 1.0 | 2.8 |
| transcode: mp3 128 -> flac | 31 | 27.1 | 30.9 | 59.2 | 79.4 | 31 | 31 | 31 | 31 | 2.0 | 3.1 |
| transcode: mp3 192 -> flac | 31 | 12.2 | 22.0 | 39.6 | 54.7 | 31 | 31 | 31 | 31 | 1.3 | 3.1 |
| transcode: mp3 256 -> wav | 31 | 2.4 | 14.9 | 23.6 | 40.1 | 30 | 30 | 30 | 30 | 1.0 | 1.8 |
| transcode: mp3 320 -> 96000 Hz -> flac 24-bit | 1 | 0.6 | 0.6 | 0.6 | 0.6 | 0 | 0 | 0 | 0 | 0.5 | 0.5 |
| transcode: mp3 320 -> flac | 31 | 1.1 | 10.6 | 18.6 | 30.4 | 30 | 30 | 29 | 30 | 1.1 | 2.2 |
| transcode: mp3 320 -> wav | 31 | 1.1 | 10.6 | 18.6 | 30.4 | 30 | 30 | 29 | 30 | 1.1 | 2.2 |
| transcode: mp3 V0 -> flac | 31 | 5.1 | 9.6 | 26.1 | 46.3 | 31 | 30 | 28 | 30 | 0.9 | 1.7 |
| transcode: mp3 V2 -> wav 24-bit | 31 | 25.0 | 28.5 | 51.0 | 80.9 | 31 | 31 | 31 | 31 | 1.5 | 3.2 |
| transcode: opus 160 -> 44100 Hz -> wav | 21 | 0.2 | 0.3 | 0.5 | 1.2 | 0 | 0 | 0 | 0 | 0.5 | 1.0 |
| transcode: opus 160 -> flac 48 kHz | 22 | 0.3 | 0.3 | 0.5 | 1.1 | 0 | 0 | 0 | 0 | 0.4 | 1.0 |
| transcode: opus 96 -> flac 48 kHz | 22 | 0.4 | 0.4 | 0.6 | 1.2 | 0 | 0 | 0 | 0 | 0.6 | 1.1 |
| upscale: library mp3 -> mp3 256 | 8 | 12.8 | 25.3 | 36.9 | 44.9 | 8 | 8 | 8 | 8 | 1.0 | 1.6 |
| upscale: library mp3 -> mp3 320 | 15 | 7.5 | 18.3 | 24.5 | 32.7 | 15 | 15 | 14 | 15 | 0.9 | 2.6 |
| upscale: mp3 128 -> mp3 256 | 31 | 22.0 | 40.4 | 68.3 | 109.8 | 31 | 31 | 31 | 31 | 2.6 | 7.2 |
| upscale: mp3 128 -> mp3 320 | 31 | 20.3 | 41.2 | 66.2 | 110.3 | 31 | 31 | 31 | 31 | 2.8 | 6.3 |
| upscale: mp3 128 -> mp3 VBR V0 | 22 | 18.0 | 47.5 | 67.6 | 100.4 | 22 | 22 | 22 | 22 | 2.8 | 7.4 |
| upscale: mp3 160 -> mp3 320 | 31 | 15.5 | 32.0 | 61.4 | 87.9 | 31 | 31 | 31 | 31 | 1.7 | 5.3 |
| upscale: mp3 192 -> mp3 320 | 31 | 13.0 | 27.8 | 50.3 | 83.0 | 31 | 31 | 31 | 31 | 1.6 | 3.2 |
| upscale: mp3 96 -> mp3 192 | 31 | 23.7 | 39.3 | 61.1 | 102.5 | 31 | 31 | 31 | 31 | 3.4 | 7.9 |
| upscale: mp3 V2 -> mp3 320 | 31 | 12.3 | 32.4 | 49.5 | 77.1 | 31 | 31 | 31 | 31 | 1.4 | 3.4 |
| upscale: mp3 V2 -> mp3 VBR V0 | 22 | 13.2 | 28.4 | 49.5 | 72.1 | 22 | 22 | 22 | 22 | 1.5 | 3.5 |
