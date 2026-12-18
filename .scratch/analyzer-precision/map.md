# Map: analyzer precision

Label: wayfinder:map

## Destination

The improvements in `HANDOFF-analyzer-next-steps.md` (items 1–6) are designed, built in `core/` and validated. The **Baseline Corpus** stays at 246/250 with no ok file going not ok. The held-out **Tuning Corpus** doesn't get worse. The new **Sealed Set** is scored once at the end and reported as is.

## Notes

- **Domain:** a lossy-transcode detector for audio files. Use the terms in `GLOSSARY.md`. `HANDOFF-analyzer-next-steps.md` holds the current rules, margins and tools. `CLAUDE.md` holds the architecture.
- **This map builds as well as decides.** When a ticket's decision is made and the work is small, the same ticket may implement it. Larger implementation becomes its own `task` ticket.
- **Skills:**
  - `prototype` for experiments: throwaway scripts under `tests/`, never in `core/`;
  - `research` for literature and library facts;
  - `tdd` when a rule moves into `core/analyzer.py`;
  - `grilling` + `domain-modeling` for any decision the human must make.
- **Acceptance gate, for every change to `core/`:**
  - re-run `tests/run_corpus.py --features` on `corpus/` and `corpus_holdout/`;
  - no ok file on `corpus/` may go not ok, and `corpus_holdout/` must not get worse;
  - run `tests/test_full_suite.py` and `tests/test_analyzer_verdicts.py`, and add a verdict test per new rule.
- **Strictness:** new evidence may upgrade **Suspicious** to **Fake** or **Genuine**. Flipping **Fake** to **Genuine** needs proof on both tuning corpora. Prefer **Suspicious** to a guess.
- **Runtime budget:** fast mode may get at most ~0.3 s slower per track (median now 0.76 s, single worker). Deep mode may get at most ~30 % slower. Measure with `tests/run_worker_headless.py`.
- **Data:** `corpus_final/` has been seen once. Don't tune on it, but it can still be reported. The **Sealed Set** (`corpus_sealed/`) is built early and not scored until the final ticket. The music share `\\192.168.1.254\home-server\media\music` is **read-only**. From the laptop it is `\\100.118.202.2\home-server\media\music`, or reach the server with `ssh home-server`. On the desktop (2026-12-18) the LAN address didn't answer but the Tailscale one did. The share shows names with `:` as mangled 8.3 names, so copy library files with `tar` on the server (`~/media/music`; write the archive to `~`, because `/tmp` is a 3.7 GB tmpfs) and `scp` it down; piping `tar` through `ssh` stalls on Windows.
- **Corpus backup (for a session on another computer):** the corpora are gitignored, so a fresh clone has none. A copy of the whole `tests/` folder, taken on 2026-12-17 with `corpus/`, `corpus_holdout/` and `corpus_final/` (sources, chains, `results.*`) under `tests/test_samples/`, is at `\\192.168.1.254\home-server\backup\audio-quality-inspector-tests\tests\` (from the laptop, `\\100.118.202.2\home-server\backup\audio-quality-inspector-tests\tests\`). Over SSH (`ssh home-server`) it is `backup\audio-quality-inspector-tests\tests\`. Restore only the ignored folders into the clone: `robocopy \\192.168.1.254\home-server\backup\audio-quality-inspector-tests\tests\test_samples tests\test_samples /E` (and the same for `output_reports`). Take the scripts from git, not from the backup, because the backup copies are a snapshot. The two untracked scripts, `test_dsp.py` and `test_album_acoustic.py`, exist only in the backup. Anything built after 2026-12-17 is not in it unless noted here. The **Sealed Set** (`test_samples/corpus_sealed/`, without `_tmp`) was copied in on 2026-12-17.
- **Desktop clone (2026-12-17):** the corpora are restored from the backup, and `corpus/` scores 246/250 with per-file verdicts identical to the backup. `corpus_holdout/` now also holds the `--formats` chains and five library `.m4a` sources (918 manifest entries), and that extension has been copied into the corpus backup. On this Windows machine `fake_mp3/historic_django_V2to320.mp3` is FAIL in deep (ok on the laptop), so the holdout's deep total here is one lower than the laptop's (839 vs 840 at the escalation commit).
- **Holdout extension (2026-12-17):** `corpus_holdout/` gained the Thank You Scientist source and its chains (956 manifest entries), and that extension is in the corpus backup.
- **Laptop clone (macOS, 8 GB RAM):** `corpus/` and `corpus_holdout/` were restored from the backup on 2026-12-17, without `corpus_final/` or `corpus_sealed/`. `corpus/` scored 246/250 at HEAD before the grid rule. Run corpora with ≤ 2–3 workers here, because 5 workers push it into swap.

## Decisions so far

<!-- one line per resolved ticket: [title](issues/NN-slug.md): gist -->

- [How published methods detect an earlier MP3 encode](issues/03-mp3-double-compression-research.md): prototype a grid contrast (active-coefficient count above 16-bit noise, exact MP3 filterbank, stereo L/R + M/S, offsets 0–575); the "second grid" for Upscales may coincide with the first, so keep that part exploratory.
- [New format chains in the corpus builder](issues/01-new-format-chains.md): `build_corpus.py --formats` adds AAC/Opus/V0/M4A chains to `corpus_holdout/`. Genuine M4A all ok. AAC 256 → FLAC 0/22 (FFmpeg AAC is full band), Opus 44/65 (smooth-lowpass veto), 128/V2 → V0 Upscales 1–2/22, real AAC → FLAC 3/5; ALAC is misread as lossy.
- [Build the Sealed Set](issues/02-build-sealed-set.md): `corpus_sealed/` is built and unscored: 36 unused sources (20 lossless incl. 48/24, 44.1/24 and 96/24; 12 MP3 from GOGO, Lavc/Lavf, non-LAME VBR, LAME 3.97/3.99, 22.05 and 48 kHz; 4 iTunes AAC), every chain plus `--short` and `--formats`, 840 manifest entries. The builder needed a PyAV 18 fix for 24-bit output.
- [Prototype the MP3-grid quantisation feature](issues/04-mp3-grid-prototype.md): the **Grid Contrast** works for **Transcodes**. On both tuning corpora (3 × 0.25 s, k = 2) genuine files reach at most z 1.86 and AAC/Opus at most 1.74, while 343 of 348 MP3 fakes score z ≥ 6, including every MP3 fake that fails today. Decided: z ≥ 6 is its own Fake rule on lossless containers, 4–6 gives Suspicious, and a missing grid never clears. Upscale grids coincide (offset 48), so a lattice test follows. The scan needs a speed-up to fit 0.3 s.
- [What the LAME tag's lowpass tells us about library MP3s](issues/07-lame-tag-lowpass.md): no verdict rule. 79 % of library MP3s have no tag and FFmpeg writes lowpass 0. A Cutoff far below the tag is either already Fake (123/135 at ≥ 250 kbps) or normal sfb21/bit starvation, and a match proves only that the encoder was told to cut there. Item 6 closes.
- [Collect genuine masters with a 19.4–19.8 kHz low-pass](issues/08-band-limited-masters.md): the share holds only 2 such albums (Victoria, Thank You Scientist; 2,555 tracks screened). Their features match LAME 256/320 Transcodes except through the measurable and ratio gates (Ferrier 256 looks identical), so the veto edge stays at 19.8 kHz. Whether such cliffs may become Suspicious goes to a grilling ticket.
- [ALAC M4A files are read as lossy AAC](issues/09-alac-read-as-lossy.md): fixed in `core/metadata.py` via `info.codec`, with tests. The 23 holdout ALAC files now take the lossless branch: 21 are Genuine Lossless, and Vangelis and Winston are Suspicious like their FLAC/WAV twins. Holdout ok goes 783 → 781 (fast) because the bug's false passes are gone. `corpus/` is unchanged at 246.
- [Catch MP3 → V0 Upscales](issues/10-vbr-upscales.md): 128 → V0 keeps the 128k/V5 lowpass at a bitrate no V5 reaches (≤ 150 kbps). Rule A (VBR, 16.2–16.85 kHz cliff, ≥ 170 kbps, 12–16 kHz holes ≥ 2 %) is now Fake in `core/`: holdout +11 ok in both modes, `corpus/` unchanged. The sfb21-cliff Upscales wait for grid depth (new ticket). V2 → V0 has no safe bitrate rule and goes to the lattice ticket. Below ~170 kbps it stays a known miss.
- [Tell Opus transcodes from band-limited masters](issues/11-opus-vs-band-limited.md): a steep, steady fine-spectrum edge at 20.02–20.12 kHz (Opus's and LAME 320's coded-band edge) is now Fake in `core/`, and the same edge at 19.98–20.02 kHz is Suspicious. 68/68 Opus fakes are caught, holdout gains +23 fast and +28 deep, `corpus/` is unchanged, and in the library only Robe's *Se nos lleva el aire* (unknown source) goes Suspicious.
- [Build the MP3-grid rule into core/](issues/12-build-mp3-grid-rule.md): the Grid Contrast is in `core/mp3_grid.py`. On lossless containers z ≥ 6 is Fake and 4–6 turns Genuine into Suspicious. `corpus/` goes 246 → 250 and the holdout goes 815 → 831 (fast) and 813 → 833 (deep), with no ok file lost. Genuine files reach at most z 1.87. Fast mode costs +0.1 s per lossless track and deep mode +20 % median.
- [Replace the measurable-band gate with a confidence bound](issues/05-hole-confidence-gate.md): the smooth-lowpass veto now uses a 99 % block-jackknife upper bound on the hole rates (coverage ≥ 0.1) instead of the 40 000-cell/0.2-coverage gate; the hole Fake rules keep the fixed gate. Holdout +8 fast / +7 deep (genuine Vangelis/Winston now Genuine), `corpus/` unchanged; Winston AAC256 → FLAC goes to FAIL (AAC-grid ticket), and 41–47 early-digital library tracks go Suspicious → Genuine.
- [Run the acceptance gate and runtime check for fast-mode escalation](issues/17-escalation-gate.md): passed. Holdout 839/839 unchanged per file except Winston's source (Suspicious → Genuine, fast); random library sample untouched; early-digital set escalates 64/122 for a +0.62 s median gap, over the 0.3 s budget for that kind of collection only.
- [Escalate borderline fast-mode verdicts](issues/06-fast-mode-escalation.md): fast lossless non-Fake verdicts in the veto zone (19.8–20.85 kHz brickwall, hole bound straddling or unmeasurable) are re-decided on 6 windows. No ok file lost; 11 early-digital library tracks move Suspicious → Genuine toward deep; the Django MP3 disagreements remain.

## Not yet specified

- **The 320k p50 branch on library LAME 320 files:** 16 albums are Fake only through `bw_p50 ≤ 17.5` while their p97 Cutoff (20.00–20.19) and LAME tag (20.5) both look genuine; mostly live intros. Look at spectrograms before deciding whether that branch over-fires on quiet material ([findings](assets/07-lame-tag-findings.md)).
- **The veto's slope ≥ 60 gate after the codec-edge rule:** Opus no longer depends on it, but synthetic 320k transcodes and eight hole-free, grid-free library CDs at 20.27–20.74 kHz still do (Fake today; [08 findings](assets/08-band-limited-findings.md)). Whether a grid- or edge-based check could replace that gate, and on what proof (Fake → Genuine needs both tuning corpora), isn't clear yet. Since the hole bound, 18 corpus fake file-modes pass the hole part of the veto and only the edge or grid keeps them Fake ([05 findings](assets/05-hole-bound-findings.md)), so holes can't be that replacement.
- **Calibration with a fitted model** (item 7, a measuring tool only): checking thresholds and calibrating confidences once the new features are settled.
- **Final check:** score the **Sealed Set** once, measure runtime against the budget, update the handoff.

## Out of scope

- A fitted model deciding verdicts in the app. Item 7 may only check thresholds and calibrate confidence (decided when charting).
- Relaxing the Baseline-Corpus rule, as option (a) did for the CBR limits. It was declined on 2026-12-08 and stays declined for this map.
