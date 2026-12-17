# MP3-grid rule in core/: gate and runtime

Asset for [Build the MP3-grid rule into core/](../issues/12-build-mp3-grid-rule.md). Measured 2026-12-17 on the laptop clone (macOS, Apple A18 Pro, 8 GB RAM). The corpora were restored from the corpus backup. Per-file data: [12-grid-build-corpora.csv](12-grid-build-corpora.csv) (both corpora, before/after category and grid z, offset and drop per mode; MP3 containers included).

## What was built

- **`core/mp3_grid.py`:** `grid_contrast(windows, sample_rate) -> GridResult | None` (z, offset, drop, windows). It uses the prototype's exact layer III filterbank, k = 2, all bands, and min(L+R, M+S) per granule. The search runs on the loudest clip-free 0.25 s stretch of each window, the count curves are summed on absolute offsets, and z is robust against ±16 neighbours. It returns `None` (Inconclusive) when no window has a clip-free granule.
- **Speed-up, same numbers:**
  - Only the best-scoring stretch (energy × clip-free share) is searched at all 576 offsets. The other stretches are counted only within ±48 offsets of the offset it finds. That region holds every ±16 neighbour of the ±32 offsets that are scored.
  - Polyphase window and cosine modulation are folded into one float32 matmul.
  - Hybrid coefficients are laid out lines-major, so the alias butterflies work on contiguous slices.
  - On a synthetic 70 s MP3 256 → FLAC, z and offset are identical to a full search of every window: fast 25.0 at offset 48, deep 26.8 at offset 48.
- **`core/decoder.py`:** `decode_audio(..., stereo_out=list)` fills `StereoWindow(start, samples)` alongside the unchanged mono path, with the absolute start taken from the first frame's pts.
  - **Fast mode:** the three unfaded fast-mode windows, or the decoded span of a short track.
  - **Deep mode:** 8 windows of 10 s at 5–95 %, or the whole track under 45 s.
  - **Mono sources:** L = R.
- **`evaluate_track` (lossless containers only):**
  - z ≥ 6 → Fake "Transcoded from MP3" unless the verdict is already Fake (whose text is then kept);
  - 4 ≤ z < 6 turns Genuine into Suspicious "Faint MP3 Grid";
  - a missing or weak grid changes nothing.
  - MP3 and other lossy containers aren't scanned.
- **Records:**
  - `AnalysisResult.mp3_grid_z` / `mp3_grid_offset`.
  - `run_corpus.py --features` adds `grid_z`, `grid_offset`, `grid_drop` and `grid_windows` for every container.
- **Album consistency:** never clears a track with grid z ≥ 4.
- **Tests:**
  - 8 verdict tests in `Mp3GridVerdictTests`;
  - 6 feature tests in `Mp3GridFeatureTests`, using real PyAV round trips: a quiet MP3 320 → FLAC, a clipped loud MP3 320 → FLAC, a 70 s MP3 256 → FLAC with all 3 fast windows combined, a genuine full-band FLAC, an FFmpeg AAC 256 → FLAC (no grid), and digital silence.

## Gate

Baseline = HEAD before this change, run on the same machine (`results_baseline.csv` in each corpus folder).

| corpus | mode | ok before | ok after | ok → not ok | not ok → ok |
|---|---|---|---|---|---|
| `corpus/` (250 scored) | fast | 246 | **250** | 0 | 4 |
| `corpus/` | deep | 246 | **250** | 0 | 4 |
| `corpus_holdout/` (910 scored) | fast | 815 | **831** | 0 | 16 |
| `corpus_holdout/` | deep | 813 | **833** | 0 | 20 |

No verdict changed except the ones listed. No file got the "Faint MP3 Grid" Suspicious verdict. The holdout baseline's deep count (813) is one above the 812 recorded on the desktop after the Opus ticket, a platform difference that this change doesn't touch.

**Newly caught:**
- **`corpus/`, both modes:** Horowitz 128 / 192 / 320 → FLAC and 320 → WAV.
- **Holdout, fast:**
  - BADBADNOTGOOD V0 (z 32);
  - Hedges V0 and 12 s V0 (27 / 38);
  - Skrillex 12 s V0 (28);
  - Robert Johnson V0 and 12 s V0 (15 / 16);
  - Garbarek 6 s 128 (34);
  - Django 6 s 128 (45);
  - Amarok 12 s V0 (7.9);
  - Occulta 12 s V0 (7.4);
  - Goodman, Nick Cave and Albéniz library 320 → FLAC/WAV (11–31).
- **Holdout, deep only, in addition:** Django fromV2 24-bit (39), Piaf V0 (30), Torrent 192 (31), Einaudi from256 (15), Winston V0 (17).

## Margins (as built, both corpora)

| class | fast max / min z | deep max / min z |
|---|---|---|
| genuine lossless containers (147) | max **1.87** (Robert Johnson 8 s) | max 1.87 |
| AAC / Opus → lossless (128) | max **1.77** | max 1.13 |
| MP3-derived lossless fakes (359) | below 6: 6 files | below 6: 6 files |

MP3-derived fakes below z 6 (every one but Garbarek is already `ok` through other rules):
- Ferrier from320 FLAC/WAV: fast 1.2 / 1.3, deep 0.5 each;
- Ferrier fromV0: fast 2.4, deep 5.7;
- Ferrier from256 → WAV: fast 5.5, deep 0.7;
- Robert Johnson from320: fast 5.9, deep ≥ 6;
- Amarok 320 → 96 kHz 24-bit: 0.3, no grid, as expected;
- Garbarek 10 s 320: **3.75**, still `partial`.

The prototype's separation holds: genuine max 1.86 there, 1.87 here. On quiet historic material the fast and deep z can differ a lot (Ferrier from256 5.5 vs 0.7), because the stretch picker lands on different material.

## Fast/deep disagreements (holdout)

These went from 10 to 4, and none of the four is an MP3 → lossless transcode:
- Vangelis fromaac256 (AAC);
- Django V2 (genuine MP3);
- Django V2 → 320 and V2 → V0 (MP3 Upscales).

## Runtime (laptop, single process, nothing else running)

Paired, the median of 3 runs of `evaluate_track` per file on the 9 full-length library FLACs in `corpus/_sources`. HEAD came from a clean worktree.

| mode | median before | median after | median added | max added |
|---|---|---|---|---|
| fast | 0.24 s | 0.33 s | **+0.094 s** | +0.101 s |
| deep | 1.66 s | 1.93 s | **+0.30 s (+20 %)** | +0.45 s |

- **Fast:** well inside the +0.3 s budget.
- **Deep:** the median is inside +30 %. Relative cost is higher on short deep tracks: Morales +0.38 s on 0.69 s (+56 %), Ferrier +0.23 s on 0.68 s (+34 %). Their absolute cost is small.
  - This laptop runs deep mode ~3× faster than the desktop's 4.9 s median, so there the same +0.3 s is ≈ +6 %.
  - The baseline times for Swift, Zappa and Tango (3.3 / 3.1 / 2.8 s) were noisy outliers; their after-times are 1.9–2.3 s.
- **`run_worker_headless.py`** on all 19 `_sources` tracks (FLAC + MP3): 0 errors and identical verdicts. Per-track gap median 0.20 → 0.22 s fast and 1.44 → 1.37 s deep (noise); p95 0.30 → 0.38 s fast and 2.56 → 2.76 s deep.
- An early standalone timing of 0.21 s per fast scan was taken while a 5-worker corpus run loaded the machine, so it overstates the cost.
