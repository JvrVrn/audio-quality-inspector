# Decide the verdict for hole-free 19.4–19.8 kHz cliffs

Type: grilling
Status: open
Assignee: Javier Verón
Blocked by: 05, 12

## Question

Should a lossless file with a brickwall **Cutoff** at 19.4–19.8 kHz be **Suspicious** instead of Fake when it shows no codec holes (measurable band, hf holes < 1.3 %, ratio < 1.45), a slope under 60 dB/kHz and no MP3 **Grid** (z < 4)? Today every such file is Fake, because the smooth-lowpass veto starts at 19.8 kHz.

[Collect genuine masters with a 19.4–19.8 kHz low-pass](08-band-limited-masters.md) found only two genuine albums in the share (Victoria, Thank You Scientist). Neither tuning corpus holds such a master, so **Genuine** is ruled out by the map's strictness rule. What's left to decide with the human:
- whether Fake → **Suspicious** on this evidence is acceptable;
- how to protect against quiet historic 256k **Transcodes** that look identical. Ferrier 256 → WAV has holes 0.75, ratio 0.97, slope 38 and grid z 2.4, and only its unmeasurable band keeps it Fake. Re-check it against whatever gate [Replace the measurable-band gate with a confidence bound](05-hole-confidence-gate.md) settles on;
- whether Cutoff stability across windows (a master's low-pass wanders ~0.7 kHz with content; LAME's doesn't) is worth measuring first.

Data: [08-band-limited-findings.md](../assets/08-band-limited-findings.md). Done when the human has seen the before/after for every file in the findings' Transcode and master tables and either agreed a rule or ruled it out. If a rule passes the acceptance gate, implement it with verdict tests in the same ticket.

**After the grid build (2026-12-17):** Ferrier 256 → WAV now measures grid z 5.5 in fast mode but 0.7 in deep. The grid alone keeps it Fake in neither mode (z < 6). If this ticket's rule made such cliffs Suspicious, the grid couldn't hold Ferrier at Fake, so re-check it with this in mind.

**After the hole bound (2026-12-17):** [Replace the measurable-band gate with a confidence bound](05-hole-confidence-gate.md) changed only the smooth-lowpass veto (≥ 19.8 kHz). For 19.4–19.8 kHz cliffs, "no codec holes" can now mean the same thing as for the veto: coverage ≥ 0.1, `hf_holes_upper` < 1.3 and `ratio_upper` < 1.45 (99 % jackknife bounds) instead of the fixed measurable gate. Mind the finding there: many real 320k/Opus transcodes have hole-free bands with tight bounds, so holes alone never clear a cliff. Ferrier 256 → WAV is in `corpus_final/` (not on the laptop); measure its bound and coverage before deciding, because whether the 0.1 floor holds it decides its fate under such a rule.

**After the parity fix (2026-12-18):** [Fix the odd-subband parity in core/mp3_grid.py](20-fix-mp3-grid-parity.md) changes Ferrier 256 → WAV. Fast mode goes 5.50 → **6.63** at offset 48, so the grid alone now holds it at Fake there. Deep mode goes 0.66 (a wrong offset) → **5.44** at offset 48, inside 4–6, so in deep only the grid's Genuine → Suspicious step applies. Under a Suspicious rule for these cliffs, Ferrier stays Fake in fast and drops to Suspicious in deep unless another signal holds it. Measure its hole bound and coverage (it is in `corpus/`, not `corpus_final/`) before deciding.
