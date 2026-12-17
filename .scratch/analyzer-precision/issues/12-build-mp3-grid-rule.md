# Build the MP3-grid rule into core/

Type: task
Status: closed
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

## Resolution

Built and gated (2026-12-17, laptop clone). Details: [12-grid-build-findings.md](../assets/12-grid-build-findings.md); per-file data in [12-grid-build-corpora.csv](../assets/12-grid-build-corpora.csv).

- **`core/mp3_grid.py`** holds the **Grid Contrast**, ported from `tests/proto_mp3_grid.py`.
  - **Speed-up:** the best-scoring clip-free stretch is searched at all 576 offsets, and the other windows are counted only within ±48 offsets of the offset it finds. Polyphase is a single float32 matmul, and the butterflies run on a lines-major layout. z is identical to the full search.
- **`decode_audio(..., stereo_out=list)`** returns unfaded stereo windows with absolute sample starts:
  - fast mode: the 3 fast windows, or the decoded span of a short track;
  - deep mode: 8 × 10 s windows;
  - L = R for mono sources.
- **`evaluate_track`, lossless containers only:**
  - z ≥ 6 → Fake "Transcoded from MP3" (an existing Fake keeps its text);
  - 4–6 turns Genuine into Suspicious "Faint MP3 Grid";
  - a missing grid changes nothing.
  - Album consistency never clears a track with z ≥ 4.
  - MP3 containers are not scanned.
- **Records:** `AnalysisResult.mp3_grid_z` / `mp3_grid_offset`, and `run_corpus.py --features` gains `grid_z/offset/drop/windows` for every container.
- **Tests:** 8 verdict tests and 6 feature tests on real PyAV round trips: quiet MP3 320 → FLAC, clipped loud MP3 → FLAC, 70 s three-window MP3 256 → FLAC, genuine full-band FLAC, AAC 256 → FLAC (ungraded), and silence. `test_analyzer_verdicts.py` passes 60/60 and `test_full_suite.py` 27/27.

**Gate:** baseline = HEAD on the same machine. No ok file went not ok, in either corpus or mode.

| corpus | fast ok | deep ok |
|---|---|---|
| `corpus/` | 246 → **250**/250 | 246 → **250**/250 |
| `corpus_holdout/` | 815 → **831**/910 | 813 → **833**/910 |

- **Newly caught:**
  - Horowitz 128/192/320;
  - BADBADNOTGOOD, Hedges, Robert Johnson, Skrillex 12 s, Amarok 12 s and Occulta 12 s V0;
  - the 6 s 128 files;
  - Goodman, Nick Cave and Albéniz library 320;
  - deep only: Django fromV2 24-bit, Piaf and Winston V0, Torrent 192 and Einaudi from256.
- **Margins:** genuine lossless max z 1.87 and AAC/Opus max 1.77. No file landed in the 4–6 band.
- **Still missed:** Garbarek 10 s 320 at z 3.75 (stays `partial`), and the 96 kHz resample.
- **Fast/deep disagreements** on the holdout fell from 10 to 4, and none of the four is an MP3 → lossless file.

**Runtime** (paired, the median of 3 runs on the 9 full-length library FLACs, single process):
- **Fast:** +0.09–0.10 s per lossless track (0.24 → 0.33 s median). MP3s pay nothing.
- **Deep:** +0.30 s median (+20 %; 1.66 → 1.93 s), and up to +56 % on short deep tracks (+0.38 s on 0.69 s).
- On the desktop's 4.9 s deep median, the same cost would be ≈ +6 %.

**For later tickets:**
- **Grid drop:** `grid_drop` is now measured against the median of the ±48 confirmed offsets, not all 576. For MP3 containers it is in `results.csv` for both modes.
- **The laptop has 8 GB RAM:** run corpora with ≤ 2–3 workers there.
