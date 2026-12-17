# Genuine masters with a 19.4–19.8 kHz low-pass: findings

Ticket: [Collect genuine masters with a 19.4–19.8 kHz low-pass](../issues/08-band-limited-masters.md). Measured 2026-12-17 with `core/` unchanged.

## How the share was searched

- **Script:** `tests/proto_band_limited_scan.py` (throwaway). For each track it reads the FLAC header plus a 6 MB byte slice from 35 % into the file over `ssh home-server` (read-only). It decodes that slice bit-exactly, keeps up to 60 s and saves it as FLAC. Then it records the fast/deep verdict, **Cutoff**, brickwall, slope and the deep-mode hole features (`run_corpus.features`).
- **Pass 1:** the middle track of every album folder that holds FLAC files (761 albums). Every track in any `corpus*/_sources/*.source.txt` is excluded, so the **Sealed Set** is too.
- **Pass 2:** every track of 112 albums: those whose pass-1 track had a **Cutoff** of 19.0–20.0 kHz, plus the early-music, ECM, Windham Hill and classical albums found by folder name. That is 1,794 more tracks.
- **Total:** 2,555 tracks, with no decode errors. Per-track table: [08-band-limited-scan.csv](08-band-limited-scan.csv).
- **Grid Contrast:** `tests/proto_mp3_grid.py` (3 × 0.25 s, k = 2, all bands, combined z) was run on every in-range hit, to check provenance. Genuine files in the tuning corpora score ≤ 1.86 and MP3 fakes ≥ 6.
- **Provenance:** the library has no rip logs (2 `.log` files in total), so no library file's provenance can be proved. "Genuine" below means no codec holes and no MP3 grid.

## What the share holds

Tracks whose deep or fast **Cutoff** is a brickwall at 19.35–19.85 kHz, grouped by album:

| album | tracks in range | hf holes | ratio | grid z | reading |
|---|---|---|---|---|---|
| Tomás Luis de Victoria, *Cantica Beatae Virginis* (Hespèrion XX, Alia Vox) | 2 of 10 (+ the `corpus_final` track) | 0.69–0.86 | 0.98–0.99 | 0.43–0.45 | **genuine master** |
| Thank You Scientist, *Plague Accommodations* | 1 of 4 | 0.68 | 0.96 | 0.32 | **genuine master** |
| Belle and Sebastian, *The BBC Sessions* | 1 of 26 | 2.16 (not measurable) | 0.89 | — | lossy broadcast source: 16 of 26 tracks cut at 15.6–15.96 kHz |
| Evanescence, *Fallen* | 4 of 11 | 3.1–4.1 | 1.7–4.7 | 72 | library MP3 transcode |
| Mari Boine, *Eallin* | 6 of 9 | 2.5–5.5 | 3.6–6.9 | 24 | library MP3 transcode |
| The Beatles, *1* | 5 of 27 | 3.4–4.6 | 1.6–5.4 | 42–47 | library MP3 transcode |
| Shadowfax, *Pure Shadowfax* | 2 of 14 | 3.3–3.7 | 3.7–4.7 | 12–15 | library MP3 transcode |
| Tigran Hamasyan, *Shadow Theater* | 2 of 12 | 4.2–5.1 | 6.1–6.9 | — | library MP3 transcode |

**Two genuine albums, three tracks.** The ticket's 5–10 masters don't exist in the share. Early-90s CDs, Harmonia Mundi/Alia Vox early music and ECM almost all measure either a natural roll-off (no brickwall) or a gentle cliff at **20.3–20.8 kHz** (George Winston, Bill Douglas, Monteverdi, Clemencic, Harnoncourt, the ECM Burton/Corea and Garbarek albums). That is the existing early-digital rule's territory, not 19.4–19.8.

**A gentle master low-pass doesn't sit at one frequency.** Its measured **Cutoff** moves with the content:
- Thank You Scientist *Soul Diver*: 19.46 kHz on the 35 % slice, 20.11–20.14 on the builder's 50 s excerpt (30 %), 20.17–20.23 on the full track, 19.35 (no brickwall) on the 8 s excerpt. Sibling tracks sit at 20.12–20.23.
- Victoria: 19.70–19.83 on three tracks, 20.78 on *Gaude, Maria Virgo*. The quiet tracks roll off at 10–17 kHz.

LAME's lowpass is fixed per bitrate and sample rate.

## Per master (lossless container)

| master | file / window | Cutoff f / d kHz | brickwall | slope f / d | hf holes | ratio | measurable | grid z | verdict f / d |
|---|---|---|---|---|---|---|---|---|---|
| Victoria, *Ave Maria* | share, 60 s from 35 % | 19.77 / 19.77 | yes | 33 / 35 | 0.69 | 0.99 | yes | 0.45 | Fake / Fake |
| Victoria, *O magnum mysterium* | share, 60 s from 35 % | 19.78 / 19.83 | yes | 37 / 41 | 0.86 | 0.98 | yes | 0.43 | Fake / Genuine (veto) |
| Victoria (`corpus_final`, report-only) | `genuine_lossless/choral_victoria.flac` | 19.70 / 19.70 | yes | 37 / 36 | 0.91 | 0.83 / 0.90 | yes | — | Fake / Fake |
| Thank You Scientist, *Soul Diver* | share, 60 s from 35 % | 19.49 / 19.46 | yes | 30 / 26 | 0.68 | 0.96 | yes | 0.32 | Fake / Fake |
| Thank You Scientist, *Soul Diver* | `corpus_holdout` excerpt (new) | 20.11 / 20.14 | yes | 26 / 26 | 0.66 / 0.67 | 0.93 / 0.91 | yes | — | Genuine (veto) / Genuine (veto) |

## LAME 256 / 320 Transcodes in the same range (tuning corpora)

Every lossless-container file in `corpus/` and `corpus_holdout/` with a brickwall **Cutoff** of 19.3–19.86 kHz is a Transcode. The table lists them by which veto gate would keep each Fake if the veto (`measurable`, hf holes < 1.3, ratio < 1.45, slope < 60) started at 19.4 kHz.

| Transcode | Cutoff kHz | slope | hf holes | ratio | measurable | grid z | stopped by |
|---|---|---|---|---|---|---|---|
| Ferrier 256 → WAV (`corpus/`) | 19.39 | 38 | 0.74–0.75 | 0.54–0.97 | **no** | **2.4** | measurable only |
| R. Johnson 256 → WAV | 19.35–19.36 | 27 | 0.97–0.98 | 1.04–1.21 | **no** | 21 | measurable only |
| Torrent 256 → WAV | 19.37–19.39 | 42 | 1.21 | 1.57–1.63 | no | 15 | measurable, ratio |
| Django 256 → WAV | 19.34–19.35 | 25–26 | 1.31–1.37 | 1.33–1.53 | no | 22 | measurable (+ holes) |
| Morales 256 → WAV (`corpus/`) | 19.30–19.33 | 38–41 | 2.2–2.4 | 3.3 | no | 17 | all |
| Rammstein 256 → WAV | 19.43 | 74–77 | 1.18–1.28 | **1.65–1.83** | yes | 29 | ratio, slope |
| Garbarek/Hilliard 320 → FLAC/WAV | 19.82 | 65–67 | 1.51–1.62 | **1.52–1.74** | yes | 25 | holes, ratio, slope |
| Stolzman 256 → WAV | 19.32–19.33 | 43–44 | 1.63–1.70 | 2.2 | yes | 22 | holes, ratio |
| Bach *Occulta* 256 → WAV | 19.37–19.39 | 57–58 | 1.76–1.87 | 1.8 | yes | 22 | holes, ratio |
| Thank You Scientist 320 → FLAC/WAV (new) | 19.71–19.86 | 63–67 | 2.42–2.48 | 3.2–3.5 | yes | — | all |
| every other 256 chain, Coltrane V0, library MP3/AAC → FLAC | 19.32–19.68 | 25–117 | ≥ 1.42 | ≥ 2.1 | mostly | — | holes, ratio |

- **LAME's lowpass:** 256 kbps lands at 19.25–19.50 kHz at 44.1 kHz and 19.62–19.70 at 48 kHz. 320 kbps lands at 19.60–19.86 on some sources and 20.0–20.2 on most.
- **Overlap:** both ranges overlap the genuine 19.46–19.83 kHz masters completely.

## Does a veto edge separate them?

- **On Cutoff alone: no.** Every genuine master in range sits inside the LAME 256/320 lowpass range.
- **With the veto's gates moved down to 19.4 kHz:** on today's tuning corpora every Transcode stays Fake, and the genuine Victoria and Thank You Scientist windows pass.
- **The margins are thin.**
  - **The measurable gate carries it.** Ferrier 256 → WAV matches Victoria on every feature: holes 0.75, ratio 0.97, slope 38, grid z 2.4. Only its unmeasurable band (quiet historic material) keeps it Fake. R. Johnson 256 is the same apart from its grid. Replacing that gate ([Replace the measurable-band gate with a confidence bound](../issues/05-hole-confidence-gate.md)) could let both through.
  - **The ratio gate has little room.** Garbarek 320 sits at 1.52 against the 1.45 gate.
  - **The genuine side is two albums, three tracks.** One album is the report-only `corpus_final` album that raised the question. `corpus/` has no genuine master in range at all. The new holdout master's excerpt lands at 20.11 kHz, outside the range.
- **Conclusion:** a 19.4 kHz edge isn't supported. Under the map's strictness rule, Fake → Genuine needs proof on both tuning corpora, and neither corpus holds a single genuine master in range. What remains open is whether a hole-free, grid-free 19.4–19.8 kHz cliff should become **Suspicious** instead of Fake, once the grid rule exists. A candidate feature for that question, not yet measured: Cutoff stability across windows. A master's low-pass wanders by about 0.7 kHz with content; a LAME lowpass doesn't.

## Side findings for other tickets

- **Steep genuine-looking cliffs in 20.3–20.75 kHz (for [Tell Opus transcodes from band-limited masters](../issues/11-opus-vs-band-limited.md)).** Eight library CDs are Fake today only because their slope is ≥ 60 dB/kHz. They have no holes (0.65–0.87 %, ratio 0.83–1.14, measurable) and no grid (z 0.23–0.35): Springsteen *The River* (20.27, slope 76), Herbie Hancock *Round Midnight* (20.36, 89), *The Best of James Bond* (20.36, 86), Cosecha del 55 (20.50, 64), Zappa *Waka-Jawaka* (20.66, 63), Linda Ronstadt *Canciones de mi padre* (20.70, 66), Neil Diamond *Hot August Night* (20.55, 66) and Radio Futura live (20.74, 67). The slope ≥ 60 gate that catches Opus also catches these.
- **Unmeasurable gentle cliffs at 20.3–20.7 kHz.** These are Suspicious today through the early-digital rule, and all have grid z < 1.4. Examples are whole albums by George Winston, Bill Douglas, Monteverdi, Clemencic, Harnoncourt, Stolzman, Burton/Corea (ECM) and Garbarek (ECM).
- **Library transcodes confirmed by the grid** (z 6–72): Evanescence *Fallen*, Mari Boine *Eallin*, The Beatles *1*, Shadowfax *Pure Shadowfax*, Avril Lavigne *B-Sides*.
