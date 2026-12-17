# Tell Opus transcodes from band-limited masters

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 08

## Question

Opus → FLAC/WAV leaves a 20.0–20.2 kHz brickwall with no MP3-style codec holes (hf holes 0.7–1.3 %). The smooth-lowpass veto (`_is_smooth_mastering_lowpass`: measurable, hf holes < 1.3 %, ratio < 1.45, slope < 60) therefore calls 18 of the 65 Opus fakes **Genuine (Band-Limited Master)** in fast mode. Only the slope separates the caught ones (≥ 60 dB/kHz). See [New format chains in the corpus builder](01-new-format-chains.md).

What evidence separates the Opus signature from the genuine masters the veto exists for? Use the corpora and the extra masters from [Collect genuine masters with a 19.4–19.8 kHz low-pass](08-band-limited-masters.md). Candidates:
- the exact cliff frequency and shape: Opus's fixed 20 kHz band edge at 48 kHz, also after a 44.1 kHz resample;
- the 48 kHz sample rate itself;
- the floor above the cliff;
- band-energy (PVQ) texture below 20 kHz.

[Collect genuine masters with a 19.4–19.8 kHz low-pass](08-band-limited-masters.md) added Thank You Scientist to `corpus_holdout/` (20.11–20.14 kHz, slope 26, Genuine through the veto). Its findings also list eight hole-free, grid-free library CDs at 20.27–20.74 kHz that the slope ≥ 60 gate already calls Fake, plus the many Suspicious early-digital albums at 20.3–20.7 kHz. Any Opus rule must leave these no worse. See [08-band-limited-findings.md](../assets/08-band-limited-findings.md) and the per-track [scan](../assets/08-band-limited-scan.csv).

The answer may also be that none does. Then Opus transcodes stay a known miss, or become **Suspicious**, never a guess.

Done when the human has seen the before/after for every Opus fake and every genuine master with a 19.4–20.85 kHz **Cutoff**, and agreed a rule or ruled it out. If it passes the acceptance gate, implement it with verdict tests in the same ticket.

## Decision (2026-12-17, with the human)

Findings: [11-opus-edge-findings.md](../assets/11-opus-edge-findings.md). A fine-resolution edge separates them: 68/68 Opus fakes have a steep (≥ 9.9 dB per ±200 Hz), stable edge at 20.026–20.110 kHz; no genuine file in either tuning corpus does (≤ 6.1 dB near 20 kHz; Thank You Scientist 11 dB but at 20.26). The edge is a coded-band edge, so LAME 320's lowpass shows it too. The Robe album *Se nos lleva el aire* (9 of 10 tracks at 19.99–20.01 kHz, 16–22 dB, no MP3 grid) has unknown provenance (the human: "unknown / web rip").

Decided: on a lossless container, a steep (drop ≥ 9 dB), stable (≥ 3 blocks, IQR ≤ 60 Hz) fine edge at **20.02–20.12 kHz → Fake**, and at **19.98–20.02 kHz → Suspicious**. Implement in `core/` with verdict tests, through the acceptance gate.

## Resolution

Built and gated. `core/analyzer.py` gains `_codec_edge` / `CodecEdge`. On a lossless container whose verdict isn't already Fake:
- a fine-spectrum edge that drops ≥ 9 dB within ±200 Hz, repeated in ≥ 3 blocks with an IQR ≤ 60 Hz, at **20.02–20.12 kHz** → Fake "Transcoded from lossy, 20 kHz codec edge";
- the same edge at **19.98–20.02 kHz** → Suspicious "Opus / 320k Transcode or 20 kHz Master?".

The same ticket added 6 verdict tests and 2 feature tests (one is a real libopus round trip), and `run_corpus.py --features` now records the edge.

- **`corpus/`:** 246/250 in both modes, and no file changes.
- **`corpus_holdout/`:**
  - fast 792 → 815 ok, deep 784 → 812;
  - no file gets worse;
  - all 68 Opus fakes are Fake in both modes;
  - 2 missed Skrillex 320 → FLAC/WAV transcodes are caught too.
- **Library:** of the 2,555 clips and the full Robe album, only Robe *Se nos lleva el aire* changes, 9 of 10 tracks to Suspicious.
- **Runtime:** fast +0.03 s median; deep +0.03 s median on excerpts and +8 % on a 9-minute track.

Details: [11-opus-edge-findings.md](../assets/11-opus-edge-findings.md); per-file data in [11-opus-edge-corpora.csv](../assets/11-opus-edge-corpora.csv) and [11-opus-edge-library.csv](../assets/11-opus-edge-library.csv). Throwaway script: `tests/proto_opus_edge.py`.
