# Catch MP3 → V0 Upscales

Type: prototype
Status: open
Blocked by: 07

## Question

What evidence catches MP3 128 → V0 and V2 → V0 **Upscales** without flagging genuine V0 and V2 files? Today 1–2 of 22 per chain are caught ([New format chains in the corpus builder](01-new-format-chains.md)).

Measured on `corpus_holdout/`:
- **Upscales:** brickwall at 16.04–16.8 kHz (from 128) or 18.1–18.9 kHz (from V2); nominal 150–245 kbps.
- **Genuine V0:** 16.03–16.07 kHz (sfb21 on quiet material) or ≥ 19.68 kHz.
- **Genuine V2:** 16.04–16.07 or 18.26–18.86 kHz.

Candidates:
- a VBR brickwall in 16.1–19.6 kHz at a V0-level bitrate. Check whether the nominal bitrate separates V2 → V0 from genuine V2;
- the LAME tag's lowpass against the measured **Cutoff**, from [What the LAME tag's lowpass tells us about library MP3s](07-lame-tag-lowpass.md);
- p50 against p97 cliffs;
- the MP3-grid feature, if ticket 04 adopts it.

The 16.04–16.07 kHz Upscales overlap genuine sfb21 exactly and may have to stay **Genuine** or become **Suspicious**.

Done when the human has seen the before/after on both tuning corpora (including every genuine VBR file) and agreed the rule. If it passes the acceptance gate, implement it in `core/analyzer.py` with verdict tests in the same ticket.
