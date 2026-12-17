# Opus transcodes against band-limited masters: findings

Ticket: [Tell Opus transcodes from band-limited masters](../issues/11-opus-vs-band-limited.md). Measured 2026-12-17 with `core/` unchanged.

## What was measured

- **Script:** `tests/proto_opus_edge.py` (throwaway). It decodes each file to mono and builds a fine Welch spectrum (8192-point Blackman-Harris, hop 4096, frames within 40 dB of the loudest; 5.4 Hz bins at 44.1 kHz, 5.9 Hz at 48 kHz). Then it measures:
  - **fine edge:** the frequency in 19.5–21.0 kHz with the largest level drop between [f − 200, f − 50] Hz and [f + 50, f + 200] Hz;
  - **drop:** that level difference, in dB;
  - **block edges:** the same edge on each ~3 s block whose drop is ≥ 10 dB, with their count, median and IQR.
- **Why it should work:** Opus (CELT, fullband) codes MDCT bands only up to 20.0 kHz (band edge 100 × 200 Hz) and zeroes everything above. Its cliff should therefore sit at one fixed frequency, be narrow at fine resolution, and not move with the content. A mastering low-pass is a filter whose measured edge moves with the music's level near it.
- **Data:**
  - both tuning corpora (377 files: all 68 Opus fakes, every genuine lossless-container file, every fake with a Cutoff of 19.3–20.85 kHz): [11-opus-edge-corpora.csv](11-opus-edge-corpora.csv);
  - the 2,555 library clips from [Collect genuine masters with a 19.4–19.8 kHz low-pass](../issues/08-band-limited-masters.md), plus all 10 full tracks of Robe's *Se nos lleva el aire* (copied read-only): [11-opus-edge-library.csv](11-opus-edge-library.csv).
- **Runtime:** ~40 s for the 377 corpus files on 8 workers. One 8192-point Welch pass over the fast-mode windows costs a few tens of ms per track.

## The other candidates from the ticket

- **48 kHz sample rate:** no use. The 44.1 kHz Opus chain has the same edge, and genuine 48 kHz masters exist.
- **Floor above the cliff:** no use here. Every corpus file is written with the same TPDF dither, so the floor sits at the dither level whatever the source. A real-world `opusdec` applies its own shaped dither, so a floor rule would only learn our builder.
- **PVQ/band-energy texture:** not tried. It would need the CELT MDCT grid (960-sample frames, pre-emphasis, low-overlap window) and doesn't survive the 44.1 kHz resample. That's a grid-scan-sized project, out of proportion while the edge already separates.

## Result: the Opus edge

| group | n | fine edge kHz | drop dB | block IQR Hz |
|---|---|---|---|---|
| Opus fakes, 48 kHz FLAC and 44.1 kHz WAV | 68 | **20.026–20.110** | **9.9–23.8** | 0–48 |
| genuine, both tuning corpora, fine edge 19.8–20.3 kHz | 29 | 19.82–20.26 | **≤ 6.1** (TYS 11.1 at 20.26) | — |
| MP3 ~224–320 → lossless, corpora (rule hits) | 40 | 20.02–20.12 | ≥ 9 | ≤ 60 |

The edge shape (median level relative to 18.5–19.5 kHz, in dB, at 100 Hz steps from 20.0 kHz):

| group | −200 | −100 | 0 | +100 | +200 | +300 | +500 | +800 |
|---|---|---|---|---|---|---|---|---|
| Opus 160, 48 kHz (5) | −2 | −2 | −6 | −17 | −25 | −29 | −38 | −40 |
| Opus 160 → 44.1 kHz (5) | −3 | −3 | −7 | −18 | −26 | −29 | −32 | −32 |
| MP3 320 → FLAC (6) | −0 | −1 | −5 | −16 | −26 | −27 | −27 | −27 |
| Robe, tracks 01–07 | −4 | −6 | −10 | −25 | −25 | −26 | −27 | −29 |
| Thank You Scientist (genuine) | −10 | −11 | −10 | −14 | −19 | −23 | −29 | −30 |

- **Not Opus-only.** LAME 320's lowpass puts the same steep edge at 20.0–20.1 kHz. The rule is really "a coded-band edge at 20.0 kHz", so it also catches the two Skrillex 320 → FLAC/WAV **Transcodes** that are Genuine today.
- **The genuine masters the veto exists for are gentle near 20 kHz.** Dua Lipa sits at 20.12 kHz with a 5.8 dB drop, and Thank You Scientist is steep (11 dB) but at 20.26.

## Candidate rule

On a lossless container whose **Cutoff** is a brickwall at 19.9–20.3 kHz:
- the fine edge is at **20.02–20.12 kHz**;
- the drop is **≥ 9 dB**;
- at least **3 blocks** have a ≥ 10 dB edge, with an IQR **≤ 60 Hz**.

Then the file is Fake "Transcoded from lossy (20 kHz codec edge: Opus / 320k)", whatever the smooth-lowpass veto says.

- **Opus fakes:** 68 of 68 hit. In fast mode 21 not-ok files become ok; in deep mode 26 do.
- **Other Transcodes:** 40 MP3 ~224–320 fakes hit. 38 are already Fake, and 2 are Genuine today (Skrillex 320 → FLAC/WAV).
- **Genuine files in both tuning corpora:** 0 hits.
- **Library (2,555 clips):** 4 hits, all Shadowfax *Pure Shadowfax*. These are already Fake, confirmed MP3 transcodes (grid z 12–15).

## The Robe problem

Robe, *Se nos lleva el aire* (2023, El Dromedario Records, MusicBrainz-tagged FLAC, 44.1/16):

| track | fine edge kHz | drop dB | block IQR Hz | verdict today (fast) |
|---|---|---|---|---|
| 01 El hombre pájaro | 20.010 | 20.5 | 43 | Genuine (Band-Limited Master), cut 20.04, slope 53 |
| 02 Viajando por el interior | 19.994 | 18.8 | 32 | same, slope 40 |
| 03 Nada que perder | 19.994 | 19.1 | 32 | same, slope 47 |
| 04 A la orilla del río | 20.010 | 21.9 | 32 | same, slope 54 |
| 05 El poder del arte | 20.004 | 20.3 | 38 | same, slope 51 |
| 06 Haz que tiemble el suelo | 19.999 | 19.7 | 32 | same, slope 45; MP3 grid z 0.2 |
| 07 Puntos suspensivos | 20.004 | 19.4 | 38 | same, slope 48 |
| 08 Ininteligible | — (19.88, drop 3.1) | — | — | Genuine Lossless, full band to 22.05 kHz |
| 09 Adiós, cielo azul… | 19.994 | 17.9 | 31 | same, slope 40 |
| 10 Esto no está pasando | 19.988 | 15.6 | 32 | same, slope 37 |

- **Same signature as Opus:** 9 of 10 tracks show a steep (16–22 dB), stable edge at 19.99–20.01 kHz. Only the frequency differs: 15–40 Hz below the lowest Opus edge (20.026). There is no MP3 grid, so it isn't a visible MP3 transcode.
- **Its shape fits no codec in the corpus:** it falls 25 dB within 100 Hz, then floors. Either it's a lossy rip (YouTube Music serves Opus ~160k; other 20 kHz codecs exist) or a 2023 master with a hard 20 kHz digital low-pass. Track 08 reaching 22.05 kHz fits a master low-passed per track, or a mixed-source album, equally well.
- **What it means for the rule:** the 20.02 kHz lower bound keeps all ten tracks Genuine, but only by 2–4 bins. A 20.00 bound would flag 4 of them. The rule can't tell this album from Opus. It can only sit on one side of it.

## Decided with the human (2026-12-17)

1. **Robe's source:** unknown / web rip, so it counts as evidence for neither side.
2. **Rule:** Fake for a steady edge at 20.02–20.12 kHz, and Suspicious for the same edge at 19.98–20.02 kHz. In the library only the Robe album falls in the Suspicious band.

## As built in `core/` (acceptance gate)

- **Code:** `_codec_edge` / `CodecEdge` in `core/analyzer.py`, a vectorised port of the prototype's measurement on the fast/deep decode. The rule runs on every lossless verdict that isn't already Fake, after the other overlays: edge in the band, drop ≥ 9 dB, ≥ 3 blocks with a ≥ 10 dB edge, block IQR ≤ 60 Hz. `run_corpus.py --features` now records `edge_khz`, `edge_drop_db`, `edge_blocks` and `edge_iqr_hz`.
- **Tests:** 6 verdict tests (`CodecEdgeTests`) and 2 feature tests: a real libopus 160k round trip must give a steady edge in the Fake band, and a gentle Butterworth low-pass at 19.5 kHz must not.
- **`corpus/`:** 246/250 in both modes, and no file changes verdict.
- **`corpus_holdout/`:**
  - fast: 792 → **815** ok (+23: 21 Opus fakes and the 2 Skrillex 320 transcodes);
  - deep: 784 → **812** ok (+28: 26 Opus and 2 Skrillex);
  - **no file gets worse** in either mode;
  - **Opus fakes:** 68/68 Fake in both modes.
- `test_full_suite.py` (27) and `test_analyzer_verdicts.py` (46) pass.
- **Library re-check** (the 2,555 clips and Robe's 10 full tracks, fast and deep, with `core/`): Robe *Se nos lleva el aire* moves 9 of 10 tracks to Suspicious, and track 08 stays Genuine. **No other library verdict changes** in either mode. Shadowfax is already Fake, so the rule never runs on it.
- **Runtime** (`run_worker_headless.py`, holdout `genuine_lossless/`, 50 files): fast median 0.28 → 0.31 s (p95 0.43 → 0.46); deep median 0.42 → 0.45 s. On a 549 s full track in deep mode the edge costs 0.33 s of 4.43 s (+8 %). Both are within the map's budget.

## Before/after from the prototype measurement (the gate above re-scores with `core/`)

### Opus fakes (corpus_holdout)

| file | fine edge kHz | drop dB | block IQR Hz | blocks | before f / d | after f / d |
|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_fromopus160.flac | 20.045 | 14.8 | 8.79 | 7 | Fake / Genuine | **Fake / Fake** |
| ambient_garbarek_hilliard_fromopus160_44k.wav | 20.026 | 14.1 | 32.3 | 7 | Genuine / Genuine | **Fake / Fake** |
| ambient_garbarek_hilliard_fromopus96.flac | 20.062 | 17.8 | 27.83 | 10 | Fake / Fake | Fake / Fake |
| ambient_vangelis_fromopus160.flac | 20.057 | 18.9 | 11.72 | 17 | Genuine / Genuine | **Fake / Fake** |
| ambient_vangelis_fromopus160_44k.wav | 20.053 | 18.2 | 10.77 | 17 | Genuine / Genuine | **Fake / Fake** |
| ambient_vangelis_fromopus96.flac | 20.062 | 21.8 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| cd24bit_badbadnotgood_fromopus160.flac | 20.086 | 21.1 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| cd24bit_badbadnotgood_fromopus160_44k.wav | 20.085 | 21.4 | 26.92 | 17 | Fake / Fake | Fake / Fake |
| cd24bit_badbadnotgood_fromopus96.flac | 20.080 | 21.1 | 23.44 | 17 | Fake / Genuine | **Fake / Fake** |
| choral_palestrina_fromopus160.flac | 20.057 | 20.0 | 5.86 | 17 | Genuine / Genuine | **Fake / Fake** |
| choral_palestrina_fromopus160_44k.wav | 20.053 | 19.4 | 10.77 | 17 | Fake / Genuine | **Fake / Fake** |
| choral_palestrina_fromopus96.flac | 20.057 | 20.0 | 17.58 | 17 | Genuine / Genuine | **Fake / Fake** |
| electronic_massiveattack_fromopus160.flac | 20.109 | 22.4 | 29.3 | 17 | Fake / Fake | Fake / Fake |
| electronic_massiveattack_fromopus160_44k.wav | 20.107 | 22.3 | 21.53 | 17 | Fake / Fake | Fake / Fake |
| electronic_massiveattack_fromopus96.flac | 20.098 | 21.3 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| electronic_skrillex_fromopus160.flac | 20.068 | 19.1 | 11.72 | 17 | Genuine / Genuine | **Fake / Fake** |
| electronic_skrillex_fromopus160_44k.wav | 20.069 | 18.1 | 21.53 | 17 | Genuine / Genuine | **Fake / Fake** |
| electronic_skrillex_fromopus96.flac | 20.057 | 18.3 | 11.72 | 17 | Genuine / Genuine | **Fake / Fake** |
| guitar_hedges_fromopus160.flac | 20.080 | 22.6 | 35.16 | 17 | Fake / Fake | Fake / Fake |
| guitar_hedges_fromopus160_44k.wav | 20.080 | 21.6 | 37.68 | 17 | Fake / Fake | Fake / Fake |
| guitar_hedges_fromopus96.flac | 20.068 | 22.7 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| hires48k24_muse_fromopus160.flac | 20.068 | 20.2 | 17.58 | 17 | Genuine / Genuine | **Fake / Fake** |
| hires48k24_muse_fromopus96.flac | 20.062 | 20.5 | 11.72 | 17 | Genuine / Genuine | **Fake / Fake** |
| hires96k24_amarok_fromopus160.flac | 20.062 | 22.6 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| hires96k24_amarok_fromopus160_44k.wav | 20.064 | 23.0 | 5.38 | 17 | Fake / Fake | Fake / Fake |
| hires96k24_amarok_fromopus96.flac | 20.068 | 22.7 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| historic_django_fromopus160.flac | 20.033 | 12.0 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| historic_django_fromopus160_44k.wav | 20.026 | 10.8 | 10.77 | 17 | Fake / Fake | Fake / Fake |
| historic_django_fromopus96.flac | 20.039 | 11.9 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| historic_piaf_fromopus160.flac | 20.074 | 21.7 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| historic_piaf_fromopus160_44k.wav | 20.069 | 21.9 | 5.38 | 17 | Fake / Fake | Fake / Fake |
| historic_piaf_fromopus96.flac | 20.068 | 21.5 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| historic_rjohnson_fromopus160.flac | 20.045 | 11.1 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| historic_rjohnson_fromopus160_44k.wav | 20.037 | 9.9 | 16.15 | 9 | Susp. / Susp. | **Fake / Fake** |
| historic_rjohnson_fromopus96.flac | 20.027 | 13.1 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| jazz_coltrane_fromopus160.flac | 20.104 | 20.8 | 23.44 | 17 | Fake / Fake | Fake / Fake |
| jazz_coltrane_fromopus160_44k.wav | 20.107 | 21.5 | 21.53 | 17 | Fake / Fake | Fake / Fake |
| jazz_coltrane_fromopus96.flac | 20.074 | 22.1 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| jazz_krall_fromopus160.flac | 20.092 | 21.0 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| jazz_krall_fromopus160_44k.wav | 20.090 | 21.3 | 26.92 | 17 | Fake / Fake | Fake / Fake |
| jazz_krall_fromopus96.flac | 20.074 | 21.6 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| metal_rammstein_fromopus160.flac | 20.074 | 21.1 | 11.72 | 17 | Genuine / Genuine | **Fake / Fake** |
| metal_rammstein_fromopus160_44k.wav | 20.069 | 20.9 | 16.15 | 17 | Genuine / Genuine | **Fake / Fake** |
| metal_rammstein_fromopus96.flac | 20.068 | 22.1 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| metal_soad_fromopus160.flac | 20.074 | 20.1 | 17.58 | 17 | Genuine / Fake | **Fake / Fake** |
| metal_soad_fromopus160_44k.wav | 20.069 | 19.7 | 10.77 | 17 | Genuine / Genuine | **Fake / Fake** |
| metal_soad_fromopus96.flac | 20.068 | 21.3 | 11.72 | 17 | Fake / Genuine | **Fake / Fake** |
| organ_torrent_fromopus160.flac | 20.039 | 17.8 | 0.0 | 17 | Fake / Fake | Fake / Fake |
| organ_torrent_fromopus160_44k.wav | 20.037 | 16.7 | 16.15 | 17 | Fake / Fake | Fake / Fake |
| organ_torrent_fromopus96.flac | 20.033 | 17.6 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| piano_einaudi_fromopus160.flac | 20.033 | 15.6 | 17.58 | 5 | Genuine / Genuine | **Fake / Fake** |
| piano_einaudi_fromopus160_44k.wav | 20.031 | 14.7 | 10.77 | 5 | Fake / Genuine | **Fake / Fake** |
| piano_einaudi_fromopus96.flac | 20.045 | 15.6 | 35.16 | 15 | Genuine / Genuine | **Fake / Fake** |
| piano_winston_fromopus160.flac | 20.062 | 20.0 | 5.86 | 17 | Fake / Genuine | **Fake / Fake** |
| piano_winston_fromopus160_44k.wav | 20.058 | 19.6 | 10.77 | 17 | Fake / Fake | Fake / Fake |
| piano_winston_fromopus96.flac | 20.062 | 21.6 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| pop_dualipa_fromopus160.flac | 20.080 | 21.8 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| pop_dualipa_fromopus160_44k.wav | 20.074 | 21.5 | 16.15 | 17 | Fake / Fake | Fake / Fake |
| pop_dualipa_fromopus96.flac | 20.068 | 21.9 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| progrock_thankyouscientist_fromopus160.flac | 20.068 | 23.0 | 11.72 | 17 | Fake / Fake | Fake / Fake |
| progrock_thankyouscientist_fromopus160_44k.wav | 20.069 | 23.8 | 10.77 | 17 | Fake / Fake | Fake / Fake |
| progrock_thankyouscientist_fromopus96.flac | 20.068 | 23.1 | 5.86 | 17 | Fake / Fake | Fake / Fake |
| strings_stolzman_fromopus160.flac | 20.045 | 14.2 | 23.44 | 15 | Genuine / Genuine | **Fake / Fake** |
| strings_stolzman_fromopus160_44k.wav | 20.031 | 12.8 | 10.77 | 14 | Genuine / Genuine | **Fake / Fake** |
| strings_stolzman_fromopus96.flac | 20.062 | 19.1 | 17.58 | 17 | Fake / Fake | Fake / Fake |
| violin_bach_occulta_fromopus160.flac | 20.098 | 19.1 | 29.3 | 17 | Genuine / Genuine | **Fake / Fake** |
| violin_bach_occulta_fromopus160_44k.wav | 20.090 | 18.4 | 48.45 | 17 | Genuine / Genuine | **Fake / Fake** |
| violin_bach_occulta_fromopus96.flac | 20.109 | 21.5 | 46.88 | 17 | Fake / Fake | Fake / Fake |

### Genuine files with a Cutoff of 19.4-20.85 kHz (both tuning corpora)

| corpus | file | Cutoff f / d kHz | fine edge kHz | drop dB | block IQR Hz | blocks | before f / d | after f / d |
|---|---|---|---|---|---|---|---|---|
| corpus | genuine_lossless/60srock_cream.flac | 20.69 / 22.05 | 20.430 | 4.4 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| corpus | genuine_lossless/60srock_cream.wav | 20.73 / 22.05 | 20.430 | 4.4 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| corpus | genuine_lossless/rockjazz_zappa.flac | 20.62 / 20.64 | 20.387 | 7.2 | 98.25 | 14 | Genuine / Genuine | Genuine / Genuine |
| corpus | genuine_lossless/rockjazz_zappa.wav | 20.63 / 20.64 | 20.387 | 7.2 | 98.25 | 14 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/ambient_garbarek_hilliard.flac | 19.53 / 19.52 | 19.789 | 8.0 | 113.05 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/ambient_garbarek_hilliard.wav | 19.53 / 19.52 | 19.789 | 8.0 | 113.05 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/ambient_vangelis.flac | 20.52 / 20.54 | 20.553 | 6.9 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_lossless/ambient_vangelis.wav | 20.52 / 20.54 | 20.553 | 6.9 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_lossless/hires96k24_amarok.flac | 20.3 / 20.3 | 20.918 | 5.0 | 0.0 | 1 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/hires96k24_amarok.wav | 20.3 / 20.3 | 20.918 | 5.0 | 0.0 | 1 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/hires96k24_amarok_24bit.wav | 20.3 / 20.3 | 20.918 | 5.0 | 0.0 | 1 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/hires96k24_amarok_sr44k.flac | 20.3 / 20.3 | 20.920 | 5.8 | 0.0 | 1 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/piano_winston.flac | 20.49 / 20.5 | 20.457 | 9.6 | 5.38 | 2 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_lossless/piano_winston.wav | 20.5 / 20.5 | 20.457 | 9.6 | 5.38 | 2 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_lossless/pop_dualipa.flac | 20.33 / 20.08 | 20.117 | 5.8 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/pop_dualipa.wav | 20.35 / 20.08 | 20.117 | 5.8 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/progrock_thankyouscientist.flac | 20.11 / 20.14 | 20.263 | 11.1 | 40.37 | 7 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/progrock_thankyouscientist.wav | 20.11 / 20.14 | 20.263 | 11.1 | 40.37 | 7 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/violin_bach_occulta.flac | 22.05 / 20.17 | 20.844 | 5.0 | 131.89 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_lossless/violin_bach_occulta.wav | 22.05 / 20.17 | 20.844 | 5.0 | 131.89 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_m4a/ambient_garbarek_hilliard_alac.m4a | 19.54 / 19.52 | 19.789 | 8.0 | 113.05 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_m4a/ambient_vangelis_alac.m4a | 20.52 / 20.54 | 20.553 | 6.9 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_m4a/hires96k24_amarok_alac.m4a | 20.3 / 20.3 | 20.918 | 5.0 | 0.0 | 1 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_m4a/piano_winston_alac.m4a | 20.5 / 20.5 | 20.457 | 9.6 | 5.38 | 2 | Susp. / Susp. | Susp. / Susp. |
| holdout | genuine_m4a/pop_dualipa_alac.m4a | 20.34 / 20.08 | 20.117 | 5.8 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_m4a/progrock_thankyouscientist_alac.m4a | 20.11 / 20.14 | 20.263 | 11.1 | 40.37 | 7 | Genuine / Genuine | Genuine / Genuine |
| holdout | genuine_m4a/violin_bach_occulta_alac.m4a | 22.05 / 20.17 | 20.844 | 5.0 | 131.89 | 3 | Genuine / Genuine | Genuine / Genuine |
| holdout | short/ambient_vangelis_12s.wav | 20.52 / 20.52 | 20.537 | 7.2 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | short/ambient_vangelis_8s.flac | 20.49 / 20.49 | 20.521 | 6.9 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | short/piano_winston_12s.wav | 20.51 / 20.51 | 20.467 | 9.2 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | short/piano_winston_8s.flac | 20.52 / 20.52 | 20.478 | 9.4 |  | 0 | Susp. / Susp. | Susp. / Susp. |
| holdout | short/pop_dualipa_12s.wav | 20.12 / 20.12 | 20.166 | 6.1 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | short/pop_dualipa_8s.flac | 20.42 / 20.42 | 19.988 | 5.2 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | short/progrock_thankyouscientist_12s.wav | 20.13 / 20.13 | 20.247 | 8.5 | 37.68 | 2 | Genuine / Genuine | Genuine / Genuine |
| holdout | short/violin_bach_occulta_12s.wav | 20.51 / 20.51 | 20.979 | 3.4 |  | 0 | Genuine / Genuine | Genuine / Genuine |
| holdout | short/violin_bach_occulta_8s.flac | 20.56 / 20.56 | 20.979 | 3.7 |  | 0 | Genuine / Genuine | Genuine / Genuine |
