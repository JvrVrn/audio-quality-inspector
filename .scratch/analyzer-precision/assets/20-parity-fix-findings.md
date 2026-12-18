# Odd-subband parity fix in core/mp3_grid.py: gate and z before/after

Asset for [Fix the odd-subband parity in core/mp3_grid.py](../issues/20-fix-mp3-grid-parity.md). Measured 2026-12-18 on the desktop clone (Windows, 16 threads, 8 corpus workers). Baseline = HEAD `80d9973` run from a detached worktree on the same corpora; after = the fix. Per-file data: [20-parity-fix-corpora.csv](20-parity-fix-corpora.csv) (both corpora; category, grid z and offset per mode, before/after).

## The bug, pinned down

`_subbands` inverts odd subbands on odd frames *of the scanned stretch*. The encoder inverts the odd samples of odd subbands *within each granule*. The two agree only for granules that start on an odd frame of the stretch. On a quiet MP3 320 round trip, prepended with 0–567 samples of silence (step 9), the winning alias sign followed `(offset // 32) % 2` in stretch coordinates at every one of the 64 shifts, at every subband phase `offset % 32`. Wrong sign: the true offset still wins, but its count drops by ~9 % instead of ~12 %, giving z ≈ 6.6 instead of ≈ 24.9.

What matters is the offset *relative to the scanned stretch*, not to the track. `grid_contrast` picks stretches on a 0.25 s hop (11 025 samples at 44.1 kHz, not a multiple of 64), so whether a file scored well was close to a coin toss per stretch. Files at track offset 48 weren't safe either. That's why the first probe looked inconsistent: shift 16 (offset 64) was fine and shift 32 (offset 80) wasn't.

## The fix

`_hybrid(sub, starts, granule_parity=True)` negates the odd-subband MDCT outputs of granules whose start frame is even, before the alias butterflies. The MDCT is linear, so this is the same as flipping the inversion parity for that granule. Granules on odd frames are bit-identical to before. `_threshold` passes `granule_parity=False`, so the noise thresholds stay exactly as tuned: for white noise the sign is statistically irrelevant. `tests/proto_mp3_lattice.hybrid_at` drops its own correction, which would now be applied twice.

**Test:** `Mp3GridFeatureTests.test_grid_strength_does_not_depend_on_the_granule_phase`. A PyAV LAME 320 round trip, quantised to 16 bits and shifted by 0, 16, 32, 529 and 100 samples, must find offset (48 + shift) mod 576 with every z within 20 % of the largest. Before: z 24.9 / 24.9 / **6.7** / 24.7 / **6.6** (red). After: 24.9 / 24.9 / 24.9 / 24.7 / 24.5.

## Gate

| corpus | mode | ok before | ok after | ok → not ok | not ok → ok | category changes |
|---|---|---|---|---|---|---|
| `corpus/` (250 scored) | fast | 250 | 250 | 0 | 0 | 0 |
| `corpus/` | deep | 250 | 250 | 0 | 0 | 0 |
| `corpus_holdout/` (839 scored) | fast | 839 | 839 | 0 | 0 | 0 |
| `corpus_holdout/` | deep | 839 | 839 | 0 | 0 | 0 |

`test_analyzer_verdicts.py` passes 73/73 and `test_full_suite.py` 27/27.

No verdict moved, because every file the fix strengthens was already Fake through the grid or another rule. What changed is the margin.

## Margins, lossless containers (z before → after)

| corpus | mode | genuine max | AAC/Opus fakes max | MP3-source fakes: median | z ≥ 6 | z < 6 |
|---|---|---|---|---|---|---|
| `corpus/` | fast | 1.33 → 1.65 | 1.77 → 1.05 | 29.3 → 35.3 | 87 → 89 | 4 → 2 |
| `corpus/` | deep | 0.86 → 0.88 | 0.67 → 0.83 | 30.9 → 37.1 | 87 → 88 | 4 → 3 |
| holdout | fast | 1.90 → 1.79 | 1.70 → 1.19 | 27.4 → 35.1 | 265 → 266 | 3 → 2 |
| holdout | deep | 1.90 → 1.79 | 1.13 → 0.82 | 28.1 → 34.7 | 266 → 266 | 2 → 2 |

The genuine maximum stays far below 4, so the z ≥ 6 / 4–6 thresholds are not re-checked. No lossless fake loses more than 1 z.

**Biggest gains:** the stretches that happened to sit at even-frame phases.
- Einaudi, Vangelis and Stolzman 6 s from128: 31 / 32 / 22 → 78 / 78 / 66 (both modes).
- Torrent V2 → 24-bit: 17 → 60 (fast).
- Horowitz V2 → 24-bit: 18 → 43 (fast).
- Massive Attack from128: 30 → 68 (fast).
- Ferrier 128 → FLAC: 24 → 34 (fast).
- The real-MP3 excerpts at non-48 offsets gain 10–15: Isaak 256 CBR (offset 120) 17 → 31, Aurora 320 (153) 20 → 31, Hives 192 (167) 33 → 46, Eldorado 320 (388) 22 → 32, Billy Joel 320 no-header (347) 38 → 49 deep.

**Still below 6:**
- **Ferrier 320 → FLAC/WAV** (`corpus/`): z ≤ 1.0, at a different offset each time. Fake through other rules.
- **Garbarek 10 s from320** (holdout): 3.73 → 3.71 at offset 48. Suspicious, as before.
- **Amarok 320 → 96k/24 upsample** (holdout): 0.2–0.35. Resampling destroys the grid. Fake through other rules.

## Ferrier 256 → WAV (for the hole-free 19.4–19.8 kHz cliff ticket)

| mode | z before | z after | offset before → after |
|---|---|---|---|
| fast | 5.50 | **6.63** | 48 → 48 |
| deep | 0.66 | **5.44** | 396 → 48 |

The deep scan used to miss the grid entirely and lock onto a wrong offset. Now both modes find offset 48. Fast mode alone (z ≥ 6) would hold Ferrier at Fake. In deep mode 5.44 falls in the 4–6 band, which only turns Genuine into Suspicious, so it would not hold Ferrier at Fake if that ticket's rule made such cliffs Suspicious.

## MP3 containers (grid drop, for the sfb21-cliff Upscale ticket)

`run_corpus --features` also records the grid for MP3 containers, and those numbers moved too.
- **Holdout 128 → V0 Upscales:** drop rises by 0.00–0.14. Examples: Winston 0.45 → 0.59 fast, Einaudi 0.33 → 0.42, Torrent 0.35 → 0.43.
- **Genuine MP3s:** median drop rises 0.22 → 0.265 (fast) and 0.228 → 0.262 (deep). Torrent V2 goes 0.24 → 0.33 and Vangelis V2 0.31 → 0.37 (fast).

The 0.33 drop limit in [Catch sfb21-cliff 128 → V0 Upscales with grid depth](../issues/16-sfb21-vbr-upscales.md) was picked on the old numbers, so it needs re-picking if that rule is ever built.

## Runtime

The `grid_contrast` call alone, fast-mode windows of 24 holdout FLACs, 3 repetitions, two alternating runs: median 0.145 / 0.135 s before and 0.156 / 0.138 s after, about +0.003–0.01 s per lossless track. That is the extra multiply on half the odd-subband array. It is well inside the 0.3 s budget.
