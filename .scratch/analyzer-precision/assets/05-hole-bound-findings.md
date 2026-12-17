# A confidence bound on the codec-hole rates: findings

Ticket: [Replace the measurable-band gate with a confidence bound](../issues/05-hole-confidence-gate.md). Measured 2026-12-17 on the laptop clone, `core/` at 2512690 (grid rule built).

## What was measured

- **Script:** `tests/proto_hole_bound.py` (throwaway). It recomputes the hole masks exactly as `_hf_hole_stats` does (the counts match `results.csv` file for file). It also splits the active STFT frames into blocks of 64 (~0.75 s) and takes a delete-one-block **jackknife** standard error of the 16–19.5 kHz hole rate and of log(hf/ref).
- **Replay:** it runs `evaluate_track` twice per file, once as built and once with `_is_smooth_mastering_lowpass` swapped for a bound version. Every later rule (codec edge, grid, album consistency excepted) runs unchanged.
- **Data:**
  - both tuning corpora, fast and deep: 2,450 file-modes for the block statistics, [05-hole-blocks-corpora.csv](05-hole-blocks-corpora.csv). The replay covers all 250 lossless file-modes with a brickwall above 19.8 kHz and slope < 60: [05-hole-bound-replay.csv](05-hole-bound-replay.csv);
  - the library: the 122 tracks from the [08 scan](08-band-limited-scan.csv) that sit in the veto range with an unmeasurable band, as full tracks copied read-only, fast and deep: [05-hole-bound-library.csv](05-hole-bound-library.csv).

## 1. The hole counts are not binomial

The design effect D (jackknife variance ÷ binomial variance) of the hf hole rate, genuine and fake files together:

| measurable hf cells | n | median D | p90 D | max D |
|---|---|---|---|---|
| < 10 k | 220 | 1.1 | 2.7 | 33 |
| 10–40 k | 263 | 2.7 | 18 | 192 |
| 40–100 k | 549 | 4.8 | 20 | 109 |
| > 100 k | 1,270 | 9.3 | 30 | 130 |

D grows with the cell count: the true hole rate changes from one section of a track to the next, so the error shrinks much more slowly than 1/√n. A binomial bound with one fixed D is either far too loose on short files or far too tight on long ones. **The bound has to use each file's own block jackknife.** It costs nothing extra: the block sums come from the masks `_band_hole_pct` already builds.

## 2. Bias, not noise, is what the gate was hiding

Many 320k and Opus transcodes have a genuine-looking hole rate with a *tight* interval. Torrent from320 has hf 0.78 %, ratio 0.82 and 108 k cells. It fails the fixed gate only because the 12–16 kHz band has 15.6 k cells. Under a bound it passes the veto. The quiet historic 320s pass too: Ferrier, Robert Johnson and Django Opus 96, at coverage 0.02–0.23.

| variant (upper bound on hf % < 1.3 and on ratio < 1.45) | fakes newly passing the veto | held at Fake by the grid (z ≥ 6) | held by the 20 kHz codec edge only |
|---|---|---|---|
| z 2.326, no coverage floor | 20 | 10 | 10 |
| z 1.645, coverage ≥ 0.1 | 21 | 13 | 8 |
| **z 2.326 (one-sided 99 %), coverage ≥ 0.1** | **18** | **10** | **8** |

In every variant, every one of them stays Fake, because the codec-edge and grid rules run after the veto and override it. The coverage floor removes the extremely quiet ones (Ferrier and Robert Johnson from320, coverage ≈ 0.02), so the veto never relies on the later rules for those.

**The FAKE side gains nothing.** A lower bound in `_has_codec_holes` changes no file in either corpus, in either mode or at either z. In the MP3 rules (`ref_cells ≥ 40 000`), the one fake just under the gate (Django 128 → V0, 37.9 k cells) sits outside Rule A's cutoff window anyway. Since the grid build, every MP3 → lossless file the hole rule could reach is already Fake.

## 3. Before/after: z 2.326, coverage ≥ 0.1, veto only

| corpus | fast ok | deep ok |
|---|---|---|
| `corpus/` | 250 → 250 | 250 → 250 |
| `corpus_holdout/` | 831 → **839** | 833 → **840** |

No ok file goes not ok. Per file, holdout:

| file | fast | deep |
|---|---|---|
| genuine Vangelis `.flac` / `.wav` / `_alac.m4a` | Suspicious → **Genuine** | Suspicious → **Genuine** |
| genuine Vangelis 12 s | Suspicious → **Genuine** | Suspicious → **Genuine** |
| genuine Winston `.flac` / `.wav` / `_alac.m4a` | Suspicious → **Genuine** | Suspicious → **Genuine** |
| Vangelis fromaac256 (fake) | Genuine → **Fake** (upper ratio 1.47 fails the veto) | unchanged (Genuine) |
| **Winston fromaac256 (fake)** | **Suspicious → Genuine** (partial → FAIL) | **Suspicious → Genuine** (partial → FAIL) |
| Vangelis 8 s (coverage 0.09) | unchanged (Suspicious) | unchanged |

- **The one loss:** the AAC 256 → FLAC of Winston has the same holes as its master (hf 0.90, ratio 0.93). Its Suspicious came only from the quiet band. No hole statistic can tell them apart. That is the [Prototype the AAC-grid variant](../issues/13-aac-grid-prototype.md) ticket's job.
- **z 1.645 instead:** it also clears Vangelis 8 s at coverage 0.0, but it loses the Vangelis fromaac256 catch. With the 0.1 floor it is identical to z 2.326 on the corpora, and it lets 3 more fakes rely on the later rules.

## 4. Library (122 full tracks, veto range, unmeasurable band today)

| | fast | deep |
|---|---|---|
| today | 105 Suspicious, 17 Genuine | 101 Suspicious, 20 Genuine, 1 Fake |
| with the bound | 41 Suspicious → Genuine | 47 Suspicious → Genuine |
| other changes | none | none (the Fake stays Fake) |

The tracks that move are the early-digital 20.3–20.7 kHz albums from the 08 findings: Bach (14), Bill Douglas, Winston, Stolzman, Clemencic, Garbarek/Haden/Gismonti, Fauré, Mingus, Cream, Genesis and others. Their grid z is < 4 and they have no steady 20 kHz edge, and the bound shows their holes are genuine-like at 99 %. They are unverified, so this is the map's "upgrade Suspicious to Genuine on new evidence". The risk is the Winston-AAC case: an AAC → FLAC of such an album would now read Genuine instead of Suspicious.

## 5. Deep-mode pooling

Not worth it. The deep-mode changes match the fast ones file for file, except for Vangelis fromaac256 (fast only). The fast-mode windows already give 30–40 blocks, enough for a stable jackknife.

## Recommendation

Adopt the bound **for the smooth-lowpass veto only**:
- the 99 % upper bound (z 2.326) on the hf hole % and on the hf/ref ratio;
- a block jackknife over 64-frame blocks, at least 4 blocks;
- coverage ≥ 0.1 in place of 0.2, and no cell-count gate.

Keep the fixed gate for `_has_codec_holes`, for the early-digital Suspicious branch's "too quiet to check", and for the MP3 rules. The bound buys nothing there, and the fixed gate is the stricter choice.
