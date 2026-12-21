# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A PySide6 desktop app that flags lossy transcodes disguised as better formats: MP3 → FLAC/WAV "fake lossless" files and low-bitrate MP3s re-encoded to 320 kbps. It decodes audio with PyAV, which bundles FFmpeg, so no system FFmpeg is needed. It then finds the spectral cutoff with an STFT and compares that cutoff with what the container claims.

## Commands

The local venv is at `.venv` (Windows layout: `.venv/Scripts/python.exe`). Both `app.py` and `tests/test_full_suite.py` re-launch themselves under `.venv` when PySide6/av can't be imported.

```powershell
.venv\Scripts\python.exe app.py                      # launch GUI
.venv\Scripts\python.exe app.py "D:\Music\Album"     # launch and scan paths immediately
.venv\Scripts\python.exe tests\test_full_suite.py    # main test suite (unittest, ~30s)
.venv\Scripts\python.exe tests\test_full_suite.py TestGUIComponents.test_numeric_columns_sort_numerically   # single test
.venv\Scripts\python.exe tests\test_analyzer_verdicts.py                         # verdict-rule tests (stubbed spectra)
.venv\Scripts\python.exe -X utf8 tests\run_corpus.py --root tests\test_samples\corpus --workers 6 --features   # score a labelled corpus
```

`run.bat` / `run.sh` create `.venv` and install `requirements.txt` on first run. There is no linter or build config.

- The test suite sets `QT_QPA_PLATFORM=offscreen` itself. Standalone GUI scripts need it set in the environment (`$env:QT_QPA_PLATFORM="offscreen"`).
- Most DSP tests build their own audio in temp dirs. They make real MP3s via PyAV's `libmp3lame`, then transcode those to FLAC. They don't depend on `tests/test_samples/`.
- The labelled corpora under `tests/test_samples/` are gitignored. `HANDOFF-analyzer-next-steps.md` describes them, the acceptance gate every change to `core/` must pass, the rules' margins and the known misses, and where the corpus backup lives.
- The untracked scripts `tests/test_dsp.py` and `tests/test_album_acoustic.py` import `soundfile`, which is **not** in `requirements.txt`, and they write into `tests/test_samples/`. `test_filter_crash.py` and `test_qfont_paint.py` run as plain scripts.

## Architecture

The pipeline goes one way: `core/` has no Qt imports, and `gui/` and `exporters/` consume `core.models`.

1. **`core/metadata.get_track_info`** (mutagen): builds the `TrackInfo`. `is_lossless` starts from the file extension (`LOSSLESS_EXTENSIONS`) and is then refined by mutagen's type (for example, MP4 is ALAC or AAC). `nominal_bitrate_kbps` is the bitrate the container claims, and the verdict logic compares the detected cutoff against it.
2. **`core/decoder.decode_audio`** (PyAV): returns mono float32. **Fast mode** on tracks over 45 s takes three windows of ~10 s at 20/50/75 % of the track, with short fades, so a quiet intro can't hide a cutoff. If seeking fails, it reopens the container and decodes sequentially. **Deep mode** decodes everything.
3. **`core/analyzer`**:
   - `_analyze_spectrum_details`: computes the STFT and keeps only "active" frames. It builds percentile profiles (p99/p97/p95/p50) and median-filters them. It then runs `_detect_brickwall_in_profile` on p97 and on p50 (p50 catches MP3 sfb21 zeroing when clipping splatter fills p97). Two special rules catch ~320k MP3 signatures that a plain cliff search misses: rule1 is a 20–20.5 kHz step above dither, and rule2 is sfb21 zeroing plus the 21.36 kHz PQMF cutoff. The brickwall search is capped at 20.65 kHz so genuine CD anti-alias filters (21+ kHz) don't trigger it.
   - `evaluate_track`: the verdict tree. It branches on lossless versus lossy container, then on cutoff, brickwall, dither and high-bitrate signals, and returns an `AnalysisResult` with a `VerdictCategory` (genuine/fake/suspicious/error). It never raises: decode failures become `ERROR` results. Digitally silent input becomes `SUSPICIOUS` "Inconclusive" with a cutoff of `0`.
   - Fast-mode escalation: a non-Fake fast lossless verdict whose cliff sits in the smooth-lowpass veto zone (19.8–20.85 kHz), with a 99 % hole bound that straddles the veto's limits or can't be measured, is decided again on 6 windows (`ESCALATED_WINDOW_FRACTIONS`).
   - MP3 grid (`core/mp3_grid.grid_contrast`): on lossless containers only, `evaluate_track` re-analyses the stereo windows that `decode_audio(..., stereo_out=[])` returns with the exact MP3 layer III filterbank at every granule offset. A strong grid (z ≥ 6) is Fake "Transcoded from MP3" whatever the cutoff, and 4–6 turns Genuine into Suspicious. Only the best stretch is searched at all 576 offsets; the other windows are scored around the offset it finds, which keeps fast mode at ~+0.1 s per track.
   - AAC grid (`core/aac_grid.aac_grid_contrast`): the same test with the AAC long-block MDCT (2048 points, hop 1024, sine and KBD windows) at every frame offset 0–1023, on lossless containers only, with the same thresholds: z ≥ 6 is Fake "Transcoded from AAC" and 4–6 turns Genuine into Suspicious. It is skipped when the MP3 grid already reached z ≥ 6. One frame per window is searched on the mid channel (only the 3 loudest windows in deep mode), and candidates are confirmed on the next 2 frames of every window, ~+0.1 s fast.
   - MP3 lattice (`core/mp3_lattice.lattice_scan`): on MP3 containers only, `evaluate_track` re-analyses 150 granules (deep: 300) of the stereo windows on the container's own granule grid and fits each band's values to the codec's quantiser ladder. The **lattice hit** is the share of eligible bands whose values also sit on an earlier lattice at least 1.68× coarser. With at least 100 eligible bands, a hit of 0.10 or more is Fake "Upscaled MP3 (re-encoded from a coarser MP3)". The grid is tried at offset 1 first, where every MP3 of the tuning corpora sits in the decoder's pts-based positions, and kept when its granules fit (at a wrong offset none do). Otherwise a 0.1 s Grid Contrast search finds it. It runs only when the verdict isn't already Fake, or is a 320k Fake that rests on a cliff LAME can leave itself (the median cliff, or a cutoff above 16.8 kHz), and a low hit clears nothing: Upscales cut from an excerpt have misaligned grids.
   - 320k MP3 cliffs: LAME can empty the top band of a genuine CBR 320 of a weak-treble recording. A 44.1 kHz CBR 320 MP3 with its cliff at 18.95–19.4 kHz (`LAME_EMPTIED_CLIFF_HZ`) is therefore Suspicious unless the lattice confirms an Upscale. Cliffs at 16.8–18.95 and 19.4–19.8 kHz stay Fake at confidence 0.75, and the latter are marked `high_cliff_only` for the album step. A 224/256k CBR cliff above 16.8 kHz is Fake at 0.75 too, since a genuine 256k encode of weak treble cuts at 18.8 kHz.
   - Both grid scans run in one background thread (`_frame_grids`) beside the spectrum analysis, because they need only the stereo windows. `evaluate_track` collects them with `.result()` in the lossless branch, so a scan failure still becomes an `ERROR` result.
   - `apply_album_consistency`: runs once after a batch. If at least 60 % of a folder (minimum 3 tracks) is genuine lossless reaching 20 kHz or more, it changes that folder's *suspicious* tracks with no brickwall to genuine. It never clears a FAKE, or a track with MP3 or AAC grid z ≥ 4. One kind of FAKE is softened to *suspicious*: a 320k MP3 marked `median_cliff_only` (Fake only through its median-spectrum cliff, "Fake 320k from ~170-220k VBR") or `high_cliff_only` (Fake only through a 19.4–19.8 kHz cliff), with no lattice support, when at least 60 % of the folder's other tracks are Genuine MP3s at 300 kbps or more.
   - The thresholds in these functions are tuned against the synthetic MP3 → FLAC cases in `test_full_suite.py` and the labelled corpora. After changing any threshold, re-run both test suites and the corpus gate in `HANDOFF-analyzer-next-steps.md`.
4. **`gui/worker.BatchScanWorker`** (`QThread`): walks the dirs, analyzes files one by one, and emits `sig_track_result` for each track. At the end it runs `apply_album_consistency`, which **mutates already-emitted result objects in place**, then emits `sig_batch_updated` so the GUI can refresh. Pause and cancel are flags checked between tracks.
5. **`gui/main_window.MainWindow`**: owns one worker at a time. Worker signals are queued, so they can arrive after a cancel. `_stop_worker()` clears `self.worker`, and every worker slot returns early when `_is_stale_signal()` is true. Keep that guard on any new worker-connected slot, and route worker signals through MainWindow slots rather than connecting them straight to widgets. `closeEvent` joins the thread, because destroying a running `QThread` aborts the process.
6. **`gui/table_model`**: `AudioTreeModel` is a hand-rolled tree (`RootNode` → `FolderNode` → `TrackNode`) that switches between flat and grouped-by-folder views by rebuilding inside `beginResetModel`. It auto-groups when a second folder appears, until the user toggles grouping themselves (`auto_group_enabled`). `AudioFilterProxyModel` relies on Qt's `setRecursiveFilteringEnabled`, so a folder row is shown when any of its tracks match. Sorting uses `AudioTreeModel.SORT_ROLE`, which gives numeric keys for numeric columns. `rowCount` must return 0 for `column > 0` parents, or the proxy crashes.
7. **`exporters/report_exporter`**: exports CSV, JSON and a self-contained HTML report. File names and explanations go through `html.escape` in the HTML.

Column indices (0 = Status … 10 = Explanation) are hard-coded in `table_model.data`, `_sort_key` and the widths in `main_window._setup_ui`. Keep them in sync with `AudioTreeModel.COLUMNS`.

## Conventions

- Platform-specific behaviour is gated on `sys.platform` (`darwin` / `win*` / other). Examples are `reveal_in_file_manager` and the `os.execv` venv re-launch in `app.py`. On Windows the re-launch uses a subprocess, because `execv` doesn't quote arguments that contain spaces.
- Backward-compat aliases exist and tests import them: `reveal_in_explorer`, `AudioTableModel`, `MainWindow.table_view`.
