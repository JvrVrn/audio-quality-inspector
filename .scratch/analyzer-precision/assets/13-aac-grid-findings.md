# AAC Grid Contrast: prototype findings

Ticket: [Prototype the AAC-grid variant](../issues/13-aac-grid-prototype.md). Desktop, 2026-12-18.

Scripts (throwaway, under `tests/`):

- `proto_aac_grid.py`: the scan. `--file` for one track, or the corpora with `AAC_B4=1,2,3` (budget config) or no env (full-quality config).
- `proto_aac_grid_report.py`: the separation tables.
- `proto_aac_grid_dither.py`: the noise-shaped dither check.

Per-file values: [13-aac-grid-corpora.csv](13-aac-grid-corpora.csv) (1,160 files from both tuning corpora, `_sources` excluded).

## The feature

It works like the MP3 **Grid Contrast**, on the AAC long-block filterbank:

- **Transform:** a 2048-point MDCT at hop 1024, at every offset 0–1023.
- **Window shapes:** two. FFmpeg's encoder uses the **KBD** (α = 4) window and Apple/iTunes uses the **sine** window. Each shape scores z ≈ 1–5 on the other encoder's files, so both are needed: Krall 256 gets KBD 50 / sine 1.6, and Paula Cole gets sine 41 / KBD 1.3.
- **Statistic:** the count of coefficients above 2 × the 16-bit rounding noise, as min(L+R, M+S) per frame. The z is robust, against the ±16 neighbouring offsets.
- **Why it works:** the MDCT with a Princen-Bradley window is an orthogonal lapped transform. At the encoder's phase, decoded audio re-analyses into the quantised spectrum, so the coefficients the encoder zeroed come back as rounding noise.
- **The dip is one sample wide.** Neighbouring offsets don't show it at all (Krall 256: 1524 at the grid against 2019–2029 at ±1…±8), so no coarse-to-fine offset search is possible.
- **Where the grid lands:** all FFmpeg chains sit at offset 0, because the decoder strips the priming. The iTunes files sit at 263, 468, 672 and 103.

## Separation (z)

The full-quality config searches 3 × 0.25 s at all offsets, both shapes. The **budget** config, sized for fast mode, works like this:

1. One loudest, nearly clip-free stretch per window.
2. A search of 1 frame per offset on the **mid channel (L+R)**, both shapes, on every window. The curves are summed on absolute offsets.
3. Candidates: the 3 best offsets of the sum plus each window's best, per shape.
4. A confirm pass with min(LR, MS) on the next 2 frames of every window, at each candidate ±16. The z uses **only the confirm frames**, so the search frame's selection bias is gone.

| class | n | full quality, max / min | **budget fast** | budget deep (8 windows) | budget deep (search 3 of 8) |
|---|---|---|---|---|---|
| genuine lossless (FLAC/WAV/ALAC, incl. 24-bit and hi-res) | 92 | max 1.25 | **max 1.77** | max 1.27 | max 1.12 |
| genuine short excerpts (6–12 s) | 46 | max 2.05 | **max 1.97** | max 1.97 | max 1.97 |
| synthetic not-fake (quiet −48 dB, sines, 9 kHz roll-off) | 3 | max 2.53 | **max 1.69** | max 1.51 | — |
| MP3 → lossless (incl. short) | 359 | max 2.38 | **max 2.51** | max 2.51 | max 2.51 |
| Opus → lossless (must stay ungraded) | 68 | max 1.22 | **max 1.56** | max 1.49 | max 1.49 |
| FFmpeg AAC 128 → lossless | 32 | min 31.4 | **min 29.2** | min 26.7 | min 26.7 |
| FFmpeg AAC 256 → lossless | 23 | min 20.1 | **min 22.6** | min 22.4 | min 22.4 |
| library (iTunes/Nero) AAC → lossless | 5 | min 5.97 | **min 3.27** | min 5.72 | min 0.57 |

- The hardest genuine files are Horowitz (1.77, fast), Django ALAC (1.47) and Robert Johnson (1.32). Among short files the top is Garbarek 12 s (1.97).
- **Library AAC → FLAC**, budget fast: Neil Young 76.1, Paula Cole 49.6, Zappa 35.1, Leftfield 32.0, and Metheny **3.27**. Metheny is a live recording at −31.5 dB RMS. Its grid is weak even at full quality (5.97, a 3 % count drop against 25 % for FFmpeg 256), and it needs every window's search to be found.
- **AAC containers** (the 23 genuine `aac 256 m4a`) show their own grid, at z up to 75. A rule must stay on lossless containers.
- A **search-only** budget (1 frame, no confirm) is cheaper, 0.06 s, but lets genuine short files reach z 5.9 and genuine lossless 4.7. Rejected.

## What a z ≥ 6 Fake / 4–6 Suspicious rule would change (lossless containers only)

This mirrors the MP3 rule:

- **`corpus/`:** unchanged. Its 9 AAC 128 fakes are already Fake.
- **`corpus_holdout/`:** **839 → 862** in fast and in deep. The 23 gains are 22 FFmpeg `aac 256 -> flac` files that FAIL today, including Winston, and Paula Cole's iTunes AAC → FLAC, which FAILs today as Genuine.
- **Lost:** no ok file. No genuine file reaches 4, so nothing goes Genuine → Suspicious.
- **Metheny:** stays FAIL in fast (3.27). In deep with the 8-window search it is 5.72, which would make it Suspicious.

## Noise-shaped dither

- **In the corpora:** no chain uses noise-shaped dither. `build_corpus.py` writes 16-bit PCM with plain TPDF dither (`_quantize`).
- **The test:** the AAC intermediates and library `.m4a` sources were re-quantised to 16 bits with 5-tap E-weighted error-feedback shaping, and the budget scan was run on them:

| source | round | TPDF | **shaped** |
|---|---|---|---|
| FFmpeg AAC 256: Krall, Winston, Vangelis, Einaudi, R. Johnson | 35–66 | 22–51 | **22–41** |
| FFmpeg AAC 256: Piaf (quiet historic) | 38 | 25 | **6.5** |
| FFmpeg AAC 128: Krall | 103 | 71 | 61 |
| iTunes: Neil Young, Paula Cole, Zappa | 45–86 | 34–64 | **25–54** |
| iTunes: Leftfield | 43 | 30 | **0.7** |
| iTunes: Metheny | 14 | 8 | **1.6** |

- **Effect:** shaping weakens the grid and can erase it (2 of 12 sources). A missing AAC grid therefore must **never** clear a verdict, as with the MP3 grid.
- **The Paula Cole `.m4a`:** decoded straight from the full track it first showed no grid in the budget scan. One window's loudest stretch was a transient passage, probably short blocks. Searching every window, not only the loudest, fixed it (z 46).

## Runtime (desktop, single process, idle)

Scan time only, on top of decode and the MP3 scan, median of 6 lossless files:

| config | fast (3 windows) | deep (8 windows) |
|---|---|---|
| budget, search all windows | **0.10–0.13 s** | 0.46 s |
| budget, search the 3 loudest windows, confirm on all | — | **0.22 s** |
| MP3 grid scan, for comparison | 0.145–0.18 s | 0.34–0.37 s |
| full quality (3 × 0.25 s, both shapes) | ~4.5 s | — |

- **Measured on the desktop**, which runs slower than the laptop the MP3-grid build was timed on. There, the MP3 scan added +0.094 s fast and +20 % deep. Scaled by the ratio measured here (AAC ≈ 0.75 × MP3 fast, 0.6 × MP3 deep with the 3-window search), the AAC scan would add about **+0.07 s fast** and **+12 % deep**.
- **Against the map's budget:** fast stays inside +0.3 s (MP3 0.09 + AAC ~0.07). Deep would reach about **+32 %** with the 3-window search, or about +45 % searching all 8 windows. The budget is +30 %.
- **Speed-ups made in the prototype:** TDAC folding plus scipy's DCT-IV, which matches the float64 MDCT to 6e-8; row gathers from a sliding-window view for all 1024 offsets at once; a mid-channel search; a batched confirm. Skipping the scan when a track is already Fake (for example MP3 grid z ≥ 6) saves time only on fakes.
