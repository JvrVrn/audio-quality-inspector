# Build the MP3-grid rule into core/

Type: task
Status: open
Assignee: Javier Verón
Blocked by: 04

## Question

Port the **Grid Contrast** from `tests/proto_mp3_grid.py` into `core/` and wire it into `evaluate_track` as decided in [Prototype the MP3-grid quantisation feature](04-mp3-grid-prototype.md). Work with `/tdd`.

- **Decoder:** a stereo decode of the fast-mode windows, alongside today's mono path, keeping absolute sample positions. Short files (< 45 s) are one window. Mono sources use L = R.
- **Scan:** the exact layer III filterbank, k = 2, all bands, min(L+R, M+S). Search the loudest clip-free stretch. Combine the windows on absolute offsets and take the robust z against ±16 neighbours. Report **Inconclusive** (no grid evidence) when no window has clip-free granules.
- **Runtime:** get the fast-mode scan to ≤ 0.3 s per track. The candidate is a full 576-offset search on one window, then scoring the other windows only at granule starts within ±1 of the found offset's class. Deep mode uses more windows within +30 %. Measure with `tests/run_worker_headless.py`.
- **Verdicts (lossless containers only):**
  - z ≥ 6 → Fake "Transcoded from MP3", whatever the **Cutoff**;
  - 4 ≤ z < 6 turns a Genuine verdict into Suspicious;
  - a missing grid never clears anything.
  - MP3 containers are untouched.
- **Records:** add the grid z and offset to `AnalysisResult` and to `run_corpus.py --features`.
- **Gate:** the map's acceptance gate on `corpus/` and `corpus_holdout/`, plus verdict tests for the new rule: a quiet MP3 320 → FLAC, a clipped loud MP3 → FLAC, a genuine full-band file, and an AAC → FLAC that must stay ungraded by the rule.

Done when the rule is in `core/` with tests, the gate passes, and the answer gives the before/after per corpus and the measured fast and deep runtimes.
