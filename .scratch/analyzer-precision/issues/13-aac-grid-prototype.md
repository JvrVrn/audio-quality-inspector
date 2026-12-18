# Prototype the AAC-grid variant

Type: prototype
Status: open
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
