# Check the p50-branch Fakes on library LAME 320 files

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

Does the 320k p50 branch in `evaluate_track` ("Fake 320k from ~170–220k VBR": `bw_p50 ≤ 17.5 kHz`, slope ≥ 35) over-fire on quiet material, and if so, what should those files get?

16 library albums are Fake only through that branch, while their p97 **Cutoff** (20.00–20.19 kHz) and LAME tag lowpass (20.5 kHz) both look like a genuine LAME 320. Most are live intros and quiet openers ([07 findings](../assets/07-lame-tag-findings.md), [07-lame-tag-table.csv](../assets/07-lame-tag-table.csv)). The **Lattice Hit** now exists and didn't when they were found. A V2 → 320 **Upscale** with aligned grids should show one.

- Measure the Lattice Hit and eligible bands on those 16 files and on the other tracks of their albums. The scan is skipped on files that are already Fake, so call it directly. The library is read-only.
- Look at their spectrograms: is the p50 cliff only there in quiet passages?
- Check which tuning-corpus Upscales only the p50 branch catches, and which of those the lattice catches too.

Then decide with the human: keep the branch, gate it, or make it **Suspicious** when the p97 Cutoff is in LAME 320's range and the lattice is low. A low Lattice Hit clears nothing by itself (Upscales cut from an excerpt look genuine), and turning **Fake** into **Genuine** needs proof on both tuning corpora.

## Resolution

Resolved 2026-12-19 on the Windows laptop. Measurements, spectrograms and options: [22-p50-branch-findings.md](../assets/22-p50-branch-findings.md).

**Answer:** the branch over-fires on some files, but not because of quiet passages, and nothing inside a file shows which ones.

- The [07 table](../assets/07-lame-tag-table.csv) has 23 files on this branch, not 16. Over their 23 albums it fires on 61 of 316 tracks.
- The cliff is a hard 16 kHz edge, mostly in loud music. No verified genuine 320 shows it: 57 corpus files and 186 new LAME 3.100 encodes at six quality settings. LAME 3.97–3.99, which made most of these files, is untested.
- 32 of the 61 sit in albums that are nearly all Fake. 18 are lone tracks in albums that are otherwise Genuine (a-ha, ELO, PiL, Van Morrison). Cutoff, p50, slope and Lattice Hit overlap between the two groups.
- The lattice confirms 9 of the 61 and fires on none of the 135 Genuine tracks. In the tuning corpora it also catches Skrillex 160 → 320 and SOAD 128 → 320. Only this branch catches the real Blade 192 → 320.

**Decided with the human: an album check.** A Fake that rests only on this cliff becomes **Suspicious**, never Genuine, when the lattice doesn't confirm it and at least 60 % of the folder's other tracks are Genuine. Keeping the branch as it was, and softening every file on it (which loses Blade 192 → 320), were declined.

**Built** in `core/analyzer.py` and `core/models.py` (`median_cliff_only`), with 9 verdict tests. Only MP3s are marked, and only MP3s at ≥ 300 kbps count as Genuine companions. A track scanned alone stays Fake.

**Gate** (every verdict compared with HEAD, fast / deep): `corpus/` 250 / 250 and `corpus_holdout/` 897 / 898, both unchanged, with no ok file lost and no errors. The only differences are two fakes that now carry the lattice's explanation. `test_analyzer_verdicts.py` passes 131/131 and `test_full_suite.py` 27/27. On the 23 library albums exactly the 16 expected tracks go Fake → Suspicious. Runtime wasn't measured: only files on this branch gain a lattice scan, about +0.1 s in fast mode by the figures of [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md).

**Follow-up:** [Check whether older LAME versions leave a 16 kHz cliff at 320 kbps](23-older-lame-320-cliff.md).
