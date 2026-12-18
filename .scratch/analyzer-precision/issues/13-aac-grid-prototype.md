# Prototype the AAC-grid variant

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 04

## Question

Does the same **Grid Contrast** on the AAC filterbank catch the AAC **Transcodes** that no **Cutoff** rule can reach? Those are FFmpeg AAC 256 → FLAC (0/22 caught today) and the iTunes Store AAC at 20.7 kHz that passes the smooth-lowpass veto.

- **Filterbank:** a 2048-point MDCT with hop 1024, sine and KBD (α = 4) windows, long blocks only, at offsets 0–1023. Take the counting, clip-free stretch picking and window combination from [Prototype the MP3-grid quantisation feature](04-mp3-grid-prototype.md).
- **Data:** run on `corpus/` and `corpus_holdout/`. Report:
  - genuine lossless against `aac 128/256 -> flac` and library AAC → FLAC;
  - Opus transcodes, which must stay ungraded;
  - the short and quiet files;
  - the runtime on top of the MP3 scan.
- **Noise-shaped dither:** `trueflac` reports it hides Apple AAC. Check whether any corpus AAC chain uses it.

Done when the human has seen the separation tables and decided whether it joins the MP3 rule in `core/`, and with which threshold.

**After the hole bound (2026-12-17):** Winston fromaac256 → FLAC is now Genuine (it was Suspicious only because its band was too quiet to measure). Its holes match its master's (hf 0.90, ratio 0.93), so only an AAC grid can catch it. Vangelis fromaac256 became Fake through the bound (fast). See [Replace the measurable-band gate with a confidence bound](05-hole-confidence-gate.md).

## Resolution

Resolved 2026-12-18 on the desktop. Measurements: [13-aac-grid-findings.md](../assets/13-aac-grid-findings.md). Per-file data: [13-aac-grid-corpora.csv](../assets/13-aac-grid-corpora.csv). Throwaway scripts: `tests/proto_aac_grid.py` (the scan), `tests/proto_aac_grid_report.py` (the tables) and `tests/proto_aac_grid_dither.py` (the dither check).

**The AAC Grid Contrast catches AAC Transcodes.** It is the MP3 feature on a 2048-point MDCT at hop 1024, every offset 0–1023, k = 2 and min(L+R, M+S).

- **Window shapes:** both are needed. FFmpeg's AAC encoder uses KBD (α = 4) and iTunes uses sine, and each shape misses the other encoder's grid.
- **Width:** the dip is exactly one sample wide.

**Budget config** (fast mode):

1. Pick one loudest, nearly clip-free stretch per window. The score is energy × clip-free share⁴.
2. Search 1 frame at all 1024 offsets on the mid channel, both shapes, on every window, and sum the curves on absolute offsets.
3. Candidates are the 3 best of the sum plus each window's best, per shape.
4. Confirm each candidate ±16 with min(LR, MS) on the next 2 frames of every window, and take z from the confirm frames only.

The DCT-IV is computed via TDAC folding and `scipy.fft.dct(type=4)`. The cost is ~0.10–0.13 s fast on the desktop, about 0.75 × the MP3 scan.

**Measured margins** (budget config, both tuning corpora):

| class | n | z |
|---|---|---|
| genuine lossless (incl. ALAC, 24-bit, hi-res) | 92 | max **1.77** (Horowitz) |
| genuine short excerpts | 46 | max **1.97** |
| MP3 → lossless / Opus → lossless | 359 / 68 | max **2.51** / **1.56** |
| FFmpeg AAC 128 / 256 → lossless | 32 / 23 | min **29.2** / **22.6** |
| library AAC → lossless | 5 | 32–76; Metheny **3.27** (deep 5.72) |

- **Metheny:** a quiet live iTunes file whose grid is weak even at full quality (5.97). It is the only AAC fake below 20.
- **Search-only variant:** without the confirm pass, genuine short files reach 5.9. Rejected.
- **AAC containers:** they show their own grid (up to z 75), so the rule stays on lossless containers.
- **Noise-shaped dither:** no corpus chain uses it (the builder writes TPDF). Re-quantising the AAC sources with 5-tap E-weighted shaping keeps 9 of 12 grids at z ≥ 21. Piaf drops to 6.5 and Leftfield and Metheny lose theirs, so a missing grid can never clear a verdict.

**Decided with the human:**

- **Same rule as the MP3 grid, on lossless containers:**
  - AAC grid z ≥ 6 → Fake "Transcoded from AAC", whatever the **Cutoff**;
  - 4 ≤ z < 6 turns a Genuine verdict into Suspicious;
  - a missing grid never clears anything.
  - Projected: `corpus/` unchanged. `corpus_holdout/` goes 839 → **862** in fast and deep, through the 22 FFmpeg AAC 256 → FLAC fakes that fail today (incl. Winston) plus Paula Cole's iTunes AAC → FLAC. No ok file is lost, and no genuine file reaches 4.
- **Deep mode:** search only the **3 loudest** windows and confirm on all 8, for ~+12 % deep (desktop 0.22 s against 0.46 s for all 8). The map's deep total then lands near +32 % against the +30 % budget. The human accepted this, to be re-measured on the laptop at the build. Metheny then stays a miss in deep as well.
- **Build:** a separate task ticket, [Build the AAC-grid rule into core/](18-build-aac-grid-rule.md).
