# Tell Opus transcodes from band-limited masters

Type: prototype
Status: open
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
