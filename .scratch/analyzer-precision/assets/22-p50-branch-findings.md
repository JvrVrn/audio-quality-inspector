# The 320k p50 branch on library LAME 320 files: findings

Ticket: [Check the p50-branch Fakes on library LAME 320 files](../issues/22-p50-branch-lame-320.md). Date: 2026-12-19, Windows laptop. The measurements above "Built" were taken on unchanged `core/`.

- **Data:** [library, fast](22-p50-branch-library.csv) (316 tracks), [library, deep](22-p50-branch-library-deep.csv) (the 61 fired tracks), [LAME quality sweep](22-p50-lame-quality.csv).
- **Spectrograms:** [sheet 0](22-p50-sheet-0.png) (the first 4 panels are references), [sheet 1](22-p50-sheet-1.png), [sheet 2](22-p50-sheet-2.png).
- **Scripts (throwaway):** `tests/proto_p50_branch.py`, `tests/proto_p50_spectrograms.py`, `tests/proto_p50_lame_quality.py`. The share was only read.

## How many files

The ticket says 16 files. The [07 table](07-lame-tag-table.csv) has **23** on this branch: the 16 are those within 0.5 kHz of the tag, and 7 more sit at a gap of −0.52 to −0.64. All 23 albums were measured (316 tracks, all nominal 320 kbps). The branch fires on **61** tracks in fast mode.

## Is the cliff only in quiet passages?

No. In most of the 23 files it is a hard edge at 16.0 kHz through loud music (Black Oak Arkansas, Cactus, Magic Pie, PiL, a-ha). In several (Beatles intro, Dire Straits, ELO) it is the quiet passages that carry faint content up to 20 kHz.

## Does a genuine 320 ever show it?

> **Corrected 2026-12-20:** yes, it does. LAME 3.97–3.100 leaves the cliff in genuine encodes of weak-treble recordings, which the sources below barely cover ([23 findings](23-older-lame-findings.md)).

Not in anything we can verify:

- The 57 genuine CBR 320 files of the tuning corpora: none has a p50 cliff ≤ 17.5 kHz.
- 31 lossless sources re-encoded at 320 with LAME 3.100 at `-q` 0, 2, 3, 5, 7 and 9 (186 encodes): none, lowest p50 18.76 kHz.

Not tested: LAME 3.97–3.99, which made most of these library files. No such encoder is on this machine.

## The fired tracks form two groups

| share of the album's other tracks that are Genuine | fired tracks | reading |
|---|---|---|
| ≤ 20 % | 32 | the whole album comes from a lossy source (Clapton & Beck, Springsteen, Black Oak Arkansas, Cactus, Stereophonics, Tiana 2008, Dire Straits, Beatles, Magic Pie) |
| 30–58 % | 10 | mixed (Al Di Meola, Flood) |
| ≥ 60 % | 18 | a lone track in a full-band album (a-ha 30/30 others Genuine, ELO 14/14, La Pèrdua 13/13, Van Morrison, PiL, Lacrimosa, Black Keys) |
| single-track folder | 1 | Thickfreakness |

Per-file features don't separate the groups: every one of the 61 has a p97 Cutoff ≥ 19.8 kHz, and p50, slope and Lattice Hit overlap. The truth of the lone tracks is unknown: the share has no lossless copy of any of those recordings.

## Lattice

- It also fires on 9 of the 61 in fast and 11 in deep (Clapton & Beck 6, Stereophonics 2 and Lana Del Rey 1 in fast). It fires on none of the 135 Genuine tracks.
- The rest score low with plenty of eligible bands, whole-album Upscales included, as expected for misaligned grids.

## Deep mode

Of the 61: 48 stay on this branch, 6 become Fake through the Cutoff rules, and 7 become Genuine because the p50 cliff goes away over the whole track.

## What the branch catches in the tuning corpora

| file (holdout) | truth | lattice, fast / deep |
|---|---|---|
| `electronic_skrillex_160to320` | Fake | 0.135 / 0.125, caught too |
| `metal_soad_12s_128to320` | Fake | 0.237 / 0.254, caught too |
| `realmp3_blade192_gabriel_to320` | Fake | 0.016 / 0.016, **only this branch** |
| `mp3_320nohdr_live_ironmaiden` (deep) | unverified | 0.018, only this branch |

`corpus/` has none.

## Options

| option | library (61 tracks, fast) | tuning corpora |
|---|---|---|
| keep the branch | all stay Fake | unchanged |
| Suspicious when the lattice is low, per file | 52 → Suspicious, whole-album Upscales included | Blade 192 → 320 Fake → Suspicious: holdout −1 ok in each mode |
| Suspicious when the lattice is low **and** ≥ 60 % of the album's other tracks are Genuine | 16 → Suspicious, 45 stay Fake (folders of at least 3 tracks, as `apply_album_consistency` requires) | expected unchanged (to be confirmed by the gate) |

## Built: the album check

Chosen by the human on 2026-12-19.

- `evaluate_track` marks a 320k MP3 that is Fake only through the p50 cliff with `AnalysisResult.median_cliff_only`, and now runs the lattice on it. When the lattice fires, the file gets the lattice's Fake text and loses the mark.
- `apply_album_consistency` turns a marked track **Suspicious** ("Suspicious 320 kbps (Median Cliff)", confidence 0.6) when at least 60 % of the folder's other tracks are Genuine MP3s at ≥ 300 kbps. It needs the usual 3 tracks, and never makes such a track Genuine.
- The ≥ 300 kbps condition on the companions is stricter than the option as asked. A genuine V2 never claimed the band that the 320k file is missing. On these albums it changes nothing.
- A track scanned alone stays Fake, as does Neil Young's two-track folder.

**On the library** ([per track](22-p50-album-step-library.csv), fast): 16 of 316 tracks go Fake → Suspicious, the 16 expected. The 135 Genuine tracks and every other category are unchanged. 9 Fakes now carry the lattice's explanation.

**On the tuning corpora** (every verdict compared with HEAD): `corpus/` 250 / 250 and `corpus_holdout/` 897 / 898 ok (fast / deep), unchanged, no ok file lost. `electronic_skrillex_160to320` and `metal_soad_12s_128to320` stay Fake with the lattice's text. Blade 192 → 320 stays Fake.
