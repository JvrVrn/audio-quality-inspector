# Build the AAC-grid rule into core/

Type: task
Status: closed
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

## Resolution

Resolved 2026-12-18 on the desktop. Gate, margins and runtime: [18-aac-grid-build-findings.md](../assets/18-aac-grid-build-findings.md). Per-file data: [18-aac-grid-build-corpora.csv](../assets/18-aac-grid-build-corpora.csv).

**Built.** The scan is `core/aac_grid.py` (`aac_grid_contrast`), the prototype's budget config. It reproduces the prototype's z exactly on 30 corpus files. It is wired into `evaluate_track` after the MP3 grid, on lossless containers only:

- z ≥ 6 → Fake "Transcoded from AAC", unless the verdict is already Fake;
- z ≥ 4 turns a hole-free 19.6–19.8 kHz cliff back to Fake;
- z ≥ 4 turns Genuine into Suspicious "(Faint AAC Grid)";
- album consistency never clears a track with AAC z ≥ 4;
- the scan is skipped when the MP3 grid already reached z ≥ 6, and deep mode searches the 3 loudest windows.
- **Records:** `AnalysisResult.aac_grid_z / offset / shape`, and `run_corpus.py --features` gains `aac_z/offset/shape/drop`.
- **Tests:** 12 verdict tests and 10 feature tests on PyAV round trips (FFmpeg AAC, LAME, libopus, short excerpts, silence, clipping, phase shift). `test_analyzer_verdicts.py` passes 103/103 and `test_full_suite.py` 27/27.

**Gate: passed.** No ok file was lost, and nothing changed except the 23 projected files.

| corpus | fast ok | deep ok |
|---|---|---|
| `corpus/` | 250 → 250 (no verdict text changed) | 250 → 250 |
| `corpus_holdout/` | 839 → **862** | 839 → **862** |

- The 23 are the 22 FFmpeg AAC 256 → FLAC fakes plus Paula Cole, at z 22.4–55.9.
- Genuine lossless reaches 1.77 at most (short excerpts 1.97), MP3 → lossless 2.51 and Opus → lossless 1.56.
- Metheny stays the known miss (3.27 fast, 0.57 deep).

**Runtime** (desktop, paired, the median of 3 runs on the 9 library FLACs):

- **The AAC scan:** +0.098 s fast and +0.21 s deep (+10 %), within its targets.
- **The map's running totals** against the map's start: fast **+0.31 s** (0.28 → 0.59 s), right at the +0.3 s budget. Deep **+41 %** (1.74 → 2.42 s, up to +84 % on Morales), **over the +30 % budget**.
  - The MP3 grid costs 0.31 s deep here, the AAC grid 0.21 s and the codec edge 0.14 s.
  - The +32 % projected at the prototype used laptop numbers.
- The laptop wasn't available, so it wasn't measured.
- The overrun goes to a new decision ticket, [Bring deep mode back within the runtime budget](21-deep-runtime-budget.md).
