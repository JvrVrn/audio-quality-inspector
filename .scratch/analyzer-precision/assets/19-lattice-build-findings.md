# Build the MP3 lattice rule into core/: findings (ticket 19)

Built in `core/mp3_lattice.py`, wired into `evaluate_track` for MP3 containers. Per-file before/after: [19-lattice-build-corpora.csv](19-lattice-build-corpora.csv). Granule sweep: `tests/proto_lattice_granules.py` (throwaway).

## What was built

- **Scan (`lattice_scan`)**: the prototype's statistic, vectorised. Each band's ladder search first keeps only the steps that fit its 3 largest values, and the coarser-lattice search first keeps only the steps that fit its peak. Both are exact pre-filters, so the result is the prototype's. Ported values match the prototype on corpus MP3s (for example Cream CBR 128 0.012 → 0.016, Swift 192 → 320 0.40 → 0.38, with different granule picks).
- **Filterbank**: `mp3_grid.granule_coefficients` computes only the subband frames the chosen granules need. Their layout keeps each granule's real start-frame parity, so `_hybrid`'s inversion parity is right. A mutation that drops the parity makes the phase test fail (hit 0).
- **Granules**: 150 in fast mode, 300 in deep, spread evenly over the decoder's stereo windows, skipping 2 granules at each window start.
- **Grid offset**: in the decoder's pts-based window positions, every MP3 of the tuning corpora (LAME, FhG, Blade, OMT, iTunes, untagged) sits at offset **1** (the prototype's 48, counted from the first output sample, plus the 529-sample delay). The scan tries offset 1 first and keeps it when ≥ 2 granules fit. At a wrong offset no granule fits (59 files × 7 wrong offsets: 0 every time). Otherwise a 0.1 s single-window Grid Contrast search finds the offset; on 40 corpus MP3s the 0.1 s search agrees with the full one. This replaced a full Grid Contrast that cost more than the scan itself.
- **Verdict**: MP3 containers whose verdict isn't already Fake. With ≥ 100 eligible bands and hit ≥ 0.10 the file is Fake "Upscaled MP3 (re-encoded from a coarser MP3)", confidence 0.92. A low hit, too few bands or no data changes nothing. Lossless and non-MP3 lossy containers aren't scanned.
- **Records**: `AnalysisResult.lattice_hit` / `lattice_eligible`, and `run_corpus.py --features` columns `lattice_hit`, `lattice_eligible`, `lattice_granules` on `.mp3` files.
- **Tests**:
  - 8 feature tests on real PyAV LAME round trips:
    - V2 → V0 and 128 → V0 are flagged;
    - genuine CBR 320 and V2 are not;
    - the lattice is recovered at shifts of 0, 16, 32, 100 and 529;
    - an Upscale cut from an excerpt stays a known miss;
    - silence gives no eligible bands, a short genuine excerpt isn't flagged, and 22.05 kHz isn't scanned.
  - 8 verdict tests: Fake at and above the limits; genuine stays genuine; too few bands change nothing; a low hit never clears; an existing Fake keeps its text and skips the scan; only MP3 containers are scanned; the decode keeps stereo windows.

## Separation at the built granule counts

Sweep over every MP3 of `corpus/`, `corpus_holdout/`, `corpus_final/` (report only) and the rebuilt V1–V5 ladder, both modes:

| granules | genuine max hit (≥ 100 eligible), fast / deep | genuine or unverified flagged | tuning fakes flagged (fast / deep) | today's MP3 FAILs caught (fast / deep) |
|---|---|---|---|---|
| 100 | 0.041 / 0.051 | Isaak (already Fake) | 196 / 198 of 285 | 34/42, 34/43 |
| **150** | **0.042** / 0.042 | Isaak | 205 / 208 | **35/42**, 34/43 |
| 200 | 0.041 / 0.066 | Isaak | 211 / 215 | 34/42, 35/43 |
| **300** | 0.035 / **0.038** | Isaak | 218 / 222 | 35/42, **36/43** |

The 100-band floor and the 0.10 limit stand: the genuine maximum stays below 0.07 at every count. `corpus_final/` (report only): genuine max 0.025 (fast) / 0.036 (deep), 87 of 107 fakes flagged. The closest genuine files on the sfb21 cliff: Torrent V1 0.018 / 0.011, Django V1 no data (37–52 eligible), Vangelis V2 0.011, Palestrina V2 0.013.

## Acceptance gate (this machine, `results.csv` of HEAD saved before the run)

| corpus | mode | HEAD | new | gained | ok → not ok |
|---|---|---|---|---|---|
| `corpus/` | fast | 250 | 250 | 0 | 0 |
| `corpus/` | deep | 250 | 250 | 0 | 0 |
| `corpus_holdout/` | fast | 862 | **897** | +35 | **0** |
| `corpus_holdout/` | deep | 862 | **898** | +36 | **0** |

- No verdict changes other than the gains, in either corpus or mode.
- Gains:
  - 128 → V0: 10 of 11 failing files in fast and all 11 in deep. R. Johnson has 69 eligible bands in fast and 152 at deep's 300 granules.
  - V2 → V0: 20 in both modes. The remaining failures are Django and R. Johnson, with 0 eligible bands.
  - Skrillex 128 → 320, 12 s 128 → 320, 192 → 320, V2 → 320 and 128 → 256.
- Still FAIL: historic Django and R. Johnson Upscales (0 eligible bands, or 69 eligible in fast); the three library-source Upscales (Blade 192, LAME 3.91 224, LAME VBR → 256/320; misaligned grids, hits 0.017–0.020); and the non-MP3 misses from before.
- **The 8 sfb21-cliff 128 → V0 Upscales** of [Catch sfb21-cliff 128 → V0 Upscales with grid depth](../issues/16-sfb21-vbr-upscales.md) are all caught, in both modes:

  | file | fast hit (eligible) | deep hit (eligible) |
  |---|---|---|
  | Garbarek | 0.50 (1466) | 0.45 (2962) |
  | Vangelis | 0.88 (2954) | 0.90 (6038) |
  | Palestrina | 0.37 (2972) | 0.41 (5804) |
  | Amarok | 0.39 (2710) | 0.43 (5233) |
  | Torrent | 0.37 (1007) | 0.39 (2082) |
  | Einaudi | 0.34 (1214) | 0.41 (2131) |
  | Winston | 0.84 (2010) | 0.81 (3660) |
  | Stolzman | 0.54 (2162) | 0.52 (4957) |

## Runtime (desktop, single process, nothing else running)

Paired: the median of 3 interleaved runs of `evaluate_track` per file on the 38 full-length library MP3s in `corpus*/_sources`, each commit imported from a clean worktree (map start `fae6540`, HEAD = the claim commit, new = the working tree).

| mode | map start | HEAD | new | lattice added | map total (MP3 containers) |
|---|---|---|---|---|---|
| fast | 0.54 s | 0.55 s | 0.63 s | **+0.098 s** median (max +0.19) | **+0.10 s** median (max +0.24) |
| deep | 3.95 s | 3.93 s | 4.35 s | **+0.37 s, +9.2 %** median (max +0.55 s) | **+0.37 s, +9.4 %** |

No library-source verdict changed (Isaak CBR 256 scores 0.20 but was already Fake). Earlier map rules cost MP3 containers nothing, so these are also the map's totals for MP3 files. The lossless totals of [Bring deep mode back within the runtime budget](../issues/21-deep-runtime-budget.md) are unchanged: the lattice never runs on lossless containers.

## Environment note

This machine's corpora were the 2026-12-08 copies (holdout 733 entries, no `--formats` chains, no ladder). `corpus/`, `corpus_holdout/` and `corpus_final/` were restored from the home-server backup with the map's robocopy procedure (585 holdout files copied; `corpus/` and `corpus_final/` were already identical). The V1–V5 ladder was rebuilt with `proto_vbr_ladder.encode` (128 files). `corpus_sealed/` was not touched. HEAD scored 250 and 862/862 here, the same as the AAC-grid build.
