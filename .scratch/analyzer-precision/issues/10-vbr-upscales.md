# Catch MP3 → V0 Upscales

Type: prototype
Status: open
Assignee: Javier Verón
Blocked by: 07

## Question

What evidence catches MP3 128 → V0 and V2 → V0 **Upscales** without flagging genuine V0 and V2 files? Today 1–2 of 22 per chain are caught ([New format chains in the corpus builder](01-new-format-chains.md)).

Measured on `corpus_holdout/`:
- **Upscales:** brickwall at 16.04–16.8 kHz (from 128) or 18.1–18.9 kHz (from V2); nominal 150–245 kbps.
- **Genuine V0:** 16.03–16.07 kHz (sfb21 on quiet material) or ≥ 19.68 kHz.
- **Genuine V2:** 16.04–16.07 or 18.26–18.86 kHz.

Candidates (the LAME tag's lowpass is ruled out: corpus Upscales are FFmpeg encodes with lowpass 0, and library V0-level files on the 16 kHz cliff look the same with either history; see [What the LAME tag's lowpass tells us about library MP3s](07-lame-tag-lowpass.md)):
- a VBR brickwall in 16.1–19.6 kHz at a V0-level bitrate. Check whether the nominal bitrate separates V2 → V0 from genuine V2;
- p50 against p97 cliffs;
- the depth of the container's own **Grid**. [Prototype the MP3-grid quantisation feature](04-mp3-grid-prototype.md) measured 128 → V0 at drop 0.37–0.57 against genuine V0 at ≤ 0.31, while V2 → V0 at 0.20–0.38 overlaps. The earlier grid itself is invisible, because the two grids coincide. The lattice test in [Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md) may cover V2 → V0.

The 16.04–16.07 kHz Upscales overlap genuine sfb21 exactly and may have to stay **Genuine** or become **Suspicious**.

Done when the human has seen the before/after on both tuning corpora (including every genuine VBR file) and agreed the rule. If it passes the acceptance gate, implement it in `core/analyzer.py` with verdict tests in the same ticket.
