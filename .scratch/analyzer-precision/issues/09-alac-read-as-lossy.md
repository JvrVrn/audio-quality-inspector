# ALAC M4A files are read as lossy AAC

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

`core/metadata.get_track_info` detects ALAC with `getattr(audio, "tracks", [])`. Mutagen's `MP4` has no `tracks` attribute, so every `.m4a` comes out as `container="M4A/AAC"`, `is_lossless=False`. ALAC files then take the lossy branch, are never checked for **Transcodes**, and read e.g. "Genuine 320 kbps" (found in [New format chains in the corpus builder](01-new-format-chains.md)).

Fix it with `/tdd`:
- read `audio.info.codec` (`"alac"` vs `"mp4a.40.2"`);
- add a metadata test and a verdict test: an ALAC transcode of an MP3 128 must score **Fake**, and a genuine ALAC must score **Genuine Lossless**;
- pass the acceptance gate. The `genuine_m4a/*_alac.m4a` files in `corpus_holdout/` must stay ok, now through the lossless branch.

Done when the fix is in `core/` with its tests, and the answer gives the before/after for the 22 holdout ALAC files.

## Resolution

Resolved 2026-12-17. `core/metadata.get_track_info` now reads `audio.info.codec`: `"alac"` gives `container="ALAC"`, `is_lossless=True`, and anything else (`"mp4a.40.2"` …) stays `M4A/AAC`. Tests in `tests/test_full_suite.py` (`TestALACContainer`), which build 16-bit ALAC `.m4a` files with PyAV:
- metadata: an ALAC file reads as ALAC, lossless, 16-bit;
- verdict: a genuine ALAC scores **Genuine Lossless**, and an ALAC **Transcode** of an MP3 128 scores "Fake ALAC (…)".

Without the fix, all three fail: the old code gives `M4A/AAC`, "Genuine 320 kbps" and "Upscaled MP3 (Fake 320k from ~128k)".

**Gate.**
- `test_full_suite.py` passes (27 tests), and so does `test_analyzer_verdicts.py` (35 tests).
- `corpus/` is unchanged at 246 ok in both modes. It holds no `.m4a`.
- `corpus_holdout/`: only the 23 `genuine_m4a/*_alac.m4a` files change verdict. The ticket said 22, but the Thank You Scientist extension added one.

**Before/after, 23 holdout ALAC files** (same in fast and deep mode):
- **Before:** all 23 read "Genuine 320 kbps" through the lossy branch.
- **After:**
  - 21 are Genuine Lossless: 11 plain, 5 Band-Limited Master and 5 Acoustic / Warm Master;
  - Vangelis and Winston become **Suspicious Lossless (Band-Limited Master or ~320k Transcode?)**, with a brickwall at 20.5 kHz.
- **Holdout score:** ok in fast mode goes from 783 to 781, and in deep mode from 775 to 773.

**Why the two Suspicious files are accepted** (the human agreed on 2026-12-17). Each one now gets exactly the verdict its own FLAC and WAV twins (`genuine_lossless/ambient_vangelis.*`, `piano_winston.*`) already had before this change. Their old "ok" came from the bug: a lossless file was scored as a 320 kbps lossy one. The lossless branch scores no worse than before. The ticket's "must stay ok" line didn't know the twins were Suspicious, and per the map's strictness rule, Suspicious is preferred to a guess.

**Not covered.** No corpus holds an ALAC **Transcode** chain, so only the synthetic verdict test proves that Fake ALAC is caught. The fix costs no extra runtime: it reads a field mutagen has already parsed.
