# Requantisation-lattice test for MP3 Upscales: findings (ticket 14)

Prototype: `tests/proto_mp3_lattice.py`. Per-file data: [14-lattice-corpora.csv](14-lattice-corpora.csv) (873 MP3s: `corpus/`, `corpus_holdout/`, `corpus_final/` report-only, V1–V5 ladder; `corpus_sealed/` not touched).

## Method

1. Decode the MP3 container to float stereo (PyAV `mp3float`, no 16-bit rounding) and find its own **Grid** with the zero-count search of `core/mp3_grid` on a mid-file chunk.
2. Re-analyse 300 granules spread over the file with the exact layer III filterbank, in L/R and M/S. Bands below ~1 kHz (sfb 0–5) are skipped because they don't recover precisely enough.
3. **Last encode's step:** dequantised values are `t · q` in `|x|^(3/4)` units, with `t = 2^((j + 0.664) · 3/16)` (the codec's 2^(1/4) step ladder; the 0.664 phase was measured once and fits every encoder seen). For each band, take the ladder step with max residual < 0.08 and the **smallest RMS residual**. That picks the last encode's own lattice: the earlier encode's coarser lattice only fits to within ~0.5/ratio, and exact sub-lattices (t/8) fit with 8× the residual. Each granule takes L/R or M/S, whichever fits more bands. A granule counts only if ≥ 90 % of its bands fit (this drops short-block granules).
4. **Earlier lattice ("hit"):** a band is **eligible** when it has ≥ 6 nonzero values and max |q| ≥ 3. It is a **hit** when, for some Δ ≥ 4 (an earlier step ≥ 2^(12/16) = 1.68× coarser), every nonzero value lies within the second encode's rounding (0.5/ratio + 0.02) of `t·2^(3Δ/16) · n` with n ≥ 1. The file's `hit` is hits / eligible bands.

## Bug found on the way: odd-subband parity in `core/mp3_grid.py`

`_subbands` inverts odd subbands on odd **absolute** subband frames. That matches the encoder (odd samples *of the granule*) only when the granule starts on an odd frame, i.e. `(offset // 32)` odd, as at offset 48, the phase of FFmpeg-decoded gapless LAME files. At other phases the alias butterflies get the wrong sign. `_ALIAS_SIGN = -1` was tuned empirically at offset 48 and only hides the problem there. Shifting a genuine CBR 256 by 16, 32 or 529 samples moves its grid to an even-frame phase. That dropped the lattice fit from 0.463 to 0.002 and broke recovery on every untagged library MP3 (grid at offset 1 = 48 + 529). Negating odd subbands when `(offset // 32)` is even restores 0.46 at every shift. The prototype carries the fix. In `core/` the Grid Contrast of lossless containers is still affected for transcodes whose grid sits at an even-frame phase (excerpts, non-gapless decodes); the core comment records z 29 vs 16 for the two signs.

## Separation (fast/deep don't apply: the scan reads the MP3 container directly)

| set | expected | chain | n | hit min | median | max |
|---|---|---|---|---|---|---|
| tuning | genuine | CBR 128 / 192 / 256 / 320 | 128 | 0.000 | 0.015–0.018 | 0.030 |
| tuning | genuine | VBR V0–V5 (incl. ladder) | 192 | 0.000 | 0.016–0.018 | **0.082** (Ferrier V4, 146 eligible) |
| tuning | genuine | 10 s CBR 320 | 23 | 0.000 | 0.017 | 0.080 (Torrent, 25 eligible) |
| tuning | fake | 128 → V0 | 23 | 0.000 | 0.507 | 0.977 |
| tuning | fake | V2 → V0 | 23 | 0.000 | 0.545 | 0.826 |
| tuning | fake | V2 → 320 | 32 | 0.000 | 0.486 | 0.870 |
| tuning | fake | 192 → 320 | 32 | 0.000 | 0.444 | 0.925 |
| tuning | fake | 160 → 320 | 32 | 0.051 | 0.330 | 0.730 |
| tuning | fake | 128 → 320 | 33 | 0.019 | 0.229 | 0.406 |
| tuning | fake | 128 → 256 | 32 | 0.038 | 0.408 | 0.787 |
| tuning | fake | 96 → 192 | 32 | 0.000 | 0.474 | 0.923 |
| tuning | fake | 12 s 128 → 320 | 23 | 0.000 | 0.181 | 0.411 |
| tuning | fake | **library MP3 → 256 / 320** | 23 | 0.014 | 0.018 | 0.026 |
| tuning | unverified | library MP3 sources | 28 | 0.000 | 0.014 | 0.208 (Isaak CBR 256, already Fake "from ~224k") |
| final | genuine | all LAME CBR/VBR | 98 | 0.000 | 0.015–0.018 | 0.024 |
| final | fake | synthetic LAME → LAME | 98 | 0.064 | 0.19–0.51 | 0.865 |
| final | fake | library MP3 → 256 / 320 | 9 | 0.014 | 0.017 | 0.022 |

- With ≥ 100 eligible bands, no genuine file in either tuning corpus or `corpus_final/` reaches 0.10. Above 2,000 eligible bands the genuine maximum is 0.033.
- Zeros: historic narrow-band files (Ferrier, Horowitz, Django, R. Johnson, Torrent) and some short or loud excerpts give 0 eligible bands. That is no information, not a low score.
- **Library MP3 → MP3 Upscales look genuine.** The corpus builder cuts these from a 30 % excerpt, so the first encode's grid sits at an arbitrary phase against the second's, and its lattice is invisible on the container's grid. The same holds for real Upscales made from edited or non-gapless decodes. A low hit is therefore never evidence of a genuine file.
- **Non-LAME library MP3s** (FhG VBR, Blade, OMT, iTunes, untagged 320, LAME 3.91): all recover the container lattice once the parity bug is fixed (median 214–240 of 300 granules fit), and score 0.004–0.038.
- **Yang's ±1 share** is confounded with bitrate (genuine CBR 128 median 0.75, CBR 320 0.36; 128 → 320 Upscales 0.57). It adds nothing over the lattice hit.
- **Bianchi's calibration** (trim, re-encode, χ² of histograms) wasn't built. The direct lattice test needs no per-file reference: genuine files sit at 0.00–0.03 across encoders, bitrates and content. Calibration would add one encode per file.

## Candidate rule: MP3 containers, hit ≥ T with ≥ 100 eligible bands → Fake "Upscaled MP3"

| T | tuning FAILs caught (fast / deep) | genuine flagged (tuning + final) | library sources flagged |
|---|---|---|---|
| 0.08 | 35/42, 35/43 | 1 (Ferrier V4) | Isaak (already Fake) |
| **0.10** | **34/42, 34/43** | **0** | Isaak (already Fake) |
| 0.15 | 32/42, 32/43 | 0 | Isaak |
| 0.20 | 31/42, 31/43 | 0 | Isaak |

At T 0.10, per chain (fast): 128 → V0 **11/11**, V2 → V0 **20/21**, 128 → 256 1/1, 128 → 320 1/1, V2 → 320 1/2. The deep column is identical except that V2 → V0 is 20/22. The misses are:
- no data: Django V2 → 320, 96 → 192 and V2 → V0, R. Johnson V2 → V0, and the 12 s Skrillex 128 → 320;
- Skrillex 192 → 320 at 0.092;
- three library-source Upscales (misaligned grids).

`corpus_final/`'s 3 fake FAILs are all library-source Upscales (0/3).

**The CBR Band-Limited Master false hits** (`corpus_final/`, genuine) score Mertens CBR 256 0.015 (2,147 eligible), Iotunn CBR 320 0.016, Victoria 10 s CBR 320 0.018 and Victoria CBR 320 0.000 (25 eligible). They look like genuine files, but so do the library-source Upscales they resemble, which other rules catch today (0.014–0.026). Clearing them would be a Fake → Genuine flip on the absence of evidence, so they stay known misses.

**The sfb21-cliff 128 → V0 Upscales** that [Catch sfb21-cliff 128 → V0 Upscales with grid depth](../issues/16-sfb21-vbr-upscales.md) targets all score high: Garbarek 0.48, Vangelis 0.88, Palestrina 0.39, Amarok 0.45, Torrent 0.36, Einaudi 0.46, Winston 0.87, Stolzman 0.52. The closest genuine files there (Torrent V1, Django V1, Palestrina and Vangelis V2) score ≤ 0.031.

## Runtime

The prototype takes 2.4–3.1 s per file for 300 granules (pure-Python band loops). It isn't representative of a built version. The per-band ladder search vectorises (≈ 64 steps × 576 lines × 4 domains per granule). An estimated ~0.1–0.2 s for ~100 granules plus the stereo decode is not measured. The build must re-check the separation at its own granule count, because eligible bands scale with it.
