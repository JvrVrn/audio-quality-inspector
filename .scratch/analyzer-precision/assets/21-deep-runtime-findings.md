# Bringing deep mode back within the budget: findings

Ticket: [Bring deep mode back within the runtime budget](../issues/21-deep-runtime-budget.md). Measured 2026-12-19 on the Windows laptop (`C:\Entalto\Projects\audio-quality-inspector`, i7-10750H, 6 cores), nothing else running.

## The budget's machine is this laptop

The handoff's original figures (fast median 0.76 s, deep 4.9 s) match what this laptop measures for the map's start (`fae6540`): 0.79 s and 4.81 s. The AAC-grid and lattice builds were timed on a desktop about 3x faster, where the added seconds looked much smaller. On this laptop, HEAD (`41ccd6b`) was:

- **fast:** +0.81 s per lossless track, against +0.3 s (the desktop said +0.31 s);
- **deep:** +47 %, against +30 % (the desktop said +41 %).

So fast mode was over budget too, by more than deep mode.

## Where the time went

Seconds per track at HEAD, mean over the 9 library FLACs in `corpus/_sources`:

| stage | fast | deep | added by the map? |
|---|---|---|---|
| spectrum analysis (STFT, dB, percentiles, cliff search) | 0.48 | 2.70 | no |
| MP3 grid | 0.42 | 1.00 | yes |
| AAC grid | 0.27 | 0.55 | yes |
| hole measurement (mean over all 9; runs on some) | 0.11 | 0.77 | no |
| decode | 0.13 | 0.63 | partly (stereo windows) |
| codec edge | 0.06 | 0.42 | yes |
| noise-floor step | 0.13 | 0.30 | no |

The scans have little internal waste left: BLAS threads make no difference, and faster-looking count and filterbank variants weren't faster.

## What was built (no result changes)

- **Spectrum analysis:**
  - the four percentile profiles come from one `np.percentile` call, not four passes over the same array;
  - that array is C-contiguous and converted to dB in place;
  - it isn't copied when every frame is active.
- **Hole measurement:** dB values only for the 200 Hz - 19.5 kHz bins it uses.
- **Grid scans in one background thread:** they need only the stereo windows, so `_frame_grids` (MP3 grid, then the AAC grid unless MP3 z >= 6) runs beside the spectrum analysis. A lossless track uses about 2 cores for part of its scan. A failure in the thread still becomes an `ERROR` result, and silent input starts no scan.
- **Memory:** the display spectrogram is now a copy. As a view, it kept the whole STFT of every scanned track alive.

## Runtime

Paired with `tests/proto_paired_runtime.py`'s method: median of 3 interleaved runs per file, one process per version, all against the map's start.

| files | mode | map start | HEAD | new | HEAD added | **new added** |
|---|---|---|---|---|---|---|
| 9 FLAC | fast | 0.79 s | 1.57 s | 1.15 s | +0.81 s | **+0.28 s** (max +0.44) |
| 9 FLAC | deep | 4.81 s | 6.85 s | 4.72 s | +47 % (max +84 %) | **+1 %** (max +10 %) |
| 10 MP3 | fast | 0.67 s | 0.81 s | 0.71 s | +0.14 s | **+0.03 s** (max +0.07) |
| 10 MP3 | deep | 3.70 s | 4.00 s | 3.33 s | +10 % | **-10 %** |

- An earlier run of the same build gave +0.34 s fast and +2 % deep on the FLACs, so read fast as "about +0.3 s".
- Without the thread, the other speed-ups alone gave +0.78 s fast and +33 % deep.
- `run_worker_headless.py` on the 19 `_sources` tracks: 0 errors, the same verdict counts as before (18 Genuine, 1 Fake), 17 s fast and 73 s deep.
- **Not re-measured:** the tracks that escalate in fast mode. An escalated track runs the analysis twice, so it still costs more than the budget.

## Gate

Passed. The baseline is HEAD's own `results.csv` on this machine, and the comparison covers every column of `run_corpus.py --features` except the runtimes.

| corpus | files | fast ok | deep ok | cells that differ |
|---|---|---|---|---|
| `corpus/` | 269 | 250 → 250 of 250 | 250 → 250 of 250 | 0 |
| `corpus_holdout/` | 956 | 897 → 897 of 910 | 898 → 898 of 910 | 0 |

No per-file CSV is kept, because there is no difference to record.
