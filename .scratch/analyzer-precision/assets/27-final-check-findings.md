# Final check: findings

Ticket: [Score the Sealed Set and close the map](../issues/27-final-check.md). Run 2026-12-21 on the desktop clone (`E:\00_PROJECTS\Own\audio-quality-inspector`) at `0bfc5ed`, the last change to `core/`. The map's start is `fae6540`.

Method:

- Both versions ran `tests/run_corpus.py` with 12 workers. HEAD ran with `--features`. The map's start ran its own copy of the script from a temporary worktree, without features.
- `tests/proto_final_check.py` (throwaway) compares two `results.csv` files per file and mode.
- Per-file moves between the two versions on the three tuning and seen corpora: [27-start-vs-head-moves.csv](27-start-vs-head-moves.csv). Sealed Set results: [27-sealed-results.md](27-sealed-results.md) and the trimmed per-file [27-sealed-results.csv](27-sealed-results.csv).

## Acceptance gate

| corpus | scored | fast ok, start → HEAD | deep ok, start → HEAD | ok files lost | genuine called Fake (fast / deep) |
|---|---|---|---|---|---|
| `corpus/` (baseline) | 250 | 246 → **250** | 246 → **250** | 0 | 0 / 0 |
| `corpus_holdout/` | 910 | 783 → **897** | 775 → **898** | 0 | 0 / 0 |
| `corpus_final/` (seen once, report only) | 441 | 421 → **427** | 422 → **426** | 1 | 8 → 5 / 7 → 4 |

- **`corpus/`:** 2 Genuine and 2 Suspicious went to Fake, all four correctly. These were the four files the map started with as misses.
- **`corpus_holdout/`:** every move is toward ok. In fast mode, 105 Genuine and 4 Suspicious files became Fake, and 5 Suspicious files became Genuine. In deep mode the counts are 112, 6 and 5.
- **`corpus_final/`:** the one file lost is `realmp3_lamev0_deadweather_to320.mp3`. This library V0 → 320 Upscale has a 19.06 kHz cliff and now reads "Suspicious 320 kbps (19.1 kHz Cliff)", which scores `partial`. That is the intended price of [Decide the verdict for 320k MP3s whose top band LAME may have emptied](../issues/24-lame-emptied-top-band.md). The genuine files still called Fake are the CBR Band-Limited Masters (Mertens CBR 256; Victoria CBR 320 at full length and 10 s; Iotunn CBR 320 in fast only) and Victoria's 12 s WAV excerpt.
- **Unscored library sources** that changed since the start:
  - Winston (holdout) went Suspicious → Genuine;
  - Victoria (final) went Fake → Suspicious;
  - Jarrett (final) went Suspicious → Genuine in fast mode.

**Test suites:** `test_analyzer_verdicts.py` passes 154/154 and `test_full_suite.py` 27/27. **Headless worker** on `corpus/_sources` (19 tracks): 0 errors in both modes, with the same verdicts as before (18 Genuine, 1 Fake).

## Sealed Set (`corpus_sealed/`), scored once

840 manifest entries, 804 scored. The rest are 36 unscored library sources.

| folder | expected | fast ok | deep ok | total |
|---|---|---|---|---|
| fake_lossless | fake | 268 | 269 | 269 |
| fake_mp3 | fake | 164 | 164 | 171 |
| genuine_lossless | genuine | 44 | 40 | 44 |
| genuine_m4a | genuine | 40 | 38 | 40 |
| genuine_mp3 | genuine | 120 | 120 | 120 |
| short | fake | 80 | 80 | 80 |
| short | genuine | 58 | 58 | 60 |
| synthetic | all | 20 | 20 | 20 |
| **total** | | **794 (98.8 %)** | **789 (98.1 %)** | 804 |

No partials and no errors. There are 10 misses in fast mode and 15 in deep:

- **Genuine called Fake, deep only (3):** Vollenweider's master in FLAC, WAV and ALAC.
  - The cliff is at 20.62 kHz with a slope of 52, so it is in the veto zone, with no grid (z ≤ 0.2) and no codec edge.
  - In deep mode the 99 % upper bound on the hf hole rate is **1.31 %**, against the veto's limit of 1.30 %. The veto fails, so the old smooth-lowpass Fake path fires at confidence 0.88.
  - In fast mode the bound is 1.03–1.13 % and the verdict is Genuine (Band-Limited Master).
  - It is the same knife-edge that makes Victoria's 12 s excerpt Fake in `corpus_final/`. Not tuned, by the Sealed Set's rule.
- **Genuine called Suspicious:**
  - Fauré in FLAC, WAV and ALAC, deep only. Deep mode finds a gentle (slope 15) 17.85 kHz cutoff in a band with almost no measurable signal (coverage 0.04), so the verdict is "~320k Transcode?". In fast mode it is Genuine.
  - Air and Atkins/Knopfler 8 s excerpts, in both modes. They sit in the veto zone with too little signal for the hole bound.
- **Fake called Genuine:**
  - **5 library-source MP3 Upscales:**
    - GOGO 128 → 320 and → 256;
    - Lavf VBR ~275 → 320;
    - non-LAME VBR Tom Waits (48 kHz) and Breeders → 320.

    Their cutoffs sit at 19.4–20.5 kHz, where each target bitrate allows them. The lattice can't see these Upscales, because they were cut from an excerpt and the two grids don't align. That is the known miss from [Prototype the requantisation lattice test for Upscales](../issues/14-mp3-lattice-upscales.md).
  - **2 Dylan "→ 320 / → 256" files, which are a labelling artifact.** The source is a 22.05 kHz MPEG-2 MP3, and MPEG-2 tops out at 160 kbps. So both chains came out as 160 kbps at 22.05 kHz, a same-bitrate re-encode, and their label overstates them.
  - **1 AAC 256 → FLAC in fast mode only** (Atkins/Knopfler). Fast mode's AAC Grid Contrast is z 0.33, while deep mode finds 37.2. The fast search missed the grid in all three windows.
- **Unscored sources:** 33 Genuine in both modes, and 3 others:
  - Knopfler live 320 (48 kHz, no header) is Fake through the median cliff;
  - the Dylan 22.05 kHz 160k source is "Fake 160k from ~64k", because its 10 kHz cutoff is read against the 44.1 kHz expectations;
  - Vollenweider's source flips like its chains.

## Runtime

Measured on the desktop only, by the human's choice: the laptop on which the budget is judged wasn't available to this session. The tool is `tests/proto_paired_runtime.py` (median of 3 interleaved runs per file, one process per version), with nothing else running.

| files | mode | map start | ticket 21 build (`eae39fb`) | HEAD | HEAD added vs start |
|---|---|---|---|---|---|
| 9 library FLACs | fast | 0.28 s | 0.46 s | 0.47 s | **+0.19 s** (max +0.25) |
| 9 library FLACs | deep | 1.74 s | 1.77 s | 1.77 s | **+7 %** (max +21 %) |
| 10 library MP3s | fast | 0.22 s | 0.21 s | 0.21 s | **−0.00 s** |
| 10 library MP3s | deep | 1.23 s | 1.02 s | 1.01 s | **−18 %** |
| 10 MP3 cliff Fakes (16.8–19.8 kHz, `corpus/fake_mp3`) | fast | 0.21 s | 0.17 s | 0.21 s | **+0.00 s** (+0.04 s vs ticket 21) |
| 10 MP3 cliff Fakes | deep | 0.30 s | 0.25 s | 0.32 s | **+8 %** |

- **Since ticket 21's laptop measurement**, the build has added +0.02 s fast and nothing in deep on lossless files.
- **Laptop estimate.** On the laptop, ticket 21 measured +0.28 s fast and +1 % deep, while the desktop gives that build +0.17 s and +8 %. Scaled the same way, HEAD lands at about **+0.3 s fast** (+0.31 by ratio, +0.33 by adding the gap ×2.6) and about **+0 % deep** on lossless files. That is at the edge of the fast budget and well inside the deep one.
- **MP3 files** stay at or below the map's start in fast mode. The MP3 cliff Fakes, which now pay a lattice scan, cost +0.04 s more than at ticket 21 on the desktop, so about +0.1 s on the laptop.
- **Not re-measured:** fast-mode escalation on early-digital collections, which the human accepted at +0.62 s in [Run the acceptance gate and runtime check for fast-mode escalation](../issues/17-escalation-gate.md).
- **Headless worker** on `corpus/_sources` (19 tracks, desktop): median 0.24 s per track fast and 1.13 s deep.
