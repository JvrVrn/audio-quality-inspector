# Calibration with a fitted model: findings

Ticket: [Check the thresholds and calibrate the confidences with a fitted model](../issues/26-calibrate-confidence.md). Measured 2026-12-21 on the desktop clone at `63f1b84` (all rules on the map built).

**Fresh runs** (`run_corpus.py --features`, now with a confidence column):

| corpus | fast | deep |
|---|---|---|
| `corpus/` | 250/250 | 250/250 |
| `corpus_holdout/` | 897/910 | 898/910 |
| `corpus_final/` (report only) | 427/441 | 426/441 |

**Tools:**

- `tests/proto_calibration.py` reports per-path precision, threshold margins, a depth-3 CART tree and an L2 logistic regression. It uses numpy only, because the venv has no scikit-learn. Its full output is in [26-calibration-report.md](26-calibration-report.md), with per-path CSVs [train](26-paths-train.csv) and [final](26-paths-final.csv).
- `tests/proto_cutoff_stability.py` measures the Cutoff spread across 5 s chunks. Results: [corpora](26-cutoff-stability-corpora.csv), [library masters](26-cutoff-stability-library.csv).

A **path** is (container family, category, verdict text with numbers masked, confidence). That is close to one path per branch of `evaluate_track`, without changing `core/`.

## 1. Thresholds: the data doesn't move any of them

**The fitted models don't beat the rules.** Accuracy for Fake versus not Fake:

| family | shipped rules (train / test) | depth-3 tree | tree, genuine errors ×5 | logistic regression |
|---|---|---|---|---|
| lossless | 0.997 / **0.996** | 0.989 / 0.960 | 0.986 / 0.970 | 0.995 / 0.983 |
| MP3 | 0.986 / **0.963** | 0.929 / 0.951 | 0.929 / 0.951 | 0.966 / 0.959 |

Train is `corpus/` + `corpus_holdout/`, both modes. Test is `corpus_final/`. Both lossless trees call 14–19 genuine test rows Fake, and the rules call 2 Fake.

**What the trees choose.**

- **Lossless.** The trees split on MP3 grid z 1.8–2.75, AAC grid z 2.6, `hf_holes` ~0.8 % and slope ~36. These are the same signals the rules use. The grid splits sit lower than the shipped 6, but lowering the Fake threshold toward 3.5 would gain one corpus file in two modes: Garbarek 10 s 320 → FLAC at z 3.71, Suspicious today.
- **MP3.** The first split is the lattice at 0.045–0.077, against the shipped 0.10.
  - Lowering the threshold to 0.05–0.08 changes **no verdict on any corpus**, because every Upscale in that range is already Fake through a cliff rule.
  - Genuine files reach at most 0.042 on the tuning corpora and 0.036 on `corpus_final/`, so the 0.10 threshold keeps more than twice that margin.

**Margins per threshold**, from the tuning corpora, then `corpus_final/`:

| threshold | genuine extreme | relevant fakes | verdict |
|---|---|---|---|
| MP3 grid z 4 / 6 | max 1.79 / 0.82 | 8 / 718 below 4 | keep |
| AAC grid z 4 / 6 | max 1.97 / 1.04 | 2 / 120 below 4 (Metheny fast 3.27, deep 0.57) | keep |
| lattice 0.10 | max 0.042 / 0.036 | 17 between 0.042 and 0.10, all Fake already | keep |
| veto `hf_upper` 1.3 | max 0.95 / **1.87** | 157 / 375 below 1.3; grid and edge keep them Fake | keep (see below) |
| veto `ratio_upper` 1.45 | 6 genuine rows above / 2 | 143 / 375 below | keep |
| 320k CBR cliff 19.8 | min 19.8 / **19.75** | 16 / 314 above 19.8 | keep (see below) |
| 320k median cliff 17.5 | min 18.9 / 18.8 | 53 fakes between 17.5 and 18.9 | keep: the corpora have no weak-treble LAME genuines ([23](23-older-lame-findings.md)) |
| 256k CBR cliff 19.0 | min 19.1 / **18.84** | 6 / 80 above | keep (see below) |
| noise-floor step 19.6, full-band holes 2.0, codec edge window | no genuine in range | — | keep |

**Out of sample, the errors fall on paths already known to be weak:**

- **320k CBR cliff at 19.4–19.8 kHz, Fake at 0.75.** On `corpus_final/` it is right on 3 of 8 rows. Five genuine LAME 320 encodes of Victoria and Iotunn land at 19.75–19.80 kHz. This is the overlap that [ticket 24](../issues/24-lame-emptied-top-band.md) left to the album check and the 0.75 confidence.
- **256k CBR cliff, Fake at 0.86.** Genuine Mertens CBR 256 cuts at 18.84 kHz (weak treble), so it is right on 0 of 2 rows.
- **Lossless "~320k lossy", Fake at 0.94.** Victoria's 12 s excerpt fails the veto because its hole bound is 1.34, just over 1.3.
- **Genuine 320 at 0.92 and Genuine ~256 at 0.88.** Five library Upscales (Neil Young, Fugazi, Dead Weather) have misaligned lattices and pass as genuine. These are known misses from [ticket 14](../issues/14-mp3-lattice-upscales.md).

`corpus_final/` is report-only, so none of these becomes a threshold move here.

## 2. Confidences

**On the tuning corpora, nearly every path is 100 % right.** The rules were tuned there, so these numbers are in-sample. Every Fake path is right on every row. The Genuine paths are right on 96.2–100 % of rows: the MP3 ones miss the historic Django and Johnson Upscales and library Upscales, and the lossless warm-master path misses Metheny's AAC. With per-source 95 % intervals, the corpora can't separate any two paths above ~0.9. So the tuning corpora alone can't produce calibrated values. They can only say that no path is wrong on more than 1 in ~10 sources.

**The hand values are mostly ordered right.** The two lowest Fake values, 0.75 (cliffs LAME can also leave) and 0.80–0.82 (holes, noise step), mark rules that rest on spectrum shape. The 0.92–0.98 values mark codec proof (grids, lattice, a ≤ 16.8 kHz cliff), and those paths are 100 % right in- and out-of-sample. Out of sample, there are two inversions:

| path | hand | `corpus_final/` |
|---|---|---|
| MP3 Fake, 256k CBR cliff | 0.86 | 0/2 right (one source) |
| MP3 Genuine 320 kbps | 0.92 | 51/55, below Genuine < 320 at 0.90 (84/84) |

The Suspicious confidences (0.6–0.78) have no defined meaning. On the data, the "Band-Limited Master or ~320k Transcode?" paths hold only genuine files (Winston, Jarrett, Vangelis, Victoria), and "~320k Transcode?" at 0.65 holds the one fake.

**Base rates.** A real library has far fewer fakes than the corpora (77 % fakes in lossless, 57 % in MP3). From the corpora's false-alarm rates (0 of 294 lossless and 0 of 434 MP3 genuines → Fake, so a 95 % upper bound of 1.3 % and 0.9 %), a Fake verdict stays ≥ 0.90 precise even if only 10 % of files were fakes. On `corpus_final/` it would be 0.62–0.87.

**Album rescue keeps the old confidence.** `apply_album_consistency` turns a Suspicious track Genuine without resetting its confidence, so a rescued "Genuine Lossless (Acoustic / Warm Master)" goes out at 0.6–0.78. No corpus row hits this, but library albums do.

**Where the confidence shows up:** only in the CSV, JSON and HTML exports (`exporters/report_exporter.py`). The GUI table doesn't show it.

## 3. Cutoff stability: not a feature

The Cutoff was measured on 5 s chunks (≤ 16 per track; IQR over chunks with a brickwall):

| set | n | chunk IQR median | max |
|---|---|---|---|
| genuine masters, corpora (19.4–20.85 kHz brickwall) | 39 | 0.027 kHz | 0.81 |
| fakes, same zone | 278 | 0.024 kHz | 3.7 |
| library masters (13 albums from tickets 08/15/25, incl. Victoria and the 8 veto CDs) | 42 | 0.052 kHz | 1.75 |

Masters' low-passes are as steady as LAME's: Winston, Jarrett, Vangelis, Zappa, *The River* and Hancock all sit at 0.01–0.05 kHz, and Victoria at 0.07–0.16 kHz. The ~0.7 kHz drift noted in [15](15-band-limited-findings.md) belongs to Thank You Scientist (0.5–0.73) and Flux Pavilion, not to masters in general. The MP3 side has only 3 genuine rows in range, so it says nothing.
