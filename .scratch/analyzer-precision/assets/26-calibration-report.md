# Calibration prototype

### A. Verdict paths on the tuning corpora (corpus/ + corpus_holdout/, both modes)

Right = Fake on a fake, Genuine on a genuine; for Suspicious paths `right` is the share of fakes. The CIs are 95 % Wilson intervals over rows and over distinct sources (a source counts as wrong if any of its rows is).

| family | cat | verdict | conf | n | sources | fakes | genuines | right | CI rows | wrong sources | CI sources |
|---|---|---|---|---|---|---|---|---|---|---|---|
| lossless | fake | Fake <C> (Transcoded from ~#k lossy) | 0.94 | 261 | 44 | 261 | 0 | 1.000 | 0.99–1.00 | 0 | 0.92–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.88 | 257 | 39 | 257 | 0 | 1.000 | 0.99–1.00 | 0 | 0.91–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.98 | 195 | 38 | 195 | 0 | 1.000 | 0.98–1.00 | 0 | 0.91–1.00 |
| lossless | fake | Fake <C> (Transcoded from lossy, # kHz codec edge) | 0.85 | 83 | 19 | 83 | 0 | 1.000 | 0.96–1.00 | 0 | 0.83–1.00 |
| lossless | fake | Fake <C> (Transcoded from MP3) | 0.95 | 65 | 21 | 65 | 0 | 1.000 | 0.94–1.00 | 0 | 0.85–1.00 |
| lossless | fake | Fake <C> (Transcoded from AAC) | 0.95 | 46 | 23 | 46 | 0 | 1.000 | 0.92–1.00 | 0 | 0.86–1.00 |
| lossless | fake | Fake <C> (Transcoded from high-bitrate MP3) | 0.80 | 33 | 11 | 33 | 0 | 1.000 | 0.90–1.00 | 0 | 0.74–1.00 |
| lossless | fake | Fake <C> (Transcoded from lossy, lowpass # kHz) | 0.82 | 21 | 3 | 21 | 0 | 1.000 | 0.85–1.00 | 0 | 0.44–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k lossy) | 0.98 | 7 | 4 | 7 | 0 | 1.000 | 0.65–1.00 | 0 | 0.51–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.86 | 2 | 2 | 2 | 0 | 1.000 | 0.34–1.00 | 0 | 0.34–1.00 |
| lossless | genuine | Genuine Lossless | 0.96 | 157 | 18 | 0 | 157 | 1.000 | 0.98–1.00 | 0 | 0.82–1.00 |
| lossless | genuine | Genuine Lossless (Acoustic / Warm Master) | 0.85 | 60 | 11 | 2 | 58 | 0.967 | 0.89–0.99 | 1 | 0.62–0.98 |
| lossless | genuine | Genuine Lossless (Band-Limited Master) | 0.75 | 43 | 7 | 0 | 43 | 1.000 | 0.92–1.00 | 0 | 0.65–1.00 |
| lossless | genuine | Genuine Lossless (Band-Limited Master) | 0.88 | 30 | 7 | 0 | 30 | 1.000 | 0.89–1.00 | 0 | 0.65–1.00 |
| lossless | suspicious | Suspicious Lossless (Band-Limited Master or ~#k Transcode?) | 0.60 | 4 | 1 | 0 | 4 | 0.000 | 0.00–0.49 | 1 | 0.00–0.79 |
| lossless | suspicious | Suspicious <C> (~#k Transcode?) | 0.65 | 2 | 1 | 2 | 0 | 1.000 | 0.34–1.00 | 0 | 0.21–1.00 |
| lossless | suspicious | Suspicious Lossless (~#k Transcode?) | 0.78 | 2 | 1 | 0 | 2 | 0.000 | 0.00–0.66 | 1 | 0.00–0.79 |
| lossy-other | genuine | Genuine ~# kbps | 0.88 | 46 | 23 | 0 | 46 | 1.000 | 0.92–1.00 | 0 | 0.86–1.00 |
| mp3 | fake | Upscaled MP3 (re-encoded from a coarser MP3) | 0.92 | 203 | 30 | 203 | 0 | 1.000 | 0.98–1.00 | 0 | 0.89–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.96 | 153 | 35 | 153 | 0 | 1.000 | 0.98–1.00 | 0 | 0.90–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.90 | 70 | 35 | 70 | 0 | 1.000 | 0.95–1.00 | 0 | 0.90–1.00 |
| mp3 | fake | Upscaled Lossy (Fake #k from ~#k) | 0.86 | 60 | 30 | 60 | 0 | 1.000 | 0.94–1.00 | 0 | 0.89–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.75 | 35 | 16 | 35 | 0 | 1.000 | 0.90–1.00 | 0 | 0.81–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k VBR from ~#k) | 0.88 | 22 | 11 | 22 | 0 | 1.000 | 0.85–1.00 | 0 | 0.74–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.86 | 6 | 3 | 6 | 0 | 1.000 | 0.61–1.00 | 0 | 0.44–1.00 |
| mp3 | fake | Upscaled Lossy (Fake #k from ~#-#k) | 0.82 | 5 | 3 | 5 | 0 | 1.000 | 0.57–1.00 | 0 | 0.44–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#-#k VBR) | 0.75 | 2 | 1 | 2 | 0 | 1.000 | 0.34–1.00 | 0 | 0.21–1.00 |
| mp3 | genuine | Genuine # kbps | 0.90 | 207 | 33 | 6 | 201 | 0.971 | 0.94–0.99 | 2 | 0.80–0.98 |
| mp3 | genuine | Genuine # kbps | 0.92 | 118 | 34 | 4 | 114 | 0.966 | 0.92–0.99 | 2 | 0.81–0.98 |
| mp3 | genuine | Genuine ~# kbps | 0.88 | 104 | 34 | 4 | 100 | 0.962 | 0.91–0.98 | 2 | 0.81–0.98 |
| mp3 | genuine | Genuine ~# kbps | 0.80 | 18 | 10 | 0 | 18 | 1.000 | 0.82–1.00 | 0 | 0.72–1.00 |
| mp3 | suspicious | Suspicious <C> (~#k VBR, cutoff # kHz) | 0.60 | 1 | 1 | 0 | 1 | 0.000 | 0.00–0.79 | 1 | 0.00–0.79 |

Per family: what a genuine file and a fake file get (rows; 95 % Wilson CI on the error rates), and the precision of a Fake verdict if 10 % / 30 % of the family's files were fakes (point, and with the false-alarm rate at its upper bound).

| family | genuine rows | → Fake | → Suspicious | fake rows | → Genuine | → Suspicious | Fake precision @10 % | @30 % |
|---|---|---|---|---|---|---|---|---|
| lossless | 294 | 0 (≤ 0.013) | 6 | 974 | 2 (≤ 0.007) | 2 | 1.000 (≥ 0.896) | 1.000 (≥ 0.971) |
| lossy-other | 46 | 0 (≤ 0.077) | 0 | 0 | 0 (≤ nan) | 0 | nan (≥ nan) | nan (≥ nan) |
| mp3 | 434 | 0 (≤ 0.009) | 1 | 570 | 14 (≤ 0.041) | 0 | 1.000 (≥ 0.925) | 1.000 (≥ 0.979) |

### A. Verdict paths on corpus_final/ (report only)

Right = Fake on a fake, Genuine on a genuine; for Suspicious paths `right` is the share of fakes. The CIs are 95 % Wilson intervals over rows and over distinct sources (a source counts as wrong if any of its rows is).

| family | cat | verdict | conf | n | sources | fakes | genuines | right | CI rows | wrong sources | CI sources |
|---|---|---|---|---|---|---|---|---|---|---|---|
| lossless | fake | Fake <C> (Transcoded from ~#k lossy) | 0.94 | 130 | 17 | 128 | 2 | 0.985 | 0.95–1.00 | 1 | 0.73–0.99 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.88 | 98 | 18 | 98 | 0 | 1.000 | 0.96–1.00 | 0 | 0.82–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.98 | 95 | 16 | 95 | 0 | 1.000 | 0.96–1.00 | 0 | 0.81–1.00 |
| lossless | fake | Fake <C> (Transcoded from MP3) | 0.95 | 16 | 5 | 16 | 0 | 1.000 | 0.81–1.00 | 0 | 0.57–1.00 |
| lossless | fake | Fake <C> (Transcoded from ~#k MP3) | 0.86 | 9 | 3 | 9 | 0 | 1.000 | 0.70–1.00 | 0 | 0.44–1.00 |
| lossless | fake | Fake <C> (Transcoded from high-bitrate MP3) | 0.80 | 3 | 3 | 3 | 0 | 1.000 | 0.44–1.00 | 0 | 0.44–1.00 |
| lossless | fake | Fake <C> (Transcoded from lossy, # kHz codec edge) | 0.85 | 3 | 1 | 3 | 0 | 1.000 | 0.44–1.00 | 0 | 0.21–1.00 |
| lossless | genuine | Genuine Lossless | 0.96 | 58 | 8 | 0 | 58 | 1.000 | 0.94–1.00 | 0 | 0.68–1.00 |
| lossless | genuine | Genuine Lossless (Band-Limited Master) | 0.88 | 24 | 4 | 0 | 24 | 1.000 | 0.86–1.00 | 0 | 0.51–1.00 |
| lossless | genuine | Genuine Lossless (Band-Limited Master) | 0.75 | 14 | 3 | 0 | 14 | 1.000 | 0.78–1.00 | 0 | 0.44–1.00 |
| lossless | genuine | Genuine Lossless (Acoustic / Warm Master) | 0.85 | 10 | 2 | 0 | 10 | 1.000 | 0.72–1.00 | 0 | 0.34–1.00 |
| lossless | suspicious | Suspicious <C> (Band-Limited Master or ~#-#k Transcode?) | 0.60 | 6 | 1 | 0 | 6 | 0.000 | 0.00–0.39 | 1 | 0.00–0.79 |
| lossless | suspicious | Suspicious Lossless (Band-Limited Master or ~#k Transcode?) | 0.60 | 6 | 1 | 0 | 6 | 0.000 | 0.00–0.39 | 1 | 0.00–0.79 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.96 | 72 | 16 | 72 | 0 | 1.000 | 0.95–1.00 | 0 | 0.81–1.00 |
| mp3 | fake | Upscaled MP3 (re-encoded from a coarser MP3) | 0.92 | 71 | 14 | 71 | 0 | 1.000 | 0.95–1.00 | 0 | 0.78–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.90 | 32 | 16 | 32 | 0 | 1.000 | 0.89–1.00 | 0 | 0.81–1.00 |
| mp3 | fake | Upscaled Lossy (Fake #k from ~#k) | 0.86 | 28 | 14 | 28 | 0 | 1.000 | 0.88–1.00 | 0 | 0.78–1.00 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.75 | 8 | 4 | 3 | 5 | 0.375 | 0.14–0.69 | 2 | 0.15–0.85 |
| mp3 | fake | Upscaled MP3 (Fake #k from ~#k) | 0.86 | 2 | 1 | 0 | 2 | 0.000 | 0.00–0.66 | 1 | 0.00–0.79 |
| mp3 | genuine | Genuine # kbps | 0.90 | 84 | 14 | 0 | 84 | 1.000 | 0.96–1.00 | 0 | 0.78–1.00 |
| mp3 | genuine | Genuine # kbps | 0.92 | 55 | 15 | 4 | 51 | 0.927 | 0.83–0.97 | 2 | 0.62–0.96 |
| mp3 | genuine | Genuine ~# kbps | 0.88 | 46 | 14 | 2 | 44 | 0.957 | 0.85–0.99 | 1 | 0.69–0.99 |
| mp3 | genuine | Genuine ~# kbps | 0.80 | 10 | 5 | 0 | 10 | 1.000 | 0.72–1.00 | 0 | 0.57–1.00 |
| mp3 | suspicious | Suspicious # kbps (# kHz Cliff) | 0.60 | 2 | 1 | 2 | 0 | 1.000 | 0.34–1.00 | 0 | 0.21–1.00 |

Per family: what a genuine file and a fake file get (rows; 95 % Wilson CI on the error rates), and the precision of a Fake verdict if 10 % / 30 % of the family's files were fakes (point, and with the false-alarm rate at its upper bound).

| family | genuine rows | → Fake | → Suspicious | fake rows | → Genuine | → Suspicious | Fake precision @10 % | @30 % |
|---|---|---|---|---|---|---|---|---|
| lossless | 120 | 2 (≤ 0.059) | 12 | 352 | 0 (≤ 0.011) | 0 | 0.870 (≥ 0.654) | 0.963 (≥ 0.879) |
| mp3 | 196 | 7 (≤ 0.072) | 0 | 214 | 6 (≤ 0.060) | 2 | 0.750 (≥ 0.598) | 0.920 (≥ 0.852) |

### B. Thresholds on the tuning corpora

**MP3 grid (lossless)** (`grid_z`, fake if >=; 294 genuine, 718 relevant fake rows) — relevant fakes: MP3 sources
- genuine max 1.79 (p99 1.75); fake min 0.2, p05 13.3, median 35.2
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 1.79) loses 6/718
- at 4: 0 genuine on the fake side, 8/718 relevant fakes on the genuine side
- at 6: 0 genuine on the fake side, 9/718 relevant fakes on the genuine side

**AAC grid (lossless)** (`aac_z`, fake if >=; 294 genuine, 120 relevant fake rows) — relevant fakes: AAC sources
- genuine max 1.97 (p99 1.92); fake min 0.57, p05 24.8, median 49.6
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 1.97) loses 1/120
- at 4: 0 genuine on the fake side, 2/120 relevant fakes on the genuine side
- at 6: 0 genuine on the fake side, 2/120 relevant fakes on the genuine side

**Brickwall Fake 0.98 (lossless)** (`cutoff_khz`, fake if <=; 49 genuine, 835 relevant fake rows)
- genuine min 20.1 (p01 20.1); fake max 21.3, p95 20.3, median 19.4
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 20.1) loses 228/835
- at 16.8: 0 genuine on the fake side, 633/835 relevant fakes on the genuine side

**Veto hole bound, 19.6–20.85 kHz brickwall** (`hf_upper`, fake if >=; 49 genuine, 375 relevant fake rows)
- genuine max 0.95 (p99 0.95); fake min 0.41, p05 0.777, median 1.43
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 0.95) loses 61/375
- at 1.3: 0 genuine on the fake side, 157/375 relevant fakes on the genuine side

**Veto ratio bound, 19.6–20.85 kHz brickwall** (`ratio_upper`, fake if >=; 49 genuine, 375 relevant fake rows)
- genuine max 1.84 (p99 1.84); fake min 0.65, p05 0.94, median 1.65
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 1.84) loses 203/375
- at 1.45: 6 genuine on the fake side, 143/375 relevant fakes on the genuine side

**Veto slope, 19.6–19.8 kHz brickwall** (`slope`, fake if >=; 0 genuine, 8 relevant fake rows)
- genuine max nan (p99 nan); fake min 30.1, p05 30.4, median 72.5
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond nan) loses 0/8
- at 60: 0 genuine on the fake side, 2/8 relevant fakes on the genuine side

**Veto slope, > 20.85 kHz brickwall** (`slope`, fake if >=; 0 genuine, 3 relevant fake rows)
- genuine max nan (p99 nan); fake min 12.1, p05 12.4, median 15.6
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond nan) loses 0/3
- at 60: 0 genuine on the fake side, 2/3 relevant fakes on the genuine side

**Codec holes, full band (hf ≥ 1.5 %)** (`ratio`, fake if >=; 0 genuine, 35 relevant fake rows)
- genuine max nan (p99 nan); fake min 0.95, p05 1.95, median 3.12
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond nan) loses 0/35
- at 2: 0 genuine on the fake side, 2/35 relevant fakes on the genuine side

**Noise-floor step (lossless, no brickwall)** (`floor_step_khz`, fake if <=; 0 genuine, 27 relevant fake rows)
- genuine min nan (p01 nan); fake max 19.9, p95 19.9, median 17.4
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond nan) loses 0/27
- at 19.6: 0 genuine on the fake side, 6/27 relevant fakes on the genuine side

**Codec edge (steady edges on lossless)**: Fake window 20.02–20.12, Suspicious 19.98–20.02 kHz
- genuine: 12 steady edges, 2 at 19.9–20.25 kHz: 20.214, 20.214
- fake: 316 steady edges, 279 at 19.9–20.25 kHz: 19.961, 19.961, 19.961, 19.972, 19.994, 19.994, 19.999, 19.999, 20.004, 20.004, 20.004, 20.004, 20.015, 20.015, 20.020, 20.020, 20.026, 20.026, 20.026, 20.027, 20.027, 20.031, 20.031, 20.031, 20.031, 20.031, 20.031, 20.031, 20.033, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037, 20.037 …

**MP3 lattice (MP3, ≥ 100 eligible bands)** (`lattice_hit`, fake if >=; 398 genuine, 507 relevant fake rows) — relevant fakes: Upscales
- genuine max 0.0415 (p99 0.0312); fake min 0.0088, p05 0.0172, median 0.383
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 0.0415) loses 63/507
- at 0.1: 0 genuine on the fake side, 80/507 relevant fakes on the genuine side

**320k cliff (MP3 ≥ 300 kbps, brickwall)** (`cutoff_khz`, fake if <=; 114 genuine, 332 relevant fake rows)
- genuine min 19.8 (p01 20); fake max 20.2, p95 19.6, median 17.3
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.8) loses 16/332
- at 16.8: 0 genuine on the fake side, 179/332 relevant fakes on the genuine side
- at 18.95: 0 genuine on the fake side, 27/332 relevant fakes on the genuine side
- at 19.4: 0 genuine on the fake side, 25/332 relevant fakes on the genuine side
- at 19.8: 0 genuine on the fake side, 16/332 relevant fakes on the genuine side

**320k CBR 44.1 kHz cliff** (`cutoff_khz`, fake if <=; 106 genuine, 314 relevant fake rows)
- genuine min 19.8 (p01 20); fake max 20.2, p95 19.8, median 17.2
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.8) loses 16/314
- at 18.95: 0 genuine on the fake side, 25/314 relevant fakes on the genuine side
- at 19.4: 0 genuine on the fake side, 25/314 relevant fakes on the genuine side
- at 19.8: 0 genuine on the fake side, 16/314 relevant fakes on the genuine side

**320k median cliff (MP3 ≥ 300 kbps)** (`bw_p50_khz`, fake if <=; 113 genuine, 306 relevant fake rows)
- genuine min 18.9 (p01 18.9); fake max 20.2, p95 18.8, median 16.1
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 18.9) loses 9/306
- at 17.5: 0 genuine on the fake side, 62/306 relevant fakes on the genuine side

**256k CBR cliff (MP3 240–300 kbps CBR, brickwall)** (`cutoff_khz`, fake if <=; 64 genuine, 80 relevant fake rows)
- genuine min 19.1 (p01 19.1); fake max 19.5, p95 19.5, median 16.7
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.1) loses 6/80
- at 16.8: 0 genuine on the fake side, 12/80 relevant fakes on the genuine side
- at 19: 0 genuine on the fake side, 6/80 relevant fakes on the genuine side

### B. Thresholds on corpus_final/ (report only)

**MP3 grid (lossless)** (`grid_z`, fake if >=; 120 genuine, 324 relevant fake rows) — relevant fakes: MP3 sources
- genuine max 0.82 (p99 0.818); fake min 0.23, p05 23, median 38
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 0.82) loses 2/324
- at 4: 0 genuine on the fake side, 2/324 relevant fakes on the genuine side
- at 6: 0 genuine on the fake side, 2/324 relevant fakes on the genuine side

**AAC grid (lossless)** (`aac_z`, fake if >=; 120 genuine, 28 relevant fake rows) — relevant fakes: AAC sources
- genuine max 1.04 (p99 0.996); fake min 52.1, p05 54.4, median 69.3
- separable: any threshold between 1.04 and 52.1 gives the same split
- at 4: 0 genuine on the fake side, 0/28 relevant fakes on the genuine side
- at 6: 0 genuine on the fake side, 0/28 relevant fakes on the genuine side

**Brickwall Fake 0.98 (lossless)** (`cutoff_khz`, fake if <=; 28 genuine, 342 relevant fake rows)
- genuine min 19.7 (p01 19.7); fake max 21.3, p95 20.4, median 18.8
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.7) loses 126/342
- at 16.8: 0 genuine on the fake side, 247/342 relevant fakes on the genuine side

**Veto hole bound, 19.6–20.85 kHz brickwall** (`hf_upper`, fake if >=; 28 genuine, 123 relevant fake rows)
- genuine max 1.87 (p99 1.87); fake min 0.86, p05 0.98, median 2.52
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 1.87) loses 43/123
- at 1.3: 4 genuine on the fake side, 18/123 relevant fakes on the genuine side

**Veto ratio bound, 19.6–20.85 kHz brickwall** (`ratio_upper`, fake if >=; 28 genuine, 123 relevant fake rows)
- genuine max 8.57 (p99 8.57); fake min 0.89, p05 1.2, median 3.18
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 8.57) loses 122/123
- at 1.45: 2 genuine on the fake side, 15/123 relevant fakes on the genuine side

**Veto slope, 19.6–19.8 kHz brickwall** (`slope`, fake if >=; 8 genuine, 13 relevant fake rows)
- genuine max 41.5 (p99 41.5); fake min 47, p05 47, median 56.5
- separable: any threshold between 41.5 and 47 gives the same split
- at 60: 0 genuine on the fake side, 7/13 relevant fakes on the genuine side

**Veto slope, > 20.85 kHz brickwall** (`slope`, fake if >=; 0 genuine, 9 relevant fake rows)
- genuine max nan (p99 nan); fake min 7, p05 7.2, median 12.1
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond nan) loses 0/9
- at 60: 0 genuine on the fake side, 9/9 relevant fakes on the genuine side

**Codec holes, full band (hf ≥ 1.5 %)** (`ratio`, fake if >=; 0 genuine, 4 relevant fake rows)
- genuine max nan (p99 nan); fake min 1.97, p05 2.3, median 4.47
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond nan) loses 0/4
- at 2: 0 genuine on the fake side, 1/4 relevant fakes on the genuine side

**Noise-floor step (lossless, no brickwall)** (`floor_step_khz`, fake if <=; 0 genuine, 0 relevant fake rows)
- genuine min nan (p01 nan); fake max nan, p95 nan, median nan
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond nan) loses 0/0
- at 19.6: 0 genuine on the fake side, 0/0 relevant fakes on the genuine side

**Codec edge (steady edges on lossless)**: Fake window 20.02–20.12, Suspicious 19.98–20.02 kHz
- genuine: 11 steady edges, 0 at 19.9–20.25 kHz: 
- fake: 74 steady edges, 62 at 19.9–20.25 kHz: 20.031, 20.037, 20.042, 20.042, 20.053, 20.053, 20.053, 20.053, 20.053, 20.053, 20.053, 20.053, 20.064, 20.064, 20.064, 20.064, 20.064, 20.069, 20.069, 20.069, 20.069, 20.074, 20.074, 20.074, 20.080, 20.080, 20.085, 20.085, 20.096, 20.096, 20.096, 20.096, 20.096, 20.096, 20.096, 20.101, 20.101, 20.101, 20.112, 20.112 …

**MP3 lattice (MP3, ≥ 100 eligible bands)** (`lattice_hit`, fake if >=; 191 genuine, 202 relevant fake rows) — relevant fakes: Upscales
- genuine max 0.0362 (p99 0.0253); fake min 0.0078, p05 0.0179, median 0.347
- overlap: the most aggressive threshold with no genuine on the fake side (>= beyond 0.0362) loses 18/202
- at 0.1: 0 genuine on the fake side, 29/202 relevant fakes on the genuine side

**320k cliff (MP3 ≥ 300 kbps, brickwall)** (`cutoff_khz`, fake if <=; 56 genuine, 152 relevant fake rows)
- genuine min 19.8 (p01 19.8); fake max 20.2, p95 19, median 17.3
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.8) loses 4/152
- at 16.8: 0 genuine on the fake side, 80/152 relevant fakes on the genuine side
- at 18.95: 0 genuine on the fake side, 10/152 relevant fakes on the genuine side
- at 19.4: 0 genuine on the fake side, 6/152 relevant fakes on the genuine side
- at 19.8: 5 genuine on the fake side, 4/152 relevant fakes on the genuine side

**320k CBR 44.1 kHz cliff** (`cutoff_khz`, fake if <=; 52 genuine, 142 relevant fake rows)
- genuine min 19.8 (p01 19.8); fake max 20.2, p95 19, median 17.2
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 19.8) loses 4/142
- at 18.95: 0 genuine on the fake side, 8/142 relevant fakes on the genuine side
- at 19.4: 0 genuine on the fake side, 6/142 relevant fakes on the genuine side
- at 19.8: 5 genuine on the fake side, 4/142 relevant fakes on the genuine side

**320k median cliff (MP3 ≥ 300 kbps)** (`bw_p50_khz`, fake if <=; 56 genuine, 152 relevant fake rows)
- genuine min 18.8 (p01 18.8); fake max 20, p95 18.9, median 16.1
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 18.8) loses 11/152
- at 17.5: 0 genuine on the fake side, 21/152 relevant fakes on the genuine side

**256k CBR cliff (MP3 240–300 kbps CBR, brickwall)** (`cutoff_khz`, fake if <=; 28 genuine, 34 relevant fake rows)
- genuine min 18.8 (p01 18.8); fake max 19.5, p95 17.7, median 16.5
- overlap: the most aggressive threshold with no genuine on the fake side (<= beyond 18.8) loses 2/34
- at 16.8: 0 genuine on the fake side, 2/34 relevant fakes on the genuine side
- at 19: 2 genuine on the fake side, 2/34 relevant fakes on the genuine side

### C. Depth-3 tree and logistic regression (Fake vs not Fake)

**lossless** — 1268 train rows (974 fake), 472 test rows (352 fake). Shipped rules, Fake vs not: train 0.997, test 0.996.

Tree (unweighted): train 0.989, test 0.960 (19 genuine test rows called fake)
```
slope_p50 ≤ 15.4:
    grid_z ≤ 2.75:
        aac_z ≤ 2.62:
            → P(fake) 0.00 (1 fake of 259)
        aac_z > 2.62:
            → P(fake) 1.00 (40 fake of 40)
    grid_z > 2.75:
        → P(fake) 1.00 (59 fake of 59)
slope_p50 > 15.4:
    hf_holes ≤ 0.78:
        grid_z ≤ 0.71:
            → P(fake) 0.24 (11 fake of 45)
        grid_z > 0.71:
            → P(fake) 1.00 (61 fake of 61)
    hf_holes > 0.78:
        hf_holes ≤ 0.82:
            → P(fake) 0.88 (14 fake of 16)
        hf_holes > 0.82:
            → P(fake) 1.00 (788 fake of 788)
```

Tree (genuine errors ×5): train 0.986, test 0.970 (14 genuine test rows called fake)
```
slope ≤ 36.3:
    grid_z ≤ 1.79:
        aac_z ≤ 2.62:
            → P(fake) 0.01 (17 fake of 307)
        aac_z > 2.62:
            → P(fake) 1.00 (58 fake of 58)
    grid_z > 1.79:
        → P(fake) 1.00 (140 fake of 140)
slope > 36.3:
    bw_p50_khz ≤ 20.5:
        → P(fake) 1.00 (753 fake of 753)
    bw_p50_khz > 20.5:
        slope ≤ 42.8:
            → P(fake) 1.00 (5 fake of 5)
        slope > 42.8:
            → P(fake) 0.05 (1 fake of 5)
```

Logistic regression (standardised, L2): train 0.995, test 0.983. Largest weights: aac_z +2.99, grid_z +2.93, edge_drop_db +1.52, slope_p50 +1.20, floor_step_khz +0.96, hf_holes +0.96

**mp3** — 1004 train rows (570 fake), 410 test rows (214 fake). Shipped rules, Fake vs not: train 0.986, test 0.963.

Tree (unweighted): train 0.929, test 0.951 (0 genuine test rows called fake)
```
lattice_hit ≤ 0.0447:
    cutoff_khz ≤ 16:
        kbps ≤ 160:
            → P(fake) 0.00 (0 fake of 8)
        kbps > 160:
            → P(fake) 1.00 (25 fake of 25)
    cutoff_khz > 16:
        kbps ≤ 256:
            → P(fake) 0.00 (0 fake of 225)
        kbps > 256:
            → P(fake) 0.26 (68 fake of 266)
lattice_hit > 0.0447:
    lattice_hit ≤ 0.0693:
        → P(fake) 0.62 (5 fake of 8)
    lattice_hit > 0.0693:
        → P(fake) 1.00 (472 fake of 472)
```

Tree (genuine errors ×5): train 0.929, test 0.951 (0 genuine test rows called fake)
```
lattice_hit ≤ 0.0767:
    cutoff_khz ≤ 15.7:
        kbps ≤ 175:
            → P(fake) 0.00 (0 fake of 6)
        kbps > 175:
            → P(fake) 1.00 (23 fake of 23)
    cutoff_khz > 15.7:
        lattice_hit ≤ 0.0529:
            → P(fake) 0.03 (70 fake of 497)
        lattice_hit > 0.0529:
            → P(fake) 0.58 (7 fake of 8)
lattice_hit > 0.0767:
    → P(fake) 1.00 (470 fake of 470)
```

Logistic regression (standardised, L2): train 0.966, test 0.959. Largest weights: lattice_hit +3.43, kbps +2.91, cutoff_khz -1.92, brickwall +1.15, ref_holes +1.02, bw_p50_khz -0.48

