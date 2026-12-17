# Handoff: how to make the analyzer more precise

This replaces `HANDOFF-analyzer-corpus-findings.md`. Everything listed there as fixed is now in the code, pinned by `tests/test_analyzer_verdicts.py` and summarised below. This file covers only what is still open and how to attack it.

## Where it stands (2026-12-08)

| corpus | files scored | ok fast / deep | genuine called FAKE | role |
|---|---|---|---|---|
| `tests/test_samples/corpus/` | 250 | 246 / 246 | 0 | regression baseline; no ok file may go not ok |
| `tests/test_samples/corpus_holdout/` | 693 | 655 / 652 | 0 | tuning set (used twice now) |
| `tests/test_samples/corpus_final/` | 441 | 421 / 422 | 15 (file × mode) | seen once; **do not tune on it** |

`tests/test_full_suite.py` passes 24/24 and `tests/test_analyzer_verdicts.py` passes 35/35. Headless `BatchScanWorker` runs had no errors: fast median 0.76 s/track, deep median 4.9 s on full-length tracks.

### Tools

- `tests/build_corpus.py --root DIR [--sources DIR] [--no-synthetic] [--short]` builds the labelled chains (genuine, from128 … fromV0, `_sr44k`, `_from320_up96k`, `short/`) from the source files in `DIR/_sources/`.
- `tests/run_corpus.py --root DIR --workers 6 [--features] [--fast-only]` scores the corpus. It writes `results.csv` and `results.md` to `DIR`. `--features` also records the hole stats, p50 cliff, rule1/rule2 and the noise-floor step for every file, whether or not the verdict used them.
- `tests/run_worker_headless.py FOLDER [--mode fast|deep]` runs the GUI worker offscreen and reports errors, verdict counts, album-consistency changes and per-track time.
- Sources come from `\\192.168.1.254\home-server\media\music`. **That share is read-only: copy from it, never write.** Tracks already used are listed in `tests/test_samples/corpus*/_sources/*.source.txt`. Exclude them when picking new ones.
- `.gitignore` excludes all of `tests/test_samples/` (generated audio and the three corpora of copyrighted music) and `tests/output_reports/`. A fresh clone has no corpora. A backup of the whole `tests/` folder, taken on 2026-12-17, is at `\\192.168.1.254\home-server\backup\audio-quality-inspector-tests\tests\` (over `ssh home-server`: `backup\audio-quality-inspector-tests\tests\`). Copy `test_samples/` and `output_reports/` from it into `tests/`, and take the scripts from git. Rebuild with `build_corpus.py` only if the backup is lost too. Back up any new corpus (the Sealed Set, for example) to the same place.

### Rules in the analyzer, with the margins that matter

| rule (`core/analyzer.py`) | gate | genuine side | fake side |
|---|---|---|---|
| Codec holes (`_has_codec_holes`), lossless with no cliff | hf holes ≥ 1.5 % and hf/ref ratio ≥ 2.0, measurable (coverage ≥ 0.2, ≥ 40 000 cells) | max 1.2 % / 1.21 | weakest caught 1.66 % / 2.4; missed BADBADNOTGOOD V0 at ratio 1.9 |
| Smooth-lowpass veto, 19.8–20.85 kHz cliff | holes < 1.3 %, ratio < 1.45, slope < 60, measurable | Zappa slope 45–51 | Cream V0 holes 1.35–1.40 %; **Skrillex 320 → FLAC slope 58–59 passes as genuine** |
| Early-digital low-pass → SUSPICIOUS | band unmeasurable, cut ≥ 20.3 kHz, slope < 45 | Winston, Vangelis, Jarrett at 20.49–20.54 | every LAME 320 lowpass measured 19.95–20.2 |
| Noise-floor step (`_noise_floor_step`), lossless with no cliff | flat step ≥ 3.5 dB at 15.5–20.25 kHz; ≤ 19.6 kHz gives FAKE, above gives SUSPICIOUS | never fired on a genuine file in the three corpora | Horowitz 128/192 → FLAC still missed (the floor falls in stages) |
| CBR upscale limits (B2) | 256-class ≤ 19.0 kHz, 224-class ≤ 18.0, 320-class ≤ 19.8 | **known false hits:** Mertens CBR 256 at 18.82, Victoria and Iotunn CBR 320 at 19.75–19.80 | upscales at 18.6–19.6. Option (a), making these SUSPICIOUS, was **declined on 2026-12-08** |
| CBR 96→192 (B3) | p50 cliff ≤ 15.6 kHz and ref holes ≥ 3.5 % | p50 ≥ 16.03, holes ≤ 2.95 % | 4.2–6.4 % |
| VBR sfb21 exemption (A1) | VBR/ABR cliff at 15.9–16.2 kHz is not upscale evidence | – | 128 → V0 upscales are invisible |

## Can it be more precise? Yes. In order of expected gain:

### 1. A codec-forensics feature: MP3 quantisation on the MDCT grid (largest gain, research)

Almost every remaining miss is a case where the **spectrum shape cannot tell** a genuine file from a transcode:
- genuine band-limited masters against upscales (Mertens, Victoria, Iotunn);
- V0 → FLAC of dense material that reaches Nyquist (Miles Davis, BADBADNOTGOOD);
- music that ends at 6 kHz (Django, Robert Johnson, Goodman);
- Horowitz 128/192;
- Skrillex 320 → FLAC.

I checked whether the hole stats rescue the MP3-to-MP3 case. **They don't.** A genuine CBR 256 or 320 has its own codec holes (hf 2–6 %, ratio 2–9), and so does an upscale (ratio 0.5–6). Mertens genuine measures 2.21 % / 3.13, right among the fakes. Cutoff, p50 and slope overlap too. Threshold tuning on the current features has run out.

The standard approach in audio forensics is to look for the previous codec directly. An MP3 decoder reconstructs audio from quantised MDCT coefficients on a fixed 576-sample granule grid. Re-analyse the decoded audio with MP3's own hybrid filterbank, or a plain 1152-window MDCT as an approximation, at each offset 0–575. At the true offset, the coefficients cluster on quantiser steps, and many are exactly or near zero. At other offsets they look continuous. This survives export to FLAC or WAV and a 320 re-encode, and it does not care where the cutoff is. See the "MP3 double compression detection" literature (Yang, Shi & Huang 2009; Qiao et al. 2013, using the statistics of small MDCT coefficients) and the "compression history" work on audio.

How to approach it:
- First, use the `prototype` skill and a throwaway script under `tests/`. Compute a "grid-aligned zero ratio" (offset peak against the median over offsets) for the genuine and fake chains in `corpus/` and `corpus_holdout/`.
- Check separation on the hard cases above before touching `core/`.
- Expect TPDF dither on 16-bit export (the corpus fakes are dithered, as Audacity does by default) to blur coefficients near zero in quiet bands. Measure on loud frames and low bands first.
- For MP3 → MP3 upscales, look for a *second* grid. The new encode shares the grid with the old one only if the frames line up, and PyAV's encoder padding (576 + 529 samples) usually shifts it. A peak at a non-zero offset would be strong upscale evidence.
- If it separates, add it as positive evidence in `evaluate_track`. Use it first to upgrade SUSPICIOUS to FAKE and to clear the B2 false hits (that addresses the declined option (a) with data instead of a threshold), and only then as a standalone FAKE rule.
- Cost: one MDCT per offset is too slow. Search offsets on 2–3 s of audio, then measure at the best offset on the rest.

The same idea applies to AAC (1024-sample grid, 2048 window) once item 4 adds AAC chains.

### 2. Replace the hard "measurable" gate with a confidence measure

The hole rule switches off below 40 000 cells or below 0.2 coverage. That one gate causes most of the misses on quiet and short files (`short/`, Hedges V0 fast at 39 517 cells with ratio 3.3, Miles Davis V0 fast). It also forces the early-digital rule and the Skrillex and Nick Cave verdicts into guesswork.
- Treat the hole counts as binomial, put a confidence interval on the hf/ref ratio, and decide on the interval's lower bound (for FAKE) or upper bound (for the smooth veto) instead of cell count.
- Short noisy files then fall to "inconclusive" automatically, and strong evidence from 30 000 cells still counts.
- In deep mode, pool cells across the whole track. Genuine short files reached a ratio of 1.34 at ~14 000 cells, so check the interval width on the genuine short files first.

### 3. Escalate borderline fast-mode verdicts

Fast and deep mode disagree on about 1 % of files (Albéniz library MP3: fast "Upscaled from ~128k", deep GENUINE; Einaudi from256.wav; Django fromV2). Fast mode decodes 3 × 10 s.
- When a fast verdict lands near a gate (cliff within ±0.15 kHz of a limit, ratio within 0.3 of 2.0, or the band unmeasurable), decode 3 more windows and decide on the pooled data.
- This only costs time on the few borderline files. Measure it with `run_worker_headless.py`.

### 4. Cover formats the corpora never exercised

None of these exist in any corpus yet, so the app's behaviour on them is unknown. Add the chains to `build_corpus.py` before writing rules for them:
- AAC → FLAC (PyAV `aac` at 128/256, and real iTunes M4A from the share). AAC's lowpass and hole pattern differ from LAME's, and the hole rule was tuned only on MP3.
- Opus → FLAC. Opus always low-passes at 20 kHz, which falls exactly in the 19.8–20.85 kHz branch.
- VBR re-encodes (128 → V0, V2 → V0): the known blind spot of the A1 exemption.
- Genuine M4A AAC and ALAC: the `is_lossless` refinement in `core/metadata.py`.

### 5. More genuine band-limited masters before moving any edge

- Victoria (Alia Vox, gentle 19.7 kHz master low-pass) is still FAKE, because the smooth veto starts at 19.8 kHz. Moving the edge down on one album would be fitting.
- Collect 5–10 genuine masters with a 19.4–19.8 kHz low-pass first (early-90s CDs, Harmonia Mundi and Alia Vox early music, ECM) and check them with `run_corpus.py --features`.

### 6. Use the encoder's own metadata where it exists

The LAME tag stores the lowpass the encoder used. In the Xing/Info frame, the byte after the 9-byte encoder string holds it in units of 100 Hz. For **library** MP3s with a LAME tag, an audio cutoff far below the tag's lowpass suggests the source was already band-limited. That is an upscale, or a band-limited master, so on its own it means SUSPICIOUS, not FAKE. A cutoff that matches the tag supports "genuine". Note: files PyAV encodes write `Lavc` with lowpass 0, so test this only on the library MP3s in `_sources/`. Files without a header (OMT, iTunes, BladeEnc) have nothing to read.

### 7. Calibrate confidence from the data instead of by hand

The three `results.csv` files (with `--features`) hold about 1 400 labelled rows of features. After items 1–2:
- fit a small model (logistic regression or a depth-3 tree), trained on `corpus/` + `corpus_holdout/` and tested on a new set;
- use it to check whether the hand thresholds sit near the optimum, and to turn the fixed confidences (0.6, 0.8 …) into calibrated ones.

Keep the shipped logic as readable rules. The model is a measuring tool, not a replacement.

## How to validate any change

1. Re-run both tuning corpora after every change. `corpus/` must stay at 246/250 with no ok file going not ok, and `corpus_holdout/` must not get worse:
   ```powershell
   .venv\Scripts\python.exe -X utf8 tests\run_corpus.py --root tests\test_samples\corpus --workers 6 --features
   .venv\Scripts\python.exe -X utf8 tests\run_corpus.py --root tests\test_samples\corpus_holdout --workers 6 --features
   ```
   Copy `results.csv` aside before each run if you want a diff, because the run overwrites it.
2. Run `tests\test_full_suite.py` and `tests\test_analyzer_verdicts.py`, and add a verdict test for each new rule (stub the spectrum as `HeldOutRuleTests` does).
3. `corpus_final/` has already been looked at once. For a real out-of-sample check after the next round, **build a fourth set** from the share (new albums, excluding every `_sources/*.source.txt`), score it once, and report it without tuning on it.
4. Check runtime with `tests\run_worker_headless.py` (deep mode on long hi-res files is the worst case, ~15 s).

## Unverified library files (possible real-world upscales, worth a spectrogram look)

- `corpus/_sources/mp3_256cbr_isaak.mp3`: LAME `-b 256` tag, but the audio cuts at 18.77 kHz.
- `corpus_holdout/_sources/mp3_320nohdr_live_ironmaiden.mp3`: cut 18.99–19.46 kHz.
- `corpus_final/_sources/mp3_omt_48k_320nohdr_porcupine_nil.mp3`: cut 18.98 kHz; its sibling album is 19.8–20.0.
- `corpus_holdout/_sources/mp3_320nohdr_piano_albeniz.mp3`: fast and deep disagree (see item 3).
