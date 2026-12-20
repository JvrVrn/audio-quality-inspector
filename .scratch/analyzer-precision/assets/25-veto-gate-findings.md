# Findings: the smooth-lowpass veto without its slope gate

Ticket: [Can the veto drop its slope gate now that the grid and edge rules exist?](../issues/25-veto-slope-gate.md). Run on 2026-12-20 on the macOS laptop at `01466f8`, which has the same `core/` as `087a8ce`.

## Method

`tests/proto_veto_slope_gate.py` wraps `_is_smooth_mastering_lowpass` and evaluates every file as today.

- **Decisive call:** a call where the gate alone made the veto False, meaning the hole bounds are clean and the slope is 60 or more.
- **Re-run:** only files with a decisive call can change, so only they are evaluated again without the gate (`no_gate`).
- **Zone:** taken from the Cutoff: 19.6–19.8 kHz (band-limited Suspicious), 19.8–20.85 kHz (the veto zone), or above 20.85 kHz (high-bitrate Transcodes).
- **Coverage:** fast escalation runs through the same function, so it is covered too. MP3 containers are skipped, because the veto is only called in the lossless branch.

Raw rows:

- [25-veto-gate-corpora.csv](25-veto-gate-corpora.csv): every lossless-container file in `corpus/` and `corpus_holdout/`, both modes, 1,390 file-modes.
- [25-veto-gate-library.csv](25-veto-gate-library.csv) with [its picks](25-veto-gate-library-picks.txt): 13 whole albums and 150 random lossless tracks (seed 25, from the 11,443 at depth ≤ 3 on the share), both modes, with the album step run in each variant.

## Tuning corpora: nothing is lost

| corpus | mode | file-modes | ok today | ok without gate | gate decisive |
|---|---|---|---|---|---|
| `corpus/` | fast | 138 | 129 | 129 | 3 |
| `corpus/` | deep | 138 | 129 | 129 | 3 |
| `corpus_holdout/` | fast | 557 | 524 | 524 | 22 |
| `corpus_holdout/` | deep | 557 | 524 | 524 | 26 |

- **Every decisive file-mode is a Fake that stays Fake.** Only the explanation changes:
  - 25 MP3 Transcodes go to the MP3 grid (z 24–48), and a few of them to the codec edge.
  - 29 Opus Transcodes go to the codec edge.
- **Zones:** 53 sit in 19.8–20.85 kHz. One is above 20.85 (Garbarek V0 → FLAC, fast, grid z 48). None is in 19.6–19.8.
- **No genuine file anywhere hits the gate.**

### Margins of the rules that take over

- **MP3 grid:** z ≥ 24 on every MP3 Transcode the gate was holding. The threshold is 6.
- **Codec edge (Opus):** the edges sit at 20.062–20.112 kHz. The Fake window is 20.02–20.12 kHz, so the upper margin is about 8 Hz, roughly 1.5 bins. Across all 136 Opus file-modes in the holdout the edge spans 20.026–20.112. The position is set by the codec (Opus's coded band ends at 20 kHz), not by the content. Drop is ≥ 21 dB (gate 9) and block IQR ≤ 32 Hz (gate 60), so neither is close.

### Where the gate is the only defence

- **Synthetic stationary noise** (`test_full_suite.py`, `test_mp3_to_flac_transcode_detection_and_album_consistency`). The LAME 320 → **24-bit** FLAC case turns Genuine without the gate.
  - Both grids miss it: MP3 z 1.87, AAC z 1.13. The MP3 grid doesn't see 320k stationary noise; the 16-bit copy has z 1.41.
  - Its codec edge is at 20.177 kHz, past the window. The 16-bit copy's edge is at 20.117 kHz and is caught, so only the 24-bit file fails.
  - This is the case the veto's docstring warns about.
- **The gate's own verdict tests:** two of them (`test_steep_320_cliff_without_holes_stays_fake`, `BandLimitedCliffTests.test_steep_cliff_stays_fake`) feed made-up features to the gate itself. They would be rewritten, not lost.
- **Resampled MP3 Transcodes:** the corpora hold one, `hires96k24_amarok_from320_up96k_24bit.flac` (320 → 96 kHz → 24-bit).
  - Resampling destroys the grid: z 0.19 fast, 0.24 deep.
  - Its edge is at 20.086 fast but 20.145 deep, outside the window.
  - Only its holes (upper bound 3.1 %, ratio 4.1–4.6) keep it Fake, so the gate isn't decisive for it.
  - A hole-free file of this kind, such as loud, dense material, would rest on the gate alone. No tuning corpus holds one.

## Library: whole albums become consistent

Every library change is Fake → Genuine "Band-Limited Master" (confidence 0.75), all in the 19.8–20.85 kHz zone.

- **Range:** Cutoff 20.22–20.76 kHz, slope 60.1–102.1, MP3 grid z ≤ 0.48, AAC grid z ≤ 0.79.
- **Other zones:** no library file hits the gate in 19.6–19.8 kHz or above 20.85 kHz.

Album-by-album counts (fast; deep within one track), after the album step:

| album | tracks | today G / F | without gate G / F |
|---|---|---|---|
| Springsteen *The River* | 20 | 4 / 16 | 20 / 0 |
| Hancock *Round Midnight* | 11 | 0 / 11 | 7 / 4 |
| *The Best of James Bond* | 19 | 17 / 2 | 18 / 1 |
| Cosecha del 55 Vol. 3 | 32 | 28 / 2 (+2 S) | 29 / 1 (+2 S) |
| Zappa *Waka-Jawaka* | 9 | 1 / 8 | 9 / 0 |
| Ronstadt *Canciones de mi padre* | 13 | 3 / 10 | 13 / 0 |
| Neil Diamond *Hot August Night* | 16 | 0 / 16 | 15 / 1 |
| Radio Futura live | 11 | 7 / 4 | 11 / 0 |
| Tracy Chapman *Crossroads* | 10 | 7 / 3 | 10 / 0 |
| The Clash maxi-single | 12 | 11 / 1 | 12 / 0 |
| King Crimson *Discipline*, Grappelli & Menuhin | 7, 17 | all G | unchanged |
| Shadowfax *Pure Shadowfax* (grid-confirmed Transcode) | 14 | 0 / 14 | 0 / 14 |

- **Mixed albums today:** the gate splits single albums track by track on slope alone, for example *The River* at 4 Genuine and 16 Fake. Without it each album reads one way.
- **Tracks that stay Fake:** Hancock, Bond, Cosecha and Diamond keep some, through the other 320k rules at slopes 28–58. That is outside this ticket.
- **Random sample:** 1 of 150 random lossless tracks changes in fast mode and 3 of 150 in deep (about 1–2 %): Silencers *Electric Storm*, Cosecha Vol. 2 *Dock of the Bay*, *Les pêcheurs de perles*. All change Fake → Genuine, and no other random track moves.

## Scope

- **19.6–19.8 kHz (band-limited Suspicious):** no decisive call in the corpora or the library, so there is no evidence either way. LAME 320 lands at 19.60–19.86 kHz on some sources ([08 findings](08-band-limited-findings.md)).
- **Above 20.85 kHz:** one corpus hit (a V0 Transcode the grid catches at z 48) and no library hit, so there is no gain to show.
- **Conclusion:** the gate can only be argued away in 19.8–20.85 kHz.
