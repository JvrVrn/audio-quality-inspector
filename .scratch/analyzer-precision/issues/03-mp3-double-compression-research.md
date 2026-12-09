# How published methods detect an earlier MP3 encode

Type: research
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

What do published methods measure to detect that decoded audio once went through an MP3 encoder? Cover MP3 double-compression and compression-history detection, the "fake quality" MP3 literature, and any open-source implementations. For each method, find:

- the feature: small-MDCT-coefficient statistics, quantisation-step clustering, Benford-like distributions, frame-offset search, …;
- whether it needs the MP3 bitstream or works on decoded PCM, which is our case for **Transcodes**;
- how it behaves on quiet material and after 16-bit dither;
- reported accuracy at 128–320 kbps and for MP3 → MP3 **Upscales**;
- the compute cost, and how the frame offset is found;
- whether it carries over to AAC.

Done when a findings file exists, with sources linked, that recommends which feature to prototype first in ticket 04.

## Resolution

Resolved 2026-12-09. Findings: `.scratch/analyzer-precision/research/mp3-double-compression.md` on the throwaway branch `research/mp3-double-compression` (commit 2579aaa, pushed, never merged).

- **Prototype first:** a **grid contrast** from an active-coefficient count on the exact MP3 layer-III analysis filterbank (polyphase + 18-line MDCT + alias butterflies, long blocks only). It counts coefficients above k·σ of 16-bit rounding noise (k = 2 and 4) at each offset 0–575, on L/R and M/S. The best offset is scored as a robust z against its ±16 neighbours. This is the NAC idea (Yang, Qu & Huang 2008) as refined by the open-source `choon` and `trueflac` and by Derrien's Lossless Audio Checker. It is the only family that works on decoded PCM, ignores the **Cutoff**, and is reported to survive 16-bit dither at 128–320 kbps and V0.
- **Not first:** a plain 1152-sample MDCT (Kim & Rafii 2018) can locate a grid but doesn't reproduce the zeros, so a count loses contrast. The bitstream "fake-quality MP3" methods (Yang/Shi/Huang 2009, Qiao 2013, Bianchi 2014) cover only **Upscales**, and none was tested with 256/320 as the second bitrate.
- **Needs:** a stereo decode, because `core/decoder.py` down-mixes to mono. A loudness gate with a fall-back to **Inconclusive**. Per-band counts, so music that ends at ~6 kHz can show contrast in its low band.
- **Risks:**
  - 320 → FLAC is the weakest case in every source (Kim & Rafii 0.9; `trueflac` 21/22).
  - Resampled chains lose the grid entirely.
  - Runtime is estimated at 0.05–0.2 s per channel for a 2 s search, near the 0.3 s fast-mode budget, and not yet measured.
- **Upscales:** inferred from LAME's delay constants and not measured. A gapless LAME → LAME chain puts both grids at the same phase, so a second grid at a non-zero offset may never appear. The fallback is a bitstream ±1 / histogram test on the container's own grid. That is a second prototype, and the only route to the CBR **Band-Limited Master** false hits.
- **AAC:** the same scheme carries over (1024 hop, 2048 window; Korycki 2014, Kim & Rafii AAC 1.0).
