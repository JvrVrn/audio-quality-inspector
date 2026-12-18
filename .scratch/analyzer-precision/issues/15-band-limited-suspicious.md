# Decide the verdict for hole-free 19.4–19.8 kHz cliffs

Type: grilling
Status: closed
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

## Resolution

Resolved 2026-12-18 by grilling with the human, then built in `core/` in this ticket. Data: [15-band-limited-findings.md](../assets/15-band-limited-findings.md).

**Decided, one question at a time:**
1. **Suspicious, not Fake**, for a hole-free, grid-free cliff below the veto edge. Genuine stays ruled out by the map's strictness rule.
2. **The range starts at 19.6 kHz, not 19.4.** LAME 256 at 44.1 kHz lands at 19.25–19.50 kHz, and both hole-free quiet transcodes (Ferrier 19.39, R. Johnson 19.35) sit there. A 19.4 edge would have left Ferrier 10 Hz from the rule with only its grid to hold it. Confirmed masters sit at 19.70–19.83 kHz.
3. **The grid must be z < 4.** A faint grid (4–6) plus a LAME-range cliff is Fake ("Transcoded from ~Xk MP3"). An AAC grid of z ≥ 4 joins this condition when [Build the AAC-grid rule into core/](18-build-aac-grid-rule.md) lands, and that ticket now says so.
4. **Build now and don't measure Cutoff stability first.** It would protect nothing on today's data and could hold the Victoria masters at Fake. It goes to the calibration fog.

**Built:** `BAND_LIMITED_SUSPICIOUS_MIN_HZ = 19600` and a new branch in `evaluate_track`'s 16.8–19.8 kHz brickwall arm, using the veto's own `_is_smooth_mastering_lowpass`. The grid step turns it back to Fake at z ≥ 4. `BandLimitedCliffTests` adds 8 verdict tests: in range (19.6/19.76/19.8) → Suspicious; no grid measured → Suspicious; Ferrier-like faint grid → Fake; 19.39 → Fake; holes → Fake; slope 80 → Fake; band too quiet → Fake; album consistency doesn't lift it.

**Before/after:**
- **Victoria:** *Ave Maria*, *O magnum mysterium* and the `corpus_final` track go Fake → **Suspicious** in both modes.
- ***Soul Diver*:** the whole track reads 20.2 kHz and stays Genuine. Its 19.46 kHz reading doesn't reproduce outside the earlier scan's byte slice.
- **Every transcode** in the findings' table stays Fake.
- **Gate:** `corpus/` 250/250 and the holdout 839/910 in both modes, with **no file changed** in category, text or score. `test_analyzer_verdicts.py` passes 81/81 and `test_full_suite.py` 27/27.
- **Library scan:** the only other in-range Fakes are five MP3 transcodes with holes of 3.3–5.1 %, which stay Fake.
- **Runtime:** the ~0.3 s hole measurement now also runs on tracks with a brickwall at 19.6–19.8 kHz; nothing else changes.

**After the AAC-grid build (2026-12-18):** an AAC grid of z ≥ 4 now turns such a cliff back to Fake as well; no tuning-corpus file was affected. See [Build the AAC-grid rule into core/](18-build-aac-grid-rule.md).
