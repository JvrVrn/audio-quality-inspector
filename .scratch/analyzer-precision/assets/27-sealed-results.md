# Corpus results

## fast mode

| folder | expected | ok | partial (suspicious) | FAIL | total |
|---|---|---|---|---|---|
| fake_lossless | fake | 268 | 0 | 1 | 269 |
| fake_mp3 | fake | 164 | 0 | 7 | 171 |
| genuine_lossless | genuine | 44 | 0 | 0 | 44 |
| genuine_m4a | genuine | 40 | 0 | 0 | 40 |
| genuine_mp3 | genuine | 120 | 0 | 0 | 120 |
| short | fake | 80 | 0 | 0 | 80 |
| short | genuine | 58 | 0 | 2 | 60 |
| synthetic | fake | 8 | 0 | 0 | 8 |
| synthetic | genuine | 8 | 0 | 0 | 8 |
| synthetic | inconclusive | 1 | 0 | 0 | 1 |
| synthetic | not_fake | 3 | 0 | 0 | 3 |

**Total fast: 794 ok, 0 partial, 10 FAIL of 804**

## deep mode

| folder | expected | ok | partial (suspicious) | FAIL | total |
|---|---|---|---|---|---|
| fake_lossless | fake | 269 | 0 | 0 | 269 |
| fake_mp3 | fake | 164 | 0 | 7 | 171 |
| genuine_lossless | genuine | 40 | 0 | 4 | 44 |
| genuine_m4a | genuine | 38 | 0 | 2 | 40 |
| genuine_mp3 | genuine | 120 | 0 | 0 | 120 |
| short | fake | 80 | 0 | 0 | 80 |
| short | genuine | 58 | 0 | 2 | 60 |
| synthetic | fake | 8 | 0 | 0 | 8 |
| synthetic | genuine | 8 | 0 | 0 | 8 |
| synthetic | inconclusive | 1 | 0 | 0 | 1 |
| synthetic | not_fake | 3 | 0 | 0 | 3 |

**Total deep: 789 ok, 0 partial, 15 FAIL of 804**

## Misses (fast or deep not ok)

| file | expected | chain | fast | deep | cutoff f/d kHz | bw f/d | slope f/d |
|---|---|---|---|---|---|---|---|
| genuine_lossless/ambient_vollenweider.flac | genuine | flac excerpt (16-bit) | Genuine Lossless (Band-Limited Master) | Fake FLAC (Transcoded from ~320k MP3) | 20.61/20.62 | True/True | 52.7/51.7 |
| genuine_lossless/ambient_vollenweider.wav | genuine | wav 16-bit | Genuine Lossless (Band-Limited Master) | Fake WAV (Transcoded from ~320k MP3) | 20.62/20.62 | True/True | 54.3/51.7 |
| genuine_m4a/ambient_vollenweider_alac.m4a | genuine | alac m4a (16-bit) | Genuine Lossless (Band-Limited Master) | Fake ALAC (Transcoded from ~320k MP3) | 20.62/20.62 | True/True | 52.0/51.7 |
| genuine_lossless/choral_faure.flac | genuine | flac excerpt (16-bit) | Genuine Lossless (Band-Limited Master) | Suspicious FLAC (~320k Transcode?) | 20.24/17.85 | False/False | 15.7/15.3 |
| genuine_lossless/choral_faure.wav | genuine | wav 16-bit | Genuine Lossless (Band-Limited Master) | Suspicious WAV (~320k Transcode?) | 20.23/17.85 | False/False | 15.6/15.3 |
| genuine_m4a/choral_faure_alac.m4a | genuine | alac m4a (16-bit) | Genuine Lossless (Band-Limited Master) | Suspicious ALAC (~320k Transcode?) | 20.23/17.85 | False/False | 15.8/15.3 |
| short/electronic_air_8s.flac | genuine | 8 s flac | Suspicious Lossless (~320k Transcode?) | Suspicious Lossless (~320k Transcode?) | 20.79/20.79 | True/True | 18.6/18.6 |
| short/guitar_atkins_knopfler_8s.flac | genuine | 8 s flac | Suspicious Lossless (Band-Limited Master or ~320k Transcode?) | Suspicious Lossless (Band-Limited Master or ~320k Transcode?) | 20.78/20.78 | True/True | 26.5/26.5 |
| fake_lossless/guitar_atkins_knopfler_fromaac256.flac | fake | aac 256 -> flac | Genuine Lossless (Band-Limited Master) | Fake FLAC (Transcoded from AAC) | 20.83/20.82 | True/True | 21.3/21.5 |
| fake_mp3/realmp3_gogo128_schizoid_to320.mp3 | fake | library mp3 ~128 -> mp3 320 | Genuine 320 kbps | Genuine 320 kbps | 20.13/20.14 | True/True | 97.3/103.4 |
| fake_mp3/realmp3_gogo128_schizoid_to256.mp3 | fake | library mp3 ~128 -> mp3 256 | Genuine ~256 kbps | Genuine ~256 kbps | 19.44/19.5 | True/True | 93.7/108.3 |
| fake_mp3/realmp3_lame397_160_22k_dylan_to320.mp3 | fake | library mp3 ~160 -> mp3 320 | Genuine 160 kbps | Genuine 160 kbps | 9.99/9.99 | False/False | 2.0/0.7 |
| fake_mp3/realmp3_lame397_160_22k_dylan_to256.mp3 | fake | library mp3 ~160 -> mp3 256 | Genuine 160 kbps | Genuine 160 kbps | 9.99/9.99 | False/False | 2.0/0.7 |
| fake_mp3/realmp3_lavf_vbr_claypool_to320.mp3 | fake | library mp3 ~275 -> mp3 320 | Genuine 320 kbps | Genuine 320 kbps | 20.24/20.24 | True/True | 124.8/124.0 |
| fake_mp3/realmp3_vbr_nolame_48k_tomwaits_to320.mp3 | fake | library mp3 ~262 -> mp3 320 | Genuine 320 kbps | Genuine 320 kbps | 20.48/20.48 | True/True | 120.6/119.6 |
| fake_mp3/realmp3_vbr_nolame_breeders_to320.mp3 | fake | library mp3 ~201 -> mp3 320 | Genuine 320 kbps | Genuine 320 kbps | 20.18/20.18 | True/True | 125.7/124.8 |

## Real-world library files (unverified provenance)

| file | chain | fast | deep | cutoff f/d kHz |
|---|---|---|---|---|
| _sources/mp3_192info_nolame_garbage.mp3 | library mp3 ~192 kbps | Genuine 192 kbps | Genuine 192 kbps | 18.81/18.79 |
| _sources/mp3_320info_nolame_justice.mp3 | library mp3 ~320 kbps | Genuine 320 kbps | Genuine 320 kbps | 20.17/20.19 |
| _sources/mp3_320nohdr_48k_knopfler_live.mp3 | library mp3 ~320 kbps | Upscaled MP3 (Fake 320k from ~170-220k VBR) | Upscaled MP3 (Fake 320k from ~170-220k VBR) | 20.58/20.54 |
| _sources/mp3_gogo128_schizoid.mp3 | library mp3 ~128 kbps | Genuine 128 kbps | Genuine 128 kbps | 20.83/20.85 |
| _sources/mp3_lame397_160_22k_dylan.mp3 | library mp3 ~160 kbps | Upscaled Lossy (Fake 160k from ~64k) | Upscaled Lossy (Fake 160k from ~64k) | 10.75/10.73 |
| _sources/mp3_lame397_vbr_48k_vaughan.mp3 | library mp3 ~217 kbps | Genuine 217 kbps | Genuine 217 kbps | 16.78/16.76 |
| _sources/mp3_lame399_320_48k_vinyl_arcticmonkeys.mp3 | library mp3 ~320 kbps | Genuine 320 kbps | Genuine 320 kbps | 20.47/20.46 |
| _sources/mp3_lamealt_vbr_weezer.mp3 | library mp3 ~264 kbps | Genuine ~264 kbps | Genuine ~264 kbps | 19.39/19.38 |
| _sources/mp3_lavc_cbr320_elo.mp3 | library mp3 ~320 kbps | Genuine 320 kbps | Genuine 320 kbps | 20.2/20.19 |
| _sources/mp3_lavf_vbr_claypool.mp3 | library mp3 ~275 kbps | Genuine ~275 kbps | Genuine ~275 kbps | 19.64/19.66 |
| _sources/mp3_vbr_nolame_48k_tomwaits.mp3 | library mp3 ~262 kbps | Genuine ~262 kbps | Genuine ~262 kbps | 21.6/21.55 |
| _sources/mp3_vbr_nolame_breeders.mp3 | library mp3 ~201 kbps | Genuine 201 kbps | Genuine 201 kbps | 18.25/22.05 |
| _sources/m4a_itunes10_electronic_chemical.m4a | library aac ~256 kbps | Genuine ~256 kbps | Genuine ~256 kbps | 20.0/19.98 |
| _sources/m4a_itunes9_folk_rthompson.m4a | library aac ~192 kbps | Genuine 192 kbps | Genuine 192 kbps | 18.28/18.39 |
| _sources/m4a_store_rock_dsotm_covers.m4a | library aac ~256 kbps | Genuine ~256 kbps | Genuine ~256 kbps | 22.05/22.05 |
| _sources/m4a_store_rock_lissie.m4a | library aac ~256 kbps | Genuine ~256 kbps | Genuine ~256 kbps | 20.39/22.05 |
| _sources/flac_ambient_vollenweider.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Fake FLAC (Transcoded from ~320k MP3) | 20.62/20.62 |
| _sources/flac_cd24bit_extremoduro.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_choral_faure.flac | library flac (full track) | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Band-Limited Master) | 11.11/20.31 |
| _sources/flac_choral_guerrero.flac | library flac (full track) | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) | 15.71/16.16 |
| _sources/flac_electronic_air.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) | 20.67/20.73 |
| _sources/flac_electronic_depechemode.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_guitar_atkins_knopfler.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) | 20.82/20.82 |
| _sources/flac_hires48k24_rigoberta.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.04/22.03 |
| _sources/flac_hires96k24_panic_live.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.62/22.43 |
| _sources/flac_historic_bechet.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) | 18.93/18.94 |
| _sources/flac_historic_canaro.flac | library flac (full track) | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) | 13.96/13.94 |
| _sources/flac_historic_lesteryoung.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_jazz_haden.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_jazz_mingus.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) | 20.51/20.53 |
| _sources/flac_metal_theocean.flac | library flac (full track) | Genuine Lossless (Band-Limited Master) | Genuine Lossless (Band-Limited Master) | 19.5/20.11 |
| _sources/flac_newage_douglas.flac | library flac (full track) | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) | 10.27/10.7 |
| _sources/flac_orchestral_holst.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_piano_montoliu.flac | library flac (full track) | Genuine Lossless (Acoustic / Warm Master) | Genuine Lossless (Acoustic / Warm Master) | 8.56/9.43 |
| _sources/flac_pop_rosalia.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |
| _sources/flac_rock_greenday.flac | library flac (full track) | Genuine Lossless | Genuine Lossless | 22.05/22.05 |

Album-consistency changed 0 fast verdicts: none
