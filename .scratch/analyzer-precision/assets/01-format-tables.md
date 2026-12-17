# Format baseline: per-file results (generated from corpus_holdout/results.csv, 2026-12-17)

Columns: score fast/deep, **Cutoff** fast/deep (kHz), brickwall fast, slope fast (dB/kHz), hf holes % / hf-ref ratio fast, band measurable fast, verdict fast / deep.

## Summary

| chain | n | fast ok | fast partial | fast FAIL | deep ok | deep partial | deep FAIL |
|---|---|---|---|---|---|---|---|
| aac 256 -> flac | 22 | 0 | 1 | 21 | 1 | 1 | 20 |
| opus 96 -> flac 48 kHz | 22 | 18 | 0 | 4 | 16 | 0 | 6 |
| opus 160 -> flac 48 kHz | 22 | 13 | 0 | 9 | 12 | 0 | 10 |
| opus 160 -> 44100 Hz -> wav | 21 | 13 | 1 | 7 | 11 | 1 | 9 |
| mp3 128 -> mp3 VBR V0 | 22 | 1 | 0 | 21 | 1 | 0 | 21 |
| mp3 V2 -> mp3 VBR V0 | 22 | 2 | 0 | 20 | 1 | 0 | 21 |
| lossless -> aac 256 m4a | 22 | 22 | 0 | 0 | 22 | 0 | 0 |
| alac m4a (16-bit) | 22 | 22 | 0 | 0 | 22 | 0 | 0 |
| library aac ~N kbps (unverified, the originals) | 5 | - | - | - | - | - | - |
| library aac ~N -> flac | 5 | 3 | 0 | 2 | 3 | 0 | 2 |

## aac 256 -> flac

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 34.1 | 1.44 / 0.68 | T | Genuine Lossless | Genuine Lossless |
| ambient_vangelis_fromaac256.flac | FAIL/ok | 20.57/20.59 | T | 26.7 | 1.19 / 1.11 | T | Genuine Lossless (Band-Limited Master) | Fake FLAC (Transcoded from ~320k MP3) |
| cd24bit_badbadnotgood_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 6.0 | 0.66 / 1.02 | T | Genuine Lossless | Genuine Lossless |
| choral_palestrina_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 8.0 | 0.9 / 0.8 | F | Genuine Lossless | Genuine Lossless |
| electronic_massiveattack_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 19.4 | 0.67 / 0.77 | T | Genuine Lossless | Genuine Lossless |
| electronic_skrillex_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 9.2 | 0.72 / 0.96 | T | Genuine Lossless | Genuine Lossless |
| guitar_hedges_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 5.3 | 1.74 / 0.95 | T | Genuine Lossless | Genuine Lossless |
| hires48k24_muse_fromaac256.flac | FAIL/FAIL | 21.76/21.77 | F | 14.2 | 0.83 / 0.98 | T | Genuine Lossless | Genuine Lossless |
| hires96k24_amarok_fromaac256.flac | FAIL/FAIL | 20.3/20.3 | T | 22.3 | 0.84 / 1.1 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| historic_django_fromaac256.flac | FAIL/FAIL | 6.43/6.42 | F | 4.8 | 0.62 / 0.8 | F | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) |
| historic_piaf_fromaac256.flac | FAIL/FAIL | 14.18/14.43 | F | 12.4 | 0.8 / 1.15 | F | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) |
| historic_rjohnson_fromaac256.flac | FAIL/FAIL | 5.24/5.24 | F | 11.5 | 1.09 / 1.38 | F | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) |
| jazz_coltrane_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 6.3 | 0.76 / 0.73 | T | Genuine Lossless | Genuine Lossless |
| jazz_krall_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 7.6 | 0.9 / 1.09 | T | Genuine Lossless | Genuine Lossless |
| metal_rammstein_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 9.5 | 0.64 / 0.92 | T | Genuine Lossless | Genuine Lossless |
| metal_soad_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 11.9 | 0.79 / 1.04 | T | Genuine Lossless | Genuine Lossless |
| organ_torrent_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 6.1 | 0.67 / 0.79 | F | Genuine Lossless | Genuine Lossless |
| piano_einaudi_fromaac256.flac | FAIL/FAIL | 22.05/22.05 | F | 5.8 | 0.7 / 1.01 | T | Genuine Lossless | Genuine Lossless |
| piano_winston_fromaac256.flac | partial/partial | 20.52/20.53 | T | 35.7 | 0.9 / 0.93 | F | Suspicious Lossless (Band-Limited Master or ~320k Transcode?) | Suspicious Lossless (Band-Limited Master or ~320k Transcode?) |
| pop_dualipa_fromaac256.flac | FAIL/FAIL | 20.34/22.05 | F | 20.7 | 0.78 / 0.97 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless |
| strings_stolzman_fromaac256.flac | FAIL/FAIL | 16.71/16.25 | F | 14.0 | 0.94 / 0.9 | T | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) |
| violin_bach_occulta_fromaac256.flac | FAIL/FAIL | 22.05/20.14 | F | 15.7 | 1.01 / 0.69 | T | Genuine Lossless | Genuine Lossless (Band-Limited Master) |

## opus 96 -> flac 48 kHz

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_fromopus96.flac | ok/ok | 20.07/20.07 | T | 56.8 | 1.57 / 0.77 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| ambient_vangelis_fromopus96.flac | ok/ok | 20.06/20.06 | T | 62.7 | 1.52 / 1.12 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| cd24bit_badbadnotgood_fromopus96.flac | ok/FAIL | 20.13/20.13 | T | 60.4 | 0.94 / 0.82 | T | Fake FLAC (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| choral_palestrina_fromopus96.flac | FAIL/FAIL | 20.04/20.04 | T | 56.2 | 1.14 / 0.78 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| electronic_massiveattack_fromopus96.flac | ok/ok | 20.16/20.14 | T | 74.5 | 1.13 / 0.95 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| electronic_skrillex_fromopus96.flac | FAIL/FAIL | 20.04/24.0 | T | 48.6 | 0.94 / 0.56 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless |
| guitar_hedges_fromopus96.flac | ok/ok | 20.21/20.25 | T | 76.5 | 2.05 / 0.85 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| hires48k24_muse_fromopus96.flac | FAIL/FAIL | 20.04/20.04 | T | 53.6 | 0.83 / 0.74 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| hires96k24_amarok_fromopus96.flac | ok/ok | 20.17/20.18 | T | 78.4 | 1.1 / 0.73 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_django_fromopus96.flac | ok/ok | 20.02/20.03 | T | 28.2 | 1.11 / 0.92 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_piaf_fromopus96.flac | ok/ok | 20.1/20.11 | T | 63.7 | 1.35 / 0.94 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_rjohnson_fromopus96.flac | ok/ok | 20.02/20.02 | T | 30.3 | 0.87 / 0.95 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| jazz_coltrane_fromopus96.flac | ok/ok | 20.19/20.19 | T | 77.4 | 1.78 / 1.03 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| jazz_krall_fromopus96.flac | ok/ok | 20.21/20.21 | T | 73.3 | 1.24 / 0.83 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| metal_rammstein_fromopus96.flac | ok/ok | 20.09/20.13 | T | 67.0 | 0.67 / 0.72 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| metal_soad_fromopus96.flac | ok/FAIL | 20.18/20.07 | T | 68.5 | 1.09 / 0.85 | T | Fake FLAC (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| organ_torrent_fromopus96.flac | ok/ok | 20.03/20.03 | T | 46.3 | 1.82 / 1.26 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| piano_einaudi_fromopus96.flac | FAIL/FAIL | 20.03/20.03 | T | 46.4 | 1.28 / 0.97 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| piano_winston_fromopus96.flac | ok/ok | 20.07/20.09 | T | 63.7 | 1.86 / 0.67 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| pop_dualipa_fromopus96.flac | ok/ok | 20.09/20.09 | T | 70.3 | 1.24 / 0.88 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| strings_stolzman_fromopus96.flac | ok/ok | 20.04/20.04 | T | 54.5 | 1.38 / 0.93 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| violin_bach_occulta_fromopus96.flac | ok/ok | 20.16/20.14 | T | 61.8 | 1.23 / 0.83 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |

## opus 160 -> flac 48 kHz

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_fromopus160.flac | ok/FAIL | 20.02/20.02 | T | 58.9 | 1.38 / 1.0 | T | Fake FLAC (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| ambient_vangelis_fromopus160.flac | FAIL/FAIL | 20.04/20.04 | T | 50.1 | 0.97 / 1.21 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| cd24bit_badbadnotgood_fromopus160.flac | ok/ok | 20.13/20.13 | T | 66.2 | 0.9 / 1.3 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| choral_palestrina_fromopus160.flac | FAIL/FAIL | 20.04/20.04 | T | 54.9 | 1.19 / 1.43 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| electronic_massiveattack_fromopus160.flac | ok/ok | 20.17/20.17 | T | 68.7 | 1.16 / 1.29 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| electronic_skrillex_fromopus160.flac | FAIL/FAIL | 24.0/24.0 | F | 48.9 | 1.09 / 1.26 | T | Genuine Lossless | Genuine Lossless |
| guitar_hedges_fromopus160.flac | ok/ok | 20.24/20.24 | T | 66.0 | 1.27 / 1.04 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| hires48k24_muse_fromopus160.flac | FAIL/FAIL | 20.06/20.06 | T | 52.0 | 0.89 / 1.13 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| hires96k24_amarok_fromopus160.flac | ok/ok | 20.12/20.12 | T | 76.7 | 0.78 / 1.04 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_django_fromopus160.flac | ok/ok | 20.03/20.03 | T | 27.9 | 1.14 / 1.19 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_piaf_fromopus160.flac | ok/ok | 20.12/20.12 | T | 65.2 | 1.45 / 1.85 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| historic_rjohnson_fromopus160.flac | ok/ok | 20.03/20.03 | T | 27.4 | 1.02 / 1.4 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| jazz_coltrane_fromopus160.flac | ok/ok | 20.23/20.23 | T | 71.9 | 0.9 / 0.88 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| jazz_krall_fromopus160.flac | ok/ok | 20.23/20.24 | T | 67.8 | 1.33 / 1.25 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| metal_rammstein_fromopus160.flac | FAIL/FAIL | 20.07/20.06 | T | 60.0 | 0.82 / 1.08 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| metal_soad_fromopus160.flac | FAIL/ok | 20.06/20.09 | T | 52.5 | 1.13 / 1.34 | T | Genuine Lossless (Band-Limited Master) | Fake FLAC (Transcoded from ~320k MP3) |
| organ_torrent_fromopus160.flac | ok/ok | 20.03/20.03 | T | 44.3 | 0.75 / 0.69 | F | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| piano_einaudi_fromopus160.flac | FAIL/FAIL | 20.04/20.03 | T | 46.7 | 1.13 / 1.42 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| piano_winston_fromopus160.flac | ok/FAIL | 20.06/20.06 | T | 56.6 | 1.34 / 1.53 | T | Fake FLAC (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| pop_dualipa_fromopus160.flac | ok/ok | 20.2/20.19 | T | 72.3 | 1.0 / 1.08 | T | Fake FLAC (Transcoded from ~320k MP3) | Fake FLAC (Transcoded from ~320k MP3) |
| strings_stolzman_fromopus160.flac | FAIL/FAIL | 20.03/20.03 | T | 39.4 | 1.15 / 1.09 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| violin_bach_occulta_fromopus160.flac | FAIL/FAIL | 20.14/20.14 | T | 55.7 | 1.15 / 1.05 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |

## opus 160 -> 44100 Hz -> wav

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_fromopus160_44k.wav | FAIL/FAIL | 20.02/20.02 | T | 58.2 | 1.29 / 1.03 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| ambient_vangelis_fromopus160_44k.wav | FAIL/FAIL | 20.03/20.03 | T | 47.0 | 1.08 / 1.23 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| cd24bit_badbadnotgood_fromopus160_44k.wav | ok/ok | 20.12/20.12 | T | 63.9 | 0.88 / 1.35 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| choral_palestrina_fromopus160_44k.wav | ok/FAIL | 20.04/20.04 | T | 51.4 | 1.18 / 1.51 | T | Fake WAV (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| electronic_massiveattack_fromopus160_44k.wav | ok/ok | 20.17/20.13 | T | 70.9 | 1.23 / 1.29 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| electronic_skrillex_fromopus160_44k.wav | FAIL/FAIL | 22.05/22.05 | F | 45.1 | 1.09 / 1.17 | T | Genuine Lossless | Genuine Lossless |
| guitar_hedges_fromopus160_44k.wav | ok/ok | 20.23/20.21 | T | 68.9 | 1.34 / 1.1 | F | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| hires96k24_amarok_fromopus160_44k.wav | ok/ok | 20.09/20.1 | T | 74.7 | 0.86 / 1.11 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| historic_django_fromopus160_44k.wav | ok/ok | 20.02/20.02 | T | 25.8 | 1.1 / 1.21 | F | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| historic_piaf_fromopus160_44k.wav | ok/ok | 20.1/20.09 | T | 63.7 | 1.55 / 1.81 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| historic_rjohnson_fromopus160_44k.wav | partial/partial | 20.03/20.02 | T | 24.5 | 0.93 / 1.38 | F | Suspicious Lossless (~320k Transcode?) | Suspicious Lossless (~320k Transcode?) |
| jazz_coltrane_fromopus160_44k.wav | ok/ok | 20.22/20.22 | T | 74.4 | 0.87 / 0.86 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| jazz_krall_fromopus160_44k.wav | ok/ok | 20.22/20.22 | T | 69.9 | 1.27 / 1.24 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| metal_rammstein_fromopus160_44k.wav | FAIL/FAIL | 20.04/20.04 | T | 56.8 | 0.9 / 1.18 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| metal_soad_fromopus160_44k.wav | FAIL/FAIL | 20.04/20.05 | T | 48.6 | 1.14 / 1.25 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| organ_torrent_fromopus160_44k.wav | ok/ok | 20.03/20.03 | T | 42.1 | 0.83 / 0.88 | F | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| piano_einaudi_fromopus160_44k.wav | ok/FAIL | 20.03/20.03 | T | 43.0 | 1.22 / 1.47 | T | Fake WAV (Transcoded from ~320k MP3) | Genuine Lossless (Band-Limited Master) |
| piano_winston_fromopus160_44k.wav | ok/ok | 20.05/20.05 | T | 53.9 | 1.3 / 1.45 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| pop_dualipa_fromopus160_44k.wav | ok/ok | 20.2/20.2 | T | 75.3 | 1.03 / 1.12 | T | Fake WAV (Transcoded from ~320k MP3) | Fake WAV (Transcoded from ~320k MP3) |
| strings_stolzman_fromopus160_44k.wav | FAIL/FAIL | 20.03/20.02 | T | 37.0 | 1.1 / 1.02 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| violin_bach_occulta_fromopus160_44k.wav | FAIL/FAIL | 20.12/20.11 | T | 55.2 | 1.01 / 1.06 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |

## mp3 128 -> mp3 VBR V0

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_128toV0.mp3 | FAIL/FAIL | 16.06/16.05 | T | 117.6 | 1.11 / 0.32 | T | Genuine 199 kbps | Genuine 199 kbps |
| ambient_vangelis_128toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 117.2 | 1.32 / 0.28 | T | Genuine 195 kbps | Genuine 195 kbps |
| cd24bit_badbadnotgood_128toV0.mp3 | FAIL/FAIL | 16.8/16.79 | T | 120.0 | 2.02 / 0.64 | T | Genuine 188 kbps | Genuine 188 kbps |
| choral_palestrina_128toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 122.8 | 1.22 / 0.19 | T | Genuine 202 kbps | Genuine 202 kbps |
| electronic_massiveattack_128toV0.mp3 | FAIL/FAIL | 16.65/16.68 | T | 81.5 | 1.25 / 0.39 | T | Genuine 205 kbps | Genuine 205 kbps |
| electronic_skrillex_128toV0.mp3 | ok/ok | 16.66/16.58 | T | 74.3 | 5.78 / 2.12 | T | Upscaled MP3 (Fake 256k from ~128k) | Upscaled MP3 (Fake 256k from ~128k) |
| guitar_hedges_128toV0.mp3 | FAIL/FAIL | 16.77/16.77 | T | 116.4 | 1.22 / 0.21 | T | Genuine 202 kbps | Genuine 202 kbps |
| hires48k24_muse_128toV0.mp3 | FAIL/FAIL | 16.54/16.54 | T | 77.1 | 2.0 / 0.64 | T | Genuine 217 kbps | Genuine 217 kbps |
| hires96k24_amarok_128toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 112.8 | 0.86 / 0.22 | T | Genuine 210 kbps | Genuine 210 kbps |
| historic_django_128toV0.mp3 | FAIL/FAIL | 16.2/16.21 | T | 53.6 | 2.8 / 0.83 | F | Genuine 157 kbps | Genuine 157 kbps |
| historic_piaf_128toV0.mp3 | FAIL/FAIL | 16.04/16.04 | T | 83.4 | 1.2 / 0.34 | T | Genuine 157 kbps | Genuine 157 kbps |
| historic_rjohnson_128toV0.mp3 | FAIL/FAIL | 16.04/16.04 | T | 39.1 | 1.41 / 0.28 | T | Genuine 150 kbps | Genuine 150 kbps |
| jazz_coltrane_128toV0.mp3 | FAIL/FAIL | 16.76/16.77 | T | 112.1 | 1.66 / 0.42 | T | Genuine 201 kbps | Genuine 201 kbps |
| jazz_krall_128toV0.mp3 | FAIL/FAIL | 16.8/16.8 | T | 120.8 | 2.04 / 0.61 | T | Genuine 212 kbps | Genuine 212 kbps |
| metal_rammstein_128toV0.mp3 | FAIL/FAIL | 16.68/16.67 | T | 101.5 | 3.06 / 1.26 | T | Genuine 216 kbps | Genuine 216 kbps |
| metal_soad_128toV0.mp3 | FAIL/FAIL | 16.67/16.68 | T | 85.9 | 2.63 / 1.13 | T | Genuine 208 kbps | Genuine 208 kbps |
| organ_torrent_128toV0.mp3 | FAIL/FAIL | 16.04/16.04 | T | 93.2 | 2.69 / 0.51 | T | Genuine 192 kbps | Genuine 192 kbps |
| piano_einaudi_128toV0.mp3 | FAIL/FAIL | 16.04/16.04 | T | 101.1 | 1.21 / 0.3 | T | Genuine 200 kbps | Genuine 200 kbps |
| piano_winston_128toV0.mp3 | FAIL/FAIL | 16.1/16.07 | T | 97.6 | 1.04 / 0.19 | T | Genuine 193 kbps | Genuine 193 kbps |
| pop_dualipa_128toV0.mp3 | FAIL/FAIL | 16.8/16.79 | T | 109.7 | 1.36 / 0.42 | T | Genuine 209 kbps | Genuine 209 kbps |
| strings_stolzman_128toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 109.4 | 1.76 / 0.38 | T | Genuine 197 kbps | Genuine 197 kbps |
| violin_bach_occulta_128toV0.mp3 | FAIL/FAIL | 16.75/16.76 | T | 99.7 | 1.54 / 0.32 | T | Genuine 199 kbps | Genuine 199 kbps |

## mp3 V2 -> mp3 VBR V0

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_V2toV0.mp3 | FAIL/FAIL | 16.05/16.05 | T | 119.6 | 1.06 / 0.53 | T | Genuine 213 kbps | Genuine 213 kbps |
| ambient_vangelis_V2toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 118.9 | 1.1 / 1.14 | T | Genuine ~231 kbps | Genuine ~231 kbps |
| cd24bit_badbadnotgood_V2toV0.mp3 | FAIL/FAIL | 18.83/18.84 | T | 119.2 | 4.0 / 4.48 | T | Genuine ~221 kbps | Genuine ~221 kbps |
| choral_palestrina_V2toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 123.6 | 1.0 / 1.25 | T | Genuine ~229 kbps | Genuine ~229 kbps |
| electronic_massiveattack_V2toV0.mp3 | FAIL/FAIL | 18.8/18.8 | T | 95.8 | 1.02 / 0.99 | T | Genuine ~239 kbps | Genuine ~239 kbps |
| electronic_skrillex_V2toV0.mp3 | FAIL/FAIL | 18.72/18.73 | T | 83.0 | 6.36 / 6.28 | T | Genuine ~245 kbps | Genuine ~245 kbps |
| guitar_hedges_V2toV0.mp3 | FAIL/FAIL | 18.86/18.85 | T | 119.6 | 2.02 / 1.68 | T | Genuine ~238 kbps | Genuine ~238 kbps |
| hires48k24_muse_V2toV0.mp3 | FAIL/FAIL | 18.09/18.11 | T | 75.2 | 4.83 / 5.97 | T | Genuine ~242 kbps | Genuine ~242 kbps |
| hires96k24_amarok_V2toV0.mp3 | FAIL/FAIL | 18.56/18.65 | T | 79.0 | 1.11 / 1.4 | T | Genuine ~238 kbps | Genuine ~238 kbps |
| historic_django_V2toV0.mp3 | ok/FAIL | 10.44/6.45 | T | 29.4 | 2.74 / 0.8 | F | Upscaled Lossy (Fake 191k from ~64k) | Genuine 191 kbps |
| historic_piaf_V2toV0.mp3 | FAIL/FAIL | 16.05/16.06 | T | 93.2 | 1.16 / 0.98 | T | Genuine 185 kbps | Genuine 185 kbps |
| historic_rjohnson_V2toV0.mp3 | FAIL/FAIL | 16.0/16.01 | T | 42.1 | 1.4 / 0.53 | T | Genuine 162 kbps | Genuine 162 kbps |
| jazz_coltrane_V2toV0.mp3 | FAIL/FAIL | 18.85/18.84 | T | 117.3 | 5.87 / 4.97 | T | Genuine ~242 kbps | Genuine ~242 kbps |
| jazz_krall_V2toV0.mp3 | FAIL/FAIL | 18.86/18.86 | T | 116.3 | 4.5 / 5.2 | T | Genuine ~242 kbps | Genuine ~242 kbps |
| metal_rammstein_V2toV0.mp3 | FAIL/FAIL | 18.74/18.74 | T | 95.8 | 5.62 / 6.79 | T | Genuine ~235 kbps | Genuine ~235 kbps |
| metal_soad_V2toV0.mp3 | FAIL/FAIL | 18.71/18.76 | T | 86.4 | 6.0 / 6.98 | T | Genuine ~245 kbps | Genuine ~245 kbps |
| organ_torrent_V2toV0.mp3 | ok/ok | 13.18/13.18 | T | 84.0 | 2.73 / 1.37 | T | Upscaled Lossy (Fake 201k from ~96k) | Upscaled Lossy (Fake 201k from ~96k) |
| piano_einaudi_V2toV0.mp3 | FAIL/FAIL | 16.04/16.04 | T | 91.6 | 1.17 / 0.81 | T | Genuine 208 kbps | Genuine 208 kbps |
| piano_winston_V2toV0.mp3 | FAIL/FAIL | 18.73/18.73 | T | 39.7 | 0.93 / 1.13 | T | Genuine ~239 kbps | Genuine ~239 kbps |
| pop_dualipa_V2toV0.mp3 | FAIL/FAIL | 18.83/18.83 | T | 123.6 | 4.73 / 4.91 | T | Genuine ~240 kbps | Genuine ~240 kbps |
| strings_stolzman_V2toV0.mp3 | FAIL/FAIL | 16.07/16.07 | T | 115.7 | 1.65 / 0.84 | T | Genuine ~224 kbps | Genuine ~224 kbps |
| violin_bach_occulta_V2toV0.mp3 | FAIL/FAIL | 18.82/18.81 | T | 88.2 | 1.56 / 0.54 | T | Genuine ~226 kbps | Genuine ~226 kbps |

## lossless -> aac 256 m4a

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_aac256.m4a | ok/ok | 22.05/22.05 | F | 33.0 | 1.76 / 0.8 | T | Genuine ~254 kbps | Genuine ~254 kbps |
| ambient_vangelis_aac256.m4a | ok/ok | 20.59/20.6 | T | 28.9 | 1.2 / 1.1 | T | Genuine ~256 kbps | Genuine ~256 kbps |
| cd24bit_badbadnotgood_aac256.m4a | ok/ok | 22.05/22.05 | F | 5.7 | 0.65 / 1.02 | T | Genuine ~267 kbps | Genuine ~267 kbps |
| choral_palestrina_aac256.m4a | ok/ok | 22.05/22.05 | F | 8.0 | 0.93 / 0.83 | F | Genuine ~255 kbps | Genuine ~255 kbps |
| electronic_massiveattack_aac256.m4a | ok/ok | 22.05/22.05 | F | 19.4 | 0.68 / 0.79 | T | Genuine ~258 kbps | Genuine ~258 kbps |
| electronic_skrillex_aac256.m4a | ok/ok | 22.05/22.05 | F | 9.4 | 0.74 / 0.96 | T | Genuine ~259 kbps | Genuine ~259 kbps |
| guitar_hedges_aac256.m4a | ok/ok | 22.05/22.05 | F | 5.7 | 1.74 / 0.94 | T | Genuine ~255 kbps | Genuine ~255 kbps |
| hires48k24_muse_aac256.m4a | ok/ok | 21.76/21.77 | F | 14.1 | 0.81 / 0.96 | T | Genuine ~261 kbps | Genuine ~261 kbps |
| hires96k24_amarok_aac256.m4a | ok/ok | 20.3/20.3 | T | 22.2 | 0.83 / 1.07 | T | Genuine ~259 kbps | Genuine ~259 kbps |
| historic_django_aac256.m4a | ok/ok | 6.37/6.42 | F | 6.7 | 1.15 / 0.92 | F | Genuine ~239 kbps | Genuine ~239 kbps |
| historic_piaf_aac256.m4a | ok/ok | 14.19/14.43 | F | 11.6 | 0.81 / 1.15 | F | Genuine ~235 kbps | Genuine ~235 kbps |
| historic_rjohnson_aac256.m4a | ok/ok | 5.26/5.24 | F | 14.4 | 1.39 / 1.49 | F | Genuine ~226 kbps | Genuine ~226 kbps |
| jazz_coltrane_aac256.m4a | ok/ok | 22.05/22.05 | F | 6.9 | 0.75 / 0.71 | T | Genuine ~259 kbps | Genuine ~259 kbps |
| jazz_krall_aac256.m4a | ok/ok | 22.05/22.05 | F | 8.5 | 0.87 / 1.06 | T | Genuine ~265 kbps | Genuine ~265 kbps |
| metal_rammstein_aac256.m4a | ok/ok | 22.05/22.05 | F | 8.9 | 0.64 / 0.93 | T | Genuine ~259 kbps | Genuine ~259 kbps |
| metal_soad_aac256.m4a | ok/ok | 22.05/22.05 | F | 13.2 | 0.8 / 1.07 | T | Genuine ~266 kbps | Genuine ~266 kbps |
| organ_torrent_aac256.m4a | ok/ok | 22.05/22.05 | F | 6.2 | 0.71 / 0.73 | F | Genuine ~252 kbps | Genuine ~252 kbps |
| piano_einaudi_aac256.m4a | ok/ok | 22.05/22.05 | F | 5.8 | 0.69 / 1.0 | T | Genuine ~249 kbps | Genuine ~249 kbps |
| piano_winston_aac256.m4a | ok/ok | 20.56/20.56 | T | 35.7 | 0.97 / 0.96 | F | Genuine ~255 kbps | Genuine ~255 kbps |
| pop_dualipa_aac256.m4a | ok/ok | 20.34/20.61 | F | 21.6 | 0.76 / 0.95 | T | Genuine ~264 kbps | Genuine ~264 kbps |
| strings_stolzman_aac256.m4a | ok/ok | 16.37/16.25 | F | 16.6 | 1.08 / 0.88 | T | Genuine ~256 kbps | Genuine ~256 kbps |
| violin_bach_occulta_aac256.m4a | ok/ok | 22.05/20.14 | F | 15.3 | 1.04 / 0.64 | T | Genuine ~253 kbps | Genuine ~253 kbps |

## alac m4a (16-bit)

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| ambient_garbarek_hilliard_alac.m4a | ok/ok | 19.54/19.52 | F | 35.1 | 0.73 / 0.92 | T | Genuine 320 kbps | Genuine 320 kbps |
| ambient_vangelis_alac.m4a | ok/ok | 20.52/20.54 | T | 25.5 | 0.72 / 1.09 | F | Genuine 320 kbps | Genuine 320 kbps |
| cd24bit_badbadnotgood_alac.m4a | ok/ok | 22.05/22.05 | F | 5.4 | 0.62 / 0.91 | T | Genuine 320 kbps | Genuine 320 kbps |
| choral_palestrina_alac.m4a | ok/ok | 22.05/22.05 | F | 9.1 | 0.84 / 1.14 | F | Genuine 320 kbps | Genuine 320 kbps |
| electronic_massiveattack_alac.m4a | ok/ok | 22.05/22.05 | F | 19.1 | 0.72 / 0.85 | T | Genuine 320 kbps | Genuine 320 kbps |
| electronic_skrillex_alac.m4a | ok/ok | 22.05/22.05 | F | 9.0 | 0.74 / 1.07 | T | Genuine 320 kbps | Genuine 320 kbps |
| guitar_hedges_alac.m4a | ok/ok | 22.05/22.05 | F | 6.3 | 0.72 / 0.79 | F | Genuine 320 kbps | Genuine 320 kbps |
| hires48k24_muse_alac.m4a | ok/ok | 24.0/24.0 | F | 14.3 | 0.77 / 1.05 | T | Genuine 320 kbps | Genuine 320 kbps |
| hires96k24_amarok_alac.m4a | ok/ok | 20.3/20.3 | T | 18.7 | 0.67 / 1.02 | T | Genuine 320 kbps | Genuine 320 kbps |
| historic_django_alac.m4a | ok/ok | 6.43/6.45 | F | 3.1 | 1.16 / 1.53 | F | Genuine 320 kbps | Genuine 320 kbps |
| historic_piaf_alac.m4a | ok/ok | 14.19/14.43 | F | 11.7 | 0.7 / 0.96 | F | Genuine 320 kbps | Genuine 320 kbps |
| historic_rjohnson_alac.m4a | ok/ok | 5.34/5.26 | F | 11.3 | 0.95 / 1.12 | F | Genuine 320 kbps | Genuine 320 kbps |
| jazz_coltrane_alac.m4a | ok/ok | 22.05/22.05 | F | 6.5 | 0.68 / 0.71 | T | Genuine 320 kbps | Genuine 320 kbps |
| jazz_krall_alac.m4a | ok/ok | 22.05/22.05 | F | 9.5 | 0.83 / 1.1 | T | Genuine 320 kbps | Genuine 320 kbps |
| metal_rammstein_alac.m4a | ok/ok | 22.05/22.05 | F | 9.0 | 0.64 / 0.94 | T | Genuine 320 kbps | Genuine 320 kbps |
| metal_soad_alac.m4a | ok/ok | 22.05/22.05 | F | 12.3 | 0.87 / 1.12 | T | Genuine 320 kbps | Genuine 320 kbps |
| organ_torrent_alac.m4a | ok/ok | 22.05/22.05 | F | 6.2 | 0.74 / 0.79 | F | Genuine 320 kbps | Genuine 320 kbps |
| piano_einaudi_alac.m4a | ok/ok | 22.05/22.05 | F | 5.5 | 0.66 / 0.91 | T | Genuine 320 kbps | Genuine 320 kbps |
| piano_winston_alac.m4a | ok/ok | 20.5/20.5 | T | 35.7 | 0.75 / 1.02 | F | Genuine 320 kbps | Genuine 320 kbps |
| pop_dualipa_alac.m4a | ok/ok | 20.34/20.08 | F | 20.9 | 0.73 / 0.92 | T | Genuine 320 kbps | Genuine 320 kbps |
| strings_stolzman_alac.m4a | ok/ok | 16.79/16.21 | F | 15.1 | 0.79 / 0.96 | T | Genuine 320 kbps | Genuine 320 kbps |
| violin_bach_occulta_alac.m4a | ok/ok | 22.05/20.17 | F | 16.4 | 0.8 / 0.83 | T | Genuine 320 kbps | Genuine 320 kbps |

## library aac ~N kbps

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| m4a_acoustic_neilyoung_128.m4a | info/info | 17.92/17.92 | T | 38.5 | 3.67 / 1.38 | T | Genuine 125 kbps | Genuine 125 kbps |
| m4a_electronic_leftfield.m4a | info/info | 18.78/18.77 | T | 54.0 | 3.25 / 4.45 | T | Genuine ~256 kbps | Genuine ~256 kbps |
| m4a_jazz_metheny.m4a | info/info | 18.64/18.63 | T | 88.6 | 2.64 / 2.77 | T | Genuine ~256 kbps | Genuine ~256 kbps |
| m4a_pop_paulacole.m4a | info/info | 20.63/20.64 | T | 25.4 | 0.78 / 1.15 | T | Genuine ~256 kbps | Genuine ~256 kbps |
| m4a_rock_zappa_nero.m4a | info/info | 20.19/20.23 | T | 101.7 | 2.57 / 3.55 | T | Genuine ~242 kbps | Genuine ~242 kbps |

## library aac ~N -> flac

| file | score f/d | cutoff f/d | bw | slope | holes / ratio | meas | fast verdict | deep verdict |
|---|---|---|---|---|---|---|---|---|
| realm4a_acoustic_neilyoung_128.flac | ok/ok | 17.94/17.94 | T | 44.2 | 3.45 / 1.06 | T | Fake FLAC (Transcoded from ~192k lossy) | Fake FLAC (Transcoded from ~192k lossy) |
| realm4a_electronic_leftfield.flac | ok/ok | 18.78/18.77 | T | 64.0 | 2.97 / 3.66 | T | Fake FLAC (Transcoded from ~224k lossy) | Fake FLAC (Transcoded from ~224k lossy) |
| realm4a_jazz_metheny.flac | FAIL/FAIL | 6.84/7.1 | F | 17.6 | 0.74 / 0.78 | F | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) |
| realm4a_pop_paulacole.flac | FAIL/FAIL | 20.71/20.71 | T | 24.8 | 0.64 / 0.95 | T | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) |
| realm4a_rock_zappa_nero.flac | ok/ok | 19.56/19.43 | T | 48.5 | 2.26 / 2.78 | T | Fake FLAC (Transcoded from ~320k lossy) | Fake FLAC (Transcoded from ~224k lossy) |
