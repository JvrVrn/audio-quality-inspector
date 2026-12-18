# Hole-free 19.4–19.8 kHz cliffs: before/after

Ticket: [Decide the verdict for hole-free 19.4–19.8 kHz cliffs](../issues/15-band-limited-suspicious.md). Measured 2026-12-18 on the desktop clone, after the parity fix.

## The rule as decided

A lossless file with a brickwall **Cutoff** at **19.6–19.8 kHz** becomes **Suspicious** ("Band-Limited Master or ~256-320k Transcode?") instead of Fake when all of these hold:
- the smooth-lowpass veto's hole conditions pass (coverage ≥ 0.1, `hf_holes_upper` < 1.3, `ratio_upper` < 1.45);
- the slope is under 60 dB/kHz;
- the MP3 grid is z < 4. A faint grid (z ≥ 4) turns it back to **Fake**, and a strong one (z ≥ 6) is Fake anyway.

**Genuine** stays ruled out, because neither tuning corpus holds a master in range. When [Build the AAC-grid rule into core/](../issues/18-build-aac-grid-rule.md) lands, an AAC grid of z ≥ 4 joins the last condition.

## Masters (whole tracks from the share, read-only, plus the `corpus_final` track)

| master | Cutoff f / d kHz | slope f / d | hf bound / ratio bound (fast) | grid z | before f / d | after f / d |
|---|---|---|---|---|---|---|
| Victoria *Ave Maria* | 19.76 / 19.75 | 39 / 30 | 0.75 / 1.07 | 0.40 | Fake / Fake | Suspicious / Suspicious |
| Victoria *O magnum mysterium* | 19.79 / 19.78 | 39 / 38 | 0.93 / 1.10 | 0.27 | Fake / Fake | Suspicious / Suspicious |
| Victoria (`corpus_final`, report-only) | 19.70 / 19.70 | 37 / 36 | 1.01 / 0.93 | 0.35 | Fake / Fake | Suspicious / Suspicious |
| Thank You Scientist *Soul Diver* | 20.23 / 20.17 | 33 / 30 | 0.79 / 1.15 | 0.14 | Genuine / Genuine | unchanged |

- **60 s slices from 35 %** give the same picture: Victoria Fake → Suspicious, and deep *O magnum* (19.82 kHz) stays Genuine through the veto.
- **Soul Diver doesn't reproduce at 19.46 kHz.** A time-based slice reads 20.11 kHz, so the earlier scan's 19.46 reading came from its byte slice. The confirmed in-range masters sit at 19.70–19.83 kHz.

## Transcodes on the tuning corpora (brickwall 19.25–19.85 kHz, lossless containers)

All of them are Fake before and after. Only two have hole bounds that pass every hole gate, and both are LAME 256 at 44.1 kHz, below the 19.6 kHz start:

| Transcode | Cutoff | slope | hf bound / ratio bound | grid z | what holds it |
|---|---|---|---|---|---|
| Ferrier 256 → WAV, deep | 19.39 | 38 | 0.81 / 0.84 | 5.44 | range (and the z < 4 condition) |
| Ferrier 256 → WAV, fast | 19.39 | 39 | 0.84 / 1.72 | 6.63 | range, ratio, grid |
| R. Johnson 256 → WAV, deep | 19.35 | 28 | 1.04 / 1.41 | 19.4 | range, grid |

Every transcode at 19.6–19.8 kHz has an hf bound of 1.78 or more:
- Hazbin and Muse 48 kHz 256;
- Garbarek/Hilliard 320 (1.78 / 1.93);
- Thank You Scientist 320 (2.72);
- Coltrane V0 (2.86);
- the real AAC → FLAC Zappa *Nero* (2.64, grid z 0.36).

The full listing is in the replay script output, `run_corpus.py --features` on today's `results.csv`.

## Library

In the 2,555-track scan from [Collect genuine masters with a 19.4–19.8 kHz low-pass](../issues/08-band-limited-masters.md), only seven tracks were Fake with a brickwall at 19.6–19.8 kHz:
- **Victoria:** the two in-range tracks, now Suspicious.
- **Library MP3 transcodes:** two Shadowfax tracks, *Lady Madonna* and two Tigran Hamasyan tracks. Their holes are 3.3–5.1 % with a ratio of 3.7–6.9, so they stay Fake.

## Gate

The baseline is the `results.csv` from the parity-fix commit, on the same machine.
- **`corpus/`:** 250/250 in both modes.
- **Holdout:** 839 ok / 1 partial / 70 FAIL of 910 in both modes.
- **No file changed** category, verdict text or score in either corpus.
- **Tests:** `test_analyzer_verdicts.py` passes 81/81 (8 new in `BandLimitedCliffTests`), and `test_full_suite.py` passes 27/27.

**Runtime:** the hole measurement (~0.3 s) now also runs on lossless tracks with a brickwall at 19.6–19.8 kHz, which were Fake straight away before. Other tracks don't pay anything.

## Parked

**Cutoff stability across windows** (a master's low-pass drifts about 0.7 kHz with content, LAME's doesn't) isn't a condition. It wouldn't protect anything on today's data, it could hold Victoria (19.70–19.79 kHz on every window) at Fake, and it can't earn Genuine without in-range masters on the tuning corpora. It goes to the calibration fog.
