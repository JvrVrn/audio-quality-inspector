# ALAC M4A files are read as lossy AAC

Type: task
Status: open
Assignee: Javier Verón
Blocked by: none

## Question

`core/metadata.get_track_info` detects ALAC with `getattr(audio, "tracks", [])`. Mutagen's `MP4` has no `tracks` attribute, so every `.m4a` comes out as `container="M4A/AAC"`, `is_lossless=False`. ALAC files then take the lossy branch, are never checked for **Transcodes**, and read e.g. "Genuine 320 kbps" (found in [New format chains in the corpus builder](01-new-format-chains.md)).

Fix it with `/tdd`:
- read `audio.info.codec` (`"alac"` vs `"mp4a.40.2"`);
- add a metadata test and a verdict test: an ALAC transcode of an MP3 128 must score **Fake**, and a genuine ALAC must score **Genuine Lossless**;
- pass the acceptance gate. The `genuine_m4a/*_alac.m4a` files in `corpus_holdout/` must stay ok, now through the lossless branch.

Done when the fix is in `core/` with its tests, and the answer gives the before/after for the 22 holdout ALAC files.
