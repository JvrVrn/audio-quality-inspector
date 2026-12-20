# Decide the verdict for 320k MP3s whose top band LAME may have emptied

Type: grilling
Status: closed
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

## Resolution

Resolved 2026-12-20 on the macOS laptop, with the human. Measurements, method and gate: [24-emptied-top-band-findings.md](../assets/24-emptied-top-band-findings.md).

**Answer:** the Cutoff separates many of these files. At 44.1 kHz, 67 of the 217 genuine LAME encodes that the Cutoff rules call Fake cut at 18.95–19.4 kHz. Every tuning-corpus Upscale there is confirmed by the lattice. In the 88 library albums, the lattice confirms 2 % of the Fakes in that range and 24 % of those just below it.

- **The ticket's checks:** softening all the Cutoff rules would cost 45 / 38 ok files (fast / deep), the Baseline Corpus included. Faint music below the cliff isn't evidence, because genuine encodes reach −68 dBFS there.

**Decided by the human** (all four recommendations accepted):

1. The median cliff stays Fake, with the album check. No gate waiver for Blade 192 → 320.
2. A 44.1 kHz CBR 320 MP3 with its cliff at 18.95–19.4 kHz is **Suspicious** unless the lattice confirms an Upscale.
3. A cliff at 19.4–19.8 kHz stays Fake alone, and the album check softens it to Suspicious. Not extended below 18.95 kHz, where 192k Upscales sit.
4. The lattice now runs on Cutoff Fakes above 16.8 kHz. Confirmed ones get its explanation; the rest drop from 0.88 to 0.75 and say that LAME can leave the cliff.

**Built** in `core/analyzer.py` (`LAME_EMPTIED_CLIFF_HZ`, `AnalysisResult.high_cliff_only`), with 14 verdict tests.

**Gate:** `corpus/` 250 / 250 and `corpus_holdout/` 897 / 899 ok, identical to HEAD in every category, score, cutoff and slope. Only explanations changed: 61 Upscales in fast mode, 66 in deep. Both test suites pass. In the 88 library albums, replayed through the new code, 180 of 1,346 tracks go Fake → Suspicious: 156 in the window, 21 through the album step and 3 median-cliff tracks. No Genuine track moves. Runtime on the Windows laptop isn't measured; only MP3 Fakes at 16.8–19.8 kHz pay a lattice scan.
