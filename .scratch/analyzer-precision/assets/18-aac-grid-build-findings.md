# AAC-grid rule in core/: gate and runtime

Ticket: [Build the AAC-grid rule into core/](../issues/18-build-aac-grid-rule.md). Measured 2026-12-18 on the desktop clone (Windows, 16 threads). Per-file data: [18-aac-grid-build-corpora.csv](18-aac-grid-build-corpora.csv).

## The port

- `core/aac_grid.py` is the prototype's `budget4` (`AAC_B4=1,2,3`) without the environment switches: one loudest stretch per window (energy × clip-free share⁴, stretch hop 4410 samples), 1 search frame at all 1024 offsets on the mid channel with both shapes, candidates = 3 best of the summed curve + each searched window's best per shape, confirm ±16 with min(LR, MS) on the next 2 frames of every window.
- **Same numbers as the prototype:** on 30 corpus files (6 AAC → FLAC and 24 random), fast and deep z match `13-aac-grid-corpora.csv` to the second decimal (max difference 0).
- **One fix:** the prototype filtered confirm starts that ran past a short stretch without filtering their candidate index with them, which would misassign counts on windows shorter than ~0.12 s. The port filters both together. No corpus file is that short, which is why the numbers still match.
- **Inconclusive:** `None` when no window has a clip-free search frame or no confirm frame is clip-free.
- **Wiring:** after the MP3-grid block in `evaluate_track`, lossless containers only.
  - The scan is skipped when the MP3 grid reached z ≥ 6.
  - Deep mode searches the 3 loudest windows (`AAC_DEEP_SEARCH_WINDOWS`), and fast and the escalated fast pass search every window.
  - z ≥ 6 → Fake "Transcoded from AAC" unless the verdict is already Fake.
  - z ≥ 4 on a hole-free 19.6–19.8 kHz cliff (Suspicious) → Fake.
  - z ≥ 4 on a Genuine verdict → Suspicious "(Faint AAC Grid)".
  - Album consistency skips tracks with AAC z ≥ 4.
- **Records:** `AnalysisResult.aac_grid_z / aac_grid_offset / aac_grid_shape`. `run_corpus.py --features` gains `aac_z / aac_offset / aac_shape / aac_drop` for every container.

## Tests

- **Verdict tests (12):**
  - full-band file → Fake, with its fields recorded;
  - 4–6 band → Suspicious;
  - no grid or a low z → stays Genuine;
  - Suspicious → Fake;
  - a missing grid never clears;
  - an existing Fake keeps its text;
  - a strong MP3 grid skips the scan;
  - a weak MP3 grid plus a strong AAC grid → Fake;
  - a band-limited cliff with a faint AAC grid → Fake;
  - lossy containers aren't scanned;
  - deep mode passes `search_windows=3`;
  - album consistency doesn't clear a faint grid.
- **Feature tests (10, real PyAV round trips):**
  - FFmpeg AAC 256 → FLAC, fast and deep (shape KBD);
  - a 70 s, three-window AAC → FLAC;
  - a genuine full-band FLAC;
  - a 3 s genuine excerpt and a 3 s AAC excerpt;
  - LAME 320 → FLAC and libopus 160 → FLAC (ungraded);
  - silence and fully clipped input (inconclusive);
  - the offset follows a shifted frame phase.
- `test_analyzer_verdicts.py` passes 103/103 and `test_full_suite.py` 27/27.

## Gate

Baseline = the claim commit on the same machine (`results.csv` saved before the run). No ok file went not ok, in either corpus or mode.

| corpus | fast ok | deep ok |
|---|---|---|
| `corpus/` | 250 → **250**/250 | 250 → **250**/250 |
| `corpus_holdout/` | 839 → **862**/910 | 839 → **862**/910 |

- **`corpus/`:** no verdict text changed at all.
- **Holdout:** exactly 23 files change in each mode, all FAIL → ok and all to Fake "Transcoded from AAC". They are the 22 FFmpeg AAC 256 → FLAC fakes (Winston included) plus Paula Cole's iTunes AAC → FLAC. Their z runs 22.4–55.9. Nothing else changed, Suspicious or Genuine included.
- **Margins (both modes, both corpora):**

| class | n | AAC z |
|---|---|---|
| genuine lossless (incl. ALAC, 24-bit, hi-res) | 98 | max **1.77** fast / 1.12 deep |
| genuine short excerpts | 46 | max **1.97** |
| MP3 → lossless | 359 | max **2.51** |
| Opus → lossless | 68 | max **1.56** |
| AAC → lossless | 60 | min **22.4**, except Metheny |

- **Metheny** (quiet live iTunes AAC → FLAC) stays the known miss: z 3.27 fast, 0.57 deep. It is not in the 4–6 band either, so it stays Genuine.
- No genuine or non-AAC file lands in the 4–6 band.

## Runtime (desktop, single process, nothing else running)

Paired: the median of 3 interleaved runs of `evaluate_track` per file on the 9 full-length library FLACs in `corpus/_sources`. Three commits were each imported from a clean worktree:

- **map start:** `fae6540`, the last commit before the map's first `core/` change;
- **HEAD:** the claim commit, before this ticket;
- **new:** the working tree.

| mode | map start | HEAD | new | AAC added | map total |
|---|---|---|---|---|---|
| fast | 0.28 s | 0.51 s | 0.59 s | **+0.098 s** median (max +0.15) | **+0.31 s** median (max +0.34) |
| deep | 1.74 s | 2.22 s | 2.42 s | **+0.21 s, +10 %** median | **+0.64 s, +41 %** median (max +84 %, Morales) |

- **The AAC scan meets its own targets:** ~+0.1 s fast and ~+10 % deep (target ~+12 %).
- **Map running totals on this desktop:** fast is at the +0.3 s budget (+0.31 s median). **Deep is over the +30 % budget at +41 %.** The +32 % projected in the prototype ticket used the laptop's +20 % for the MP3 grid. Here the earlier rules already cost +28 % before this ticket.
- **Where the added time goes** (cProfile, per track, fast / deep):

| rule | fast | deep |
|---|---|---|
| MP3 grid | 0.15 s | 0.31 s |
| AAC grid | 0.11 s | 0.21 s |
| codec edge | 0.02 s | 0.14 s |
| stereo decode for the grids | 0.02 s | 0.04 s |

  - The hole measurement, noise-floor step and spectrum costs are unchanged from the map's start.
- **Laptop not re-measured.** The ticket asked for laptop numbers; this session ran on the desktop. The deep-budget ticket carries the laptop measurement.
- **`run_worker_headless.py`** on all 19 `_sources` tracks: 0 errors and the same verdict counts (18 Genuine, 1 Fake). The per-track gap is 0.25 s fast median (p95 0.64) and 1.43 s deep median (p95 2.87). MP3 containers pay nothing.
