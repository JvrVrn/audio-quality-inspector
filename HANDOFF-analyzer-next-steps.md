# Handoff: the analyzer after the precision map

The analyzer-precision wayfinder map (`.scratch/analyzer-precision/map.md`, 27 tickets, `fae6540` → `0bfc5ed`) worked through the seven items of the previous version of this file. Each decision, with its measurements, lives in its ticket under `.scratch/analyzer-precision/issues/`, and each ticket's assets are in `assets/`. This file summarises:

- what the analyzer does now;
- the margins that matter;
- what the map left as known misses;
- how to validate the next change.

## Where it stands (2026-12-21, desktop, `0bfc5ed`)

| corpus | files scored | ok fast / deep | at the map's start | genuine called Fake (fast / deep) | role |
|---|---|---|---|---|---|
| `tests/test_samples/corpus/` | 250 | **250 / 250** | 246 / 246 | 0 / 0 | the **Baseline Corpus**: no ok file may go not ok |
| `tests/test_samples/corpus_holdout/` | 910 | **897 / 898** | 783 / 775 | 0 / 0 | **Tuning Corpus**, now with AAC, Opus, V0, M4A and ALAC chains |
| `tests/test_samples/corpus_final/` | 441 | **427 / 426** | 421 / 422 | 5 / 4 | seen; report only, **do not tune on it** |
| `tests/test_samples/corpus_sealed/` | 804 | **794 / 789** | not scored | 0 / 3 | the **Sealed Set**, scored once at the end of the map |

- **Lost ok files:** none on the two tuning corpora since the map's start. On `corpus_final/`, one library V0 → 320 Upscale went from Fake to Suspicious; that was the intended cost of the 18.95–19.4 kHz rule.
- **Tests:** `tests/test_analyzer_verdicts.py` passes 154/154 and `tests/test_full_suite.py` 27/27.
- **Details:** the Sealed Set and the final gate are in `.scratch/analyzer-precision/assets/27-final-check-findings.md`.

**Runtime**, against the map's start. The budget is ~+0.3 s per track fast and ~+30 % deep, judged on the Windows laptop (i7-10750H). The desktop is 1.7–2.6x faster.

- **Lossless:**
  - laptop at ticket 21: +0.28 s fast, +1 % deep;
  - desktop at `0bfc5ed`: +0.19 s fast, +7 % deep;
  - the laptop estimate at `0bfc5ed` is about **+0.3 s fast and +0 % deep**.
- **MP3:** no slower than the map's start in fast mode, and −18 % in deep. MP3 cliff Fakes that also pay the lattice scan cost about +0.1 s more on the laptop.
- **Fast-mode escalation** costs early-digital collections +0.6 s per track. The human accepted that.
- **The grid scans** run in a background thread, so a lossless track uses about 2 cores for part of its analysis.

## Tools

- **`tests/build_corpus.py --root DIR [--sources DIR] [--no-synthetic] [--short] [--formats]`** builds the labelled chains from `DIR/_sources/`. `--formats` adds AAC 128/256, Opus, MP3 → V0 Upscales, genuine AAC/ALAC M4A and real AAC → FLAC.
- **`tests/run_corpus.py --root DIR --workers 6 [--features] [--fast-only]`** scores a corpus and writes `results.csv` and `results.md` into `DIR`. Each row carries the verdict, confidence and runtime per mode, and the fast verdict before the album step.
  - `--features` adds every rule input: hole stats and their 99 % bounds, p50 cliff, rule1/rule2, noise-floor step, codec edge, MP3 and AAC **Grid Contrast**, and the MP3 **Lattice Hit**. They are recorded whether or not the verdict used them.
  - Copy `results.csv` aside before a run if you want a diff.
- **`tests/run_worker_headless.py FOLDER [--mode fast|deep]`** runs the GUI's worker offscreen and reports errors, verdict counts, album-step changes and per-track time.
- **`tests/proto_paired_runtime.py FILES_GLOB DIR/start DIR/head . --reps 3`** times several exported versions of `core/` against each other, interleaved. This is how the budget is measured. Run it with nothing else running.
- **The `tests/proto_*.py` scripts** are the map's throwaway prototypes. Each one's ticket says what it measured.
- **Sources** come from `\\192.168.1.254\home-server\media\music` (`\\100.118.202.2\...` over Tailscale, or `ssh home-server`).
  - **That share is read-only.** Tracks already used are listed in `tests/test_samples/corpus*/_sources/*.source.txt`.
  - The share mangles names that contain `:`. Copy such files with `tar` on the server, into `~` rather than `/tmp`, then `scp` the archive down.
- **`.gitignore` excludes `tests/test_samples/` and `tests/output_reports/`.**
  - The backup is at `\\192.168.1.254\home-server\backup\audio-quality-inspector-tests\tests\`. It holds `corpus/`, `corpus_holdout/` (956 entries), `corpus_final/` and `corpus_sealed/`.
  - Restore only `test_samples/` and `output_reports/` from it, and take the scripts from git.

## How a verdict is reached, with the margins that matter

The thresholds are in `core/analyzer.py` unless a module is named. The tickets named in brackets hold the measurements behind them.

### Lossless containers (FLAC, WAV, AIFF, ALAC)

| rule | gate | genuine side | fake side |
|---|---|---|---|
| MP3 **Grid Contrast** (`core/mp3_grid.py`) [12, 20] | z ≥ 6 → Fake "Transcoded from MP3"; z 4–6 turns Genuine into Suspicious and keeps a band-limited cliff Fake | max z 1.79–1.87 on all corpora | 343 of 348 prototype MP3 Transcodes at z ≥ 6 (the parity fix raised the medians further); Garbarek 10 s 320 at z 3.75 is still missed |
| AAC **Grid Contrast** (`core/aac_grid.py`) [13, 18] | same thresholds, sine and KBD windows, skipped when the MP3 z is ≥ 6 | z ≤ 2 | FFmpeg AAC ≥ 22, library AAC 32–76; quiet live Metheny 3.3 is missed |
| **Codec Holes**, no cliff | hf ≥ 1.5 % and hf/ref ≥ 2.0 on a **Measurable Band** (coverage ≥ 0.2, ≥ 40 000 cells) | max 1.2 % / 1.21 | weakest caught 1.66 % / 2.4 |
| Smooth-lowpass veto, cliff at 19.8–20.85 kHz [05, 25] | the 99 % block-jackknife upper bounds of hf holes < 1.3 % and hf/ref < 1.45 (coverage ≥ 0.1) | slope < 60: Genuine (Band-Limited Master). Steeper with no grid and no codec edge: Suspicious | a bound over its limit → Fake "~320k MP3". **Knife-edge:** Vollenweider (Sealed Set, deep) at 1.31 % and Victoria's 12 s excerpt are genuine masters called Fake here |
| Fast-mode escalation [06, 17] | a non-Fake fast verdict in the veto zone whose bound straddles a limit or can't be measured is decided again on 6 windows | moves early-digital masters toward the deep verdict | +0.6 s on such collections |
| Band-limited Suspicious, 19.6–19.8 kHz [15] | clean hole bounds, slope < 60, both grids at z < 4 | Victoria and Thank You Scientist masters | a grid at z ≥ 4 makes it Fake again; LAME 256 at 44.1 kHz (19.25–19.5 kHz) stays out of range |
| Early-digital low-pass → Suspicious | band unmeasurable, cut ≥ 20.3 kHz, slope < 45 | Winston, Vangelis, Jarrett at 20.49–20.54 | every LAME 320 low-pass measures 19.95–20.2 |
| Codec edge (Opus, LAME 320) [11] | steep, steady fine-spectrum edge (drop ≥ 9 dB): 20.02–20.12 kHz → Fake; 19.98–20.02 → Suspicious | one library album (Robe) in the Suspicious window | 68/68 Opus Transcodes |
| **Noise-Floor Step** | flat step ≥ 3.5 dB at 15.5–20.25 kHz; ≤ 19.6 kHz → Fake, above → Suspicious | never fired on a genuine file | Horowitz 128/192 → FLAC (the floor falls in stages) |
| Album step (`apply_album_consistency`) | ≥ 60 % of a folder (≥ 3 tracks) is Genuine Lossless reaching 20 kHz | clears Suspicious tracks with no brickwall and grids at z < 4 | never clears a Fake |

### MP3 containers

| rule | gate | genuine side | fake side |
|---|---|---|---|
| CBR cliff limits | 224-class ≤ 18.0 kHz and 256-class ≤ 19.0 kHz → Fake; a cliff above 16.8 kHz gets confidence 0.75 | **false hit:** Mertens CBR 256 at 18.82 | Upscales at 18.6–19.6 |
| 320k cliffs at 44.1 kHz CBR [23, 24] | 18.95–19.4 kHz → Suspicious unless the lattice confirms. 16.8–18.95 and 19.4–19.8 → Fake at 0.75, with the lattice tried. 19.4–19.8 is marked `high_cliff_only` | LAME 3.97–3.100 empties the top band of weak-treble genuine 320s (67 of 217 encodes land in 18.95–19.4) | V0/256k Upscales start at 19.46; V2/192k end by 18.86 |
| 320k median cliff (p50 branch) [22] | "Fake 320k from ~170-220k VBR", marked `median_cliff_only` | album step: becomes Suspicious when the lattice doesn't confirm and ≥ 60 % of the folder's other tracks are Genuine MP3s at ≥ 300 kbps | — |
| CBR 96 → 192 (B3) | p50 cliff ≤ 15.6 kHz and ref holes ≥ 3.5 % | p50 ≥ 16.03, holes ≤ 2.95 % | 4.2–6.4 % |
| VBR sfb21 exemption (A1) | a VBR/ABR cliff at 15.9–16.2 kHz is not Upscale evidence | — | the sfb21-cliff 128 → V0 Upscales are left to the lattice |
| Rule A, 128 → V0 [10] | VBR cliff at 16.2–16.85 kHz, ≥ 170 kbps, ref holes ≥ 2 % → Fake | Cream V5 at 150 kbps | below ~170 kbps it's a known miss |
| MP3 **Lattice Hit** (`core/mp3_lattice.py`) [14, 19] | ≥ 100 eligible bands and hit ≥ 0.10 → Fake "Upscaled MP3". 150 granules in fast mode, 300 in deep. Runs when the verdict isn't Fake already, or is a 320k cliff Fake LAME could leave. A low hit never clears | max 0.042 (0.082 in the prototype) | synthetic Upscales have medians of 0.18–0.55; Isaak's library 256 scores 0.21 |

AAC M4A files take the generic lossy branch. ALAC is read as lossless through `info.codec` [09].

**Confidences** are hand values. Ticket 26 found that the corpora can't calibrate them, but that their order is mostly right. Fakes that rest only on a cliff LAME can leave itself are at 0.75. Genuine 320 kbps is at 0.90, the same as below 320.

## Known misses the map left

None of these can be fixed by moving a threshold. Each needs new evidence.

1. **Genuine Band-Limited Masters near the veto's hole bound.** In deep mode, Vollenweider measures 1.31 % against the 1.30 % limit. Victoria's 12 s excerpt also crosses it. Both are genuine masters with no grid and no codec edge, called Fake at confidence 0.88. A margin band around the bound that leads to Suspicious would fit "prefer Suspicious to a guess". It would have to pass the gate on the tuning corpora, never on the Sealed Set.
2. **CBR Band-Limited Masters in MP3 containers.** Mertens CBR 256, Victoria and Iotunn CBR 320 have cliffs inside the Upscale ranges and lattice hits like genuine files. The Baseline-Corpus rule keeps them Fake. Option (a), making them Suspicious, was declined on 2026-12-08.
3. **Library-source Upscales.** The source MP3 was cut from an excerpt, so its grid doesn't align with the second encode, and the Lattice Hit stays at genuine levels (0.015–0.026). Sealed-Set examples: GOGO 128, Lavf VBR, and non-LAME VBR → 320/256. The holdout has Neil Young, Blade, Cocteau and the iTunes Fugazi files. These fall to the cutoff rules only, and pass when the source's cutoff fits the target bitrate. A lattice search over offsets, rather than the container's own grid, is the untried idea. Its cost is unknown.
4. **Narrow-band historic recordings** (Django, R. Johnson). These have no eligible lattice bands, and the cutoff says nothing when the music ends at 6–10 kHz. Fast and deep still disagree on Django V2 and V2 → V0. Below ~170 kbps, 128 → V0 looks like a genuine V4/V5.
5. **Missed AAC grid in fast mode.** One Sealed-Set AAC 256 → FLAC scores fast z 0.33 against deep 37. Quiet material like Metheny's stays at z ~3.
6. **Short genuine excerpts** (8–12 s) in the veto zone stay Suspicious, because their hole bound is too wide. That is the intended outcome.
7. **Gentle low cutoffs on quiet choral material.** In deep mode, Fauré's genuine master reads a slope-15 cutoff at 17.85 kHz on a band with almost no signal (coverage 0.04), so it is Suspicious.
8. **Non-44.1 kHz MP3 expectations.** A 22.05 kHz MPEG-2 MP3 (Sealed Set Dylan 160k) is read against 44.1 kHz cutoff expectations and called Fake. The Sealed Set's "→ 320 / → 256" chains from it are really 160 → 160, because MPEG-2 stops at 160 kbps. Their "fake" label is wrong.

## Leads for a next effort (undecided)

- Treat the veto's hole bound as a band rather than a line: inside the band → Suspicious (miss 1). This is the only lead the Sealed Set points at directly.
- A lattice offset search for library-source Upscales (miss 3), within the fast-mode budget.
- Scale the cutoff expectations to the sample rate for MPEG-2 and 2.5 files (miss 8).
- More windows for the fast AAC grid search, measured against the +0.3 s budget (miss 5).
- A new **Sealed Set** before the next round. The current one has now been scored, so it joins `corpus_final/` as "seen, report only".

## How to validate any change

1. Re-run both tuning corpora after every change to `core/`. No ok file on `corpus/` may go not ok, and `corpus_holdout/` must not get worse:
   ```powershell
   .venv\Scripts\python.exe -X utf8 tests\run_corpus.py --root tests\test_samples\corpus --workers 6 --features
   .venv\Scripts\python.exe -X utf8 tests\run_corpus.py --root tests\test_samples\corpus_holdout --workers 6 --features
   ```
   Compare per file against a saved `results.csv`; `tests\proto_final_check.py START.csv HEAD.csv` lists lost files and category moves.
2. Run `tests\test_full_suite.py` and `tests\test_analyzer_verdicts.py`, and add a verdict test for each new rule. Stub the spectrum as the existing rule tests do.
3. Measure runtime paired against the previous build with `tests\proto_paired_runtime.py`, on the laptop if the change touches fast mode.
4. **Strictness:** new evidence may upgrade Suspicious to Fake or Genuine. Flipping Fake to Genuine needs proof on both tuning corpora. Prefer Suspicious to a guess.

## Unverified library files (worth a spectrogram look)

- `corpus/_sources/mp3_256cbr_isaak.mp3`: LAME `-b 256`, cut at 18.77 kHz, Fake, and the lattice agrees (hit 0.21). It is very likely a real-world Upscale.
- `corpus_holdout/_sources/mp3_320nohdr_live_ironmaiden.mp3`: cut at 18.99 kHz, Fake in both modes, lattice hit 0.016.
- `corpus_final/_sources/mp3_omt_48k_320nohdr_porcupine_nil.mp3`: cut at 18.98 kHz, Fake. Its sibling album is Genuine at 19.8 kHz.
- `corpus_holdout/_sources/mp3_320nohdr_piano_albeniz.mp3`: fast mode says "Fake 320k from ~128k" and deep mode says Genuine.
- `corpus_sealed/_sources/mp3_320nohdr_48k_knopfler_live.mp3`: Fake through the median cliff.
