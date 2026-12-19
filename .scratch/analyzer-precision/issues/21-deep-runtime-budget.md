# Bring deep mode back within the runtime budget

Type: grilling
Status: closed
Assignee: Javier Verón
Blocked by: 18

## Question

With the AAC grid built, deep mode is **+41 %** slower than at the map's start on the desktop (median 1.74 → 2.42 s on the 9 library FLACs, up to +84 % on short tracks). The map's budget is ~+30 %, and the human accepted ~+32 % at the AAC-grid prototype on laptop numbers. Fast mode sits at +0.31 s against +0.3 s. See [Build the AAC-grid rule into core/](18-build-aac-grid-rule.md) and its [findings](../assets/18-aac-grid-build-findings.md).

Decide with the human whether to accept the overrun (and restate the budget) or cut deep-mode cost, and how. Per-track deep cost on the desktop: MP3 grid 0.31 s, AAC grid 0.21 s, codec edge 0.14 s, extra stereo decode 0.04 s.

Candidate cuts, each needing the acceptance gate if chosen:

- search only the loudest few deep windows in the MP3 grid, as the AAC grid already does;
- skip the AAC scan on any track that is already Fake;
- run the codec-edge Welch pass on fewer windows in deep mode.

Measure on the laptop too, where the earlier budget figures were taken, before deciding.

**After the lattice build (2026-12-18):** [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md) runs on MP3 containers only. On the 38 library MP3s the map's totals are +0.10 s fast and +9.4 % deep (median, paired, idle desktop). The lossless numbers above are unchanged.

## Resolution

Resolved 2026-12-19 on the Windows laptop. Profile, timings and gate: [21-deep-runtime-findings.md](../assets/21-deep-runtime-findings.md). Timing tool: `tests/proto_paired_runtime.py` (throwaway).

**Decided with the human:**

- **Cut the cost without touching detection.** None of the candidate cuts above was needed. `core/` gets speed-ups that don't change results, and the MP3 and AAC grid scans run in one background thread beside the spectrum analysis. The price is about 2 CPU cores instead of 1 for part of each lossless track.
- **The budget stays at ~+0.3 s fast and ~+30 % deep, judged on this laptop** (i7-10750H). The map's original figures match it. The desktop is about 3x faster and hid that fast mode was well over budget here (+0.81 s).

**Built** in `core/analyzer.py`:

- one percentile call instead of four, in-place dB conversion, and dB only for the bins the hole measurement uses;
- `_frame_grids`, the background scan;
- the display spectrogram is a copy, so a result no longer keeps the whole STFT alive.

Three new verdict tests cover a failing scan, silence, and that memory fix. `test_analyzer_verdicts.py` passes 122/122 and `test_full_suite.py` 27/27.

**Runtime** against the map's start (paired, median of 3):

| files | fast, HEAD → new | deep, HEAD → new |
|---|---|---|
| 9 library FLACs | +0.81 s → **+0.28 s** | +47 % → **+1 %** |
| 10 library MP3s | +0.14 s → **+0.03 s** | +10 % → **−10 %** |

**Gate: passed.** `corpus/` stays at 250/250 and `corpus_holdout/` at 897 (fast) and 898 (deep) of 910. No verdict, cutoff or feature value differs from HEAD on any of the 1,225 files.

**Still open:** tracks that escalate in fast mode run the analysis twice and weren't re-measured. The p50-branch fog graduated to [Check the p50-branch Fakes on library LAME 320 files](22-p50-branch-lame-320.md).
