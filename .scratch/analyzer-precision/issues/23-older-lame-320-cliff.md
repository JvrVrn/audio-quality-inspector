# Check whether older LAME versions leave a 16 kHz cliff at 320 kbps

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

Can LAME 3.97, 3.98 or 3.99 empty the band above 16 kHz in a genuine CBR 320, so that its median spectrum shows the cliff behind "Fake 320k from ~170-220k VBR" (p50 ≤ 17.5 kHz, slope ≥ 35)?

[Check the p50-branch Fakes on library LAME 320 files](22-p50-branch-lame-320.md) found that LAME 3.100 never does, in 186 encodes of 31 sources at six quality settings. Most library files on that branch were made by the older versions, and 18 of them are lone tracks in albums that are otherwise Genuine ([findings](../assets/22-p50-branch-findings.md)).

- The old encoders aren't on this machine. Getting them means downloading a build, so ask the human first and agree on the source.
- Encode the same lossless sources at 320 with each version and its usual presets, and measure with `tests/proto_p50_lame_quality.py`'s method. Add sources with weak treble (1970s–80s analogue recordings).

If an older version does it, the branch calls genuine files Fake, and the human decides whether it becomes Suspicious per file or needs the tag's encoder version. If none does, the lone tracks are more likely real Upscales, and the album check can be reconsidered.

## Resolution

Resolved 2026-12-20 on the Windows laptop. Measurements and method: [23-older-lame-findings.md](../assets/23-older-lame-findings.md).

**Answer:** yes, and LAME 3.100 does it too. LAME 3.97, 3.98.2, 3.98.4 and 3.99.5 were built from the official sources (download approved by the human). With 3.100, they made 2,828 genuine 320s from 127 lossless sources, 96 of them library tracks chosen for weak treble.

- 28 of those encodes, from 9 sources, are Fake only through the median cliff. They come from 3.98.2, 3.98.4, 3.99.5 and 3.100, so the tag's encoder version can't decide it.
- 217 more, from 20 sources, are Fake through the Cutoff rules. The ticket didn't ask about those. Some are Band-Limited Masters, a known miss.
- No per-file feature separates these encodes from Upscales. The level below 16 kHz proves only a few loud cases, and Blade 192 → 320 sits inside the genuine range.

**Decided by the agent**, because the human asked it to make this session's choices: verdicts and the album check stay. Softening the branch file by file would cost the holdout Blade 192 → 320 in each mode, which the acceptance gate forbids and only the human can waive.

**Built** in `core/analyzer.py`: a Fake that rests on this cliff now has confidence 0.75 instead of 0.90, and its explanation says a genuine 320 of a weak-treble recording can look the same. One verdict test was added.

**Gate** (every verdict and feature compared with HEAD, fast / deep): `corpus/` 250 / 250 and `corpus_holdout/` 897 / 898, with no verdict, score or feature changed. Only the explanations of Blade 192 → 320 and the unverified Iron Maiden file differ, as intended. `test_analyzer_verdicts.py` passes 132/132 and `test_full_suite.py` 27/27.

**Follow-up:** [Decide the verdict for 320k MP3s whose top band LAME may have emptied](24-lame-emptied-top-band.md).
