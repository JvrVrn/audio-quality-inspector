# VBR Upscales: findings

Asset for [Catch MP3 → V0 Upscales](../issues/10-vbr-upscales.md). Measured 2026-12-17 on `corpus/` and `corpus_holdout/`, plus a new **V-level ladder**: the 50 s excerpt of all 32 lossless sources, encoded at LAME V1, V3, V4 and V5. The corpora hold only V0 and V2, so the ladder supplies the bitrate and **Cutoff** ranges of the other levels. The ladder is a side set: it has no manifest and isn't a tuning corpus.

- **Scripts (throwaway):**
  - `tests/proto_vbr_upscales.py` joins `results.csv`, `grid_results.csv` and the MP3 header into `<corpus>/vbr_upscale_features.csv`;
  - `tests/proto_vbr_ladder.py` writes and scores the ladder in `tests/test_samples/_proto_vbr_ladder/`;
  - `tests/proto_vbr_upscales_report.py` simulates the candidate rules and prints the tables below.
- **Grid depth (`drop`)** comes from `tests/proto_mp3_grid.py`: 3 × 1 s, k = 2, the container's own **Grid**. The ladder and the Thank You Scientist chains were scanned for this ticket.
- **Holes** = the 12–16 kHz codec-hole rate (`ref_holes`, %) that `_hf_hole_stats` already computes.

## What each VBR level looks like (fast mode)

| group | n | nominal kbps | sfb21 cliffs (15.9–16.2) | other brickwall cliffs (kHz) | 12–16 kHz holes max | grid drop |
|---|---|---|---|---|---|---|
| genuine V0 | 32 | 145–317 | 13 | 19.41–20.68 | 1.84 | 0.03–0.34 |
| genuine V1 (ladder) | 32 | 128–267 | 11 | 19.18–19.78 | 3.95 | 0.07–0.31 |
| genuine V2 | 32 | 110–215 | 9 | 10.4–18.86 | 3.42 | 0.14–0.44 |
| genuine V3 (ladder) | 32 | 100–190 | 11 | 13.1–18.23 | 3.42 | 0.17–0.47 |
| genuine V4 (ladder) | 32 | 81–170 | 12 | 11.0–17.5 | 4.06 | 0.20–0.54 |
| genuine V5 (ladder) | 32 | 60–150 | 10 | 11.2–16.8 | 5.41 | 0.25–0.62 |
| **128 → V0** | 23 | 151–244 | 11 | **16.54–16.80** | 6.57 (min 2.32 on the 16.5–16.8 cliffs) | 0.35–0.58 |
| **V2 → V0** | 23 | 162–245 | 7 | 10.4–18.86 (16 of them 18.09–18.86) | 3.41 | 0.19–0.38 |

What this shows:
- **128 → V0 keeps the 128k / V5 lowpass (16.5–16.8 kHz) at a V0 bitrate.** A genuine V5 has the same **Cliff** but never goes above 150 kbps. No genuine VBR file at 170 kbps or more has a brickwall at 16.2–16.85 kHz.
- **The 12–16 kHz holes alone don't separate.** Genuine V1 reaches 3.95 (Django, 172 kbps) and 3.35 (Torrent, 186 kbps) on an sfb21 cliff, and those genuine files have shallow **Grids** (drop 0.22 and 0.17). Every sfb21 128 → V0 file has holes ≥ 3.47 *and* drop ≥ 0.38.
- **Below ~170 kbps, 128 → V0 can't be told from a genuine V4 or V5.** Those have holes ≥ 3 and drop ≥ 0.35 too. The three historic Upscales at 151–157 kbps (Piaf, Robert Johnson, Django) stay a known miss.
- **V2 → V0 keeps the V2 lowpass (18.1–18.9 kHz) at 221–245 kbps.** Genuine V2 and V3 with that **Cliff** reach at most 215 kbps (Cream V2), and genuine V1 cliffs start at 19.18 kHz. The margin is only 6 kbps, though. Grid depth doesn't separate V2 → V0 from V2 (0.19–0.38 against 0.14–0.44). The other 7 V2 → V0 files sit on sfb21 cliffs and look exactly like a genuine V0.

## Candidate rules (VBR/ABR MP3 containers only, brickwall required, same in both modes)

- **A, Fake.** **Cutoff** in (16.2, 16.85] kHz, nominal ≥ 170 kbps, 12–16 kHz holes ≥ 2.0 %. Uses only features `evaluate_track` already has, so it can go into `core/` now.
- **B, Fake.** sfb21 **Cutoff** (15.9–16.2 kHz), nominal ≥ 180 kbps, holes ≥ 3.0 %, grid drop ≥ 0.33. It needs the **Grid** scan in `core/` ([Build the MP3-grid rule into core/](../issues/12-build-mp3-grid-rule.md)) and a scan of MP3 containers. The scan would run only on files that pass the first three conditions. The drop was measured at 3 × 1 s and must be re-checked at the budget configuration.
- **D, Suspicious.** **Cutoff** 17.9–18.95 kHz at nominal ≥ 220 kbps: a V2/V3 lowpass at a V0 bitrate.

## Before / after (ok / partial / FAIL)

Fast mode. Deep mode is the same, except that V2 → V0 starts at 1 / 0 / 22 (Django's fast-mode pass doesn't repeat) and ends at 1 / 14 / 8.

| corpus | chain | n | before | A | A + B | A + B + D |
|---|---|---|---|---|---|---|
| holdout | mp3 128 → V0 | 23 | 1 / 0 / 22 | **12** / 0 / 11 | **20** / 0 / 3 | 20 / 0 / 3 |
| holdout | mp3 V2 → V0 | 23 | 2 / 0 / 21 | 2 / 0 / 21 | 2 / 0 / 21 | 2 / **14** / 7 |
| holdout | genuine V0 | 23 | 23 / 0 / 0 | unchanged | unchanged | unchanged |
| holdout | genuine V2 | 23 | 22 / 0 / 1 | unchanged | unchanged | unchanged |
| corpus | genuine V0 / V2 | 9 / 9 | all ok | unchanged | unchanged | unchanged |
| ladder | genuine V1 / V3 / V4 / V5 | 32 each | 32 / 32 / 31 / 32 ok | unchanged | unchanged | unchanged |
| library VBR (unverified) | 9 files | — | — | none fire | none fire | **FhG VBR Ringo (225 kbps, 18.57 kHz) → Suspicious** |

- **A catches** BADBADNOTGOOD, Massive Attack, Hedges, Muse, Coltrane, Krall, Rammstein, SOAD, Dua Lipa, Occulta and Thank You Scientist. Skrillex was already caught.
- **B adds** Garbarek, Vangelis, Palestrina, Amarok, Torrent, Einaudi, Winston and Stolzman.
- **Still missed:**
  - 128 → V0: Piaf, Robert Johnson and Django (151–157 kbps);
  - V2 → V0: the 7 sfb21 files (Garbarek, Vangelis, Palestrina, Piaf, Einaudi, Stolzman, Robert Johnson). Django and Torrent are caught today, in fast mode only for Django.

**Closest genuine files to each rule:**
- **A:** genuine V5 on the same cliff at ≤ 150 kbps (Cream V5 at 150 kbps, 16.71 kHz). Upscale holes are 2.27–5.76 against the 2.0 threshold.
- **B:** Torrent V1 at 186 kbps, holes 3.35, drop 0.17; and Django V1 at 172 kbps, holes 3.95, drop 0.22.
- **D:** Cream V2 at 215 kbps, 18.81 kHz, 5 kbps under the limit. No genuine V1 sits below 19.18 kHz.

Not covered: non-LAME VBR encoders beyond the 9 library files, and any VBR file at a 48 kHz sample rate other than Muse and Hazbin.
