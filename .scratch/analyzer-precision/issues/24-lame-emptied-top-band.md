# Decide the verdict for 320k MP3s whose top band LAME may have emptied

Type: grilling
Status: claimed
Assignee: Javier Verón
Blocked by: none

## Question

What should a CBR 320 MP3 get when its only evidence is a missing band above 16 kHz that LAME may have emptied itself?

[Check whether older LAME versions leave a 16 kHz cliff at 320 kbps](23-older-lame-320-cliff.md) proved that LAME 3.97–3.100 does this in genuine encodes of weak-treble recordings ([findings](../assets/23-older-lame-findings.md)). The app calls them Fake in two ways:

- **The median cliff** ("Fake 320k from ~170-220k VBR"): 28 of 2,828 genuine encodes, from 9 of 127 sources.
- **The Cutoff rules** (a cliff at 19.8 kHz or below): 217 encodes from 20 sources, mostly LAME 3.97 and 3.98. Some of these are Band-Limited Masters, whose own low-pass causes it.

The sources were chosen for weak treble, so these aren't library rates.

No measured per-file feature separates them from Upscales. For the median cliff, the choice is:

- keep Fake (today, at confidence 0.75, with the album check), or
- make it **Suspicious** unless the lattice confirms it. That fits the evidence better, but it costs the holdout one ok file in each mode (Blade 192 → 320), so the human must waive the gate for that file.

Before deciding on the Cutoff rules:

- Measure how many tuning-corpus Upscales only those rules catch, and how many the lattice confirms. Softening them may cost far more than one file.
- Check whether the music just below the cliff is faint (under about −76 dBFS, the loudest genuine encode measured) in the files that would change. Above that level, Fake can stay.
- Consider extending the album check to these cliffs. It changes no verdict on a single file, so the corpora can't lose by it.
