# Build the AAC-grid rule into core/

Type: task
Status: open
Assignee: Javier Verón
Blocked by: 13

## Question

Port the AAC **Grid Contrast** from `tests/proto_aac_grid.py` (`budget4`) into `core/` and wire it into `evaluate_track` next to the MP3 grid, as decided in [Prototype the AAC-grid variant](13-aac-grid-prototype.md). Work with `/tdd`.

- **Scan** (a new `core/aac_grid.py`, or a shared module with `core/mp3_grid.py` if that stays simple):
  - 2048-point MDCT at hop 1024 (TDAC fold + `scipy.fft.dct(type=4)`), sine and KBD (α = 4) long windows, all offsets 0–1023, k = 2, min(L+R, M+S).
  - One loudest stretch per stereo window from `decode_audio(..., stereo_out=...)`, scored by energy × clip-free share⁴.
  - Search 1 frame on the mid channel, both shapes. In fast mode every window is searched; in deep mode the 3 loudest of 8. Sum the curves on absolute offsets.
  - Candidates are the 3 best of the sum plus each searched window's best, per shape. Confirm each ±16 with min(LR, MS) on the next 2 frames of every window, and take z from the confirm counts only.
  - **Inconclusive** when no window has clip-free frames.
  - `scipy` is already a dependency (`core/analyzer.py` uses it).
- **Verdicts (lossless containers only):**
  - AAC grid z ≥ 6 → Fake "Transcoded from AAC", whatever the **Cutoff** (an existing Fake keeps its text, as with the MP3 grid);
  - 4 ≤ z < 6 turns Genuine into Suspicious;
  - a missing grid changes nothing.
  - Album consistency never clears a track with AAC grid z ≥ 4.
  - **Band-limited cliffs (from [Decide the verdict for hole-free 19.4–19.8 kHz cliffs](15-band-limited-suspicious.md)):** a hole-free 19.6–19.8 kHz cliff is Suspicious today, and a faint MP3 grid (z ≥ 4) turns it back to Fake. An AAC grid of z ≥ 4 must do the same, because AAC transcodes in that range are held only by their hole bounds now. Add a verdict test.
  - Lossy containers are not scanned. AAC `.m4a` files carry their own grid.
- **Runtime:** fast ≤ ~0.1 s per lossless track on the laptop. Skipping the scan when the track is already Fake through the MP3 grid is allowed. Deep about +12 %. Measure with `tests/run_worker_headless.py` on the laptop and give the map's running totals against the +0.3 s / +30 % budget.
- **Records:** `AnalysisResult.aac_grid_z` / `aac_grid_offset` / shape, and `run_corpus.py --features` columns.
- **Gate:** the map's acceptance gate on `corpus/` and `corpus_holdout/`. Expected: holdout 839 → ~862 in both modes, `corpus/` unchanged, no ok file lost. Add verdict tests from real PyAV round trips:
  - FFmpeg AAC 256 → FLAC → Fake;
  - a genuine full-band FLAC → no grid;
  - MP3 320 → FLAC → not graded by the AAC rule;
  - an Opus → FLAC → ungraded;
  - a short excerpt;
  - silence.

Done when the rule is in `core/` with tests, the gate passes, and the answer gives the before/after per corpus and the measured fast and deep runtimes.
