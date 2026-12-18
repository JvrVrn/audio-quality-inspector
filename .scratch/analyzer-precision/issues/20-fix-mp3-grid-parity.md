# Fix the odd-subband parity in core/mp3_grid.py

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

[Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md) found that `core/mp3_grid._subbands` inverts odd subbands on odd **absolute** subband frames (`sub[:, 1::2, 1::2] *= -1`). The encoder inverts the odd samples *of each granule*, so the two agree only when a granule starts on an odd frame (`offset // 32` odd), as at offset 48 (gapless LAME decodes). At every other phase the alias butterflies see the wrong signs. `_ALIAS_SIGN = -1` was tuned at offset 48 ("z 29 vs 16") and only hides it there. In the prototype, shifting a genuine CBR 256 by 16, 32 or 529 samples dropped its lattice fit from 0.46 to 0.002. Negating odd subbands when `offset // 32` is even (see `hybrid_at` in `tests/proto_mp3_lattice.py`) restores 0.46 at every shift.

- **Fix:** make the inversion parity relative to each granule's start in `_subbands` / `_hybrid` and `_offset_counts`. The offset scan covers all phases, so the parity has to follow the offset being scored. Keep offset-48 results bit-identical if possible. Work with `/tdd`: a test that a known MP3 → PCM round trip, shifted by 0, 16, 32 and 529 samples, gives the same z within noise.
- **Measure:** Grid Contrast z before/after on lossless containers of both tuning corpora, fast and deep. Look especially at the `realmp3_*` excerpts and any other fake whose grid offset has `offset // 32` even. Check that genuine files stay below z 4 (today at most 1.87). Re-check the z ≥ 6 / 4–6 thresholds only if the genuine maximum moves.
- **Gate:** the map's acceptance gate. Expected: `corpus/` unchanged at 250, holdout no worse; transcodes at even-frame phases gain z.

Done when the fix is in `core/` with the shift test, the gate passes, and the answer gives the z before/after for the affected files.

## Resolution

Fixed and gated (2026-12-18, desktop clone). Details: [20-parity-fix-findings.md](../assets/20-parity-fix-findings.md); per-file data in [20-parity-fix-corpora.csv](../assets/20-parity-fix-corpora.csv).

- **Cause, confirmed:** the alias sign that wins follows `(offset // 32) % 2` relative to the *scanned stretch*, at all 64 tested shifts and every subband phase. The wrong sign leaves the true offset winning but at z ≈ 6.6 instead of ≈ 24.9. `grid_contrast` picks stretches on a 0.25 s hop, which isn't a multiple of 64 samples, so files at track offset 48 were hit too, whenever their stretch landed on an even frame.
- **Fix:** `_hybrid(..., granule_parity=True)` negates the odd-subband MDCT outputs of granules that start on an even frame, before the alias butterflies (MDCT is linear, so this equals flipping the inversion parity). Odd-frame granules are bit-identical to before. `_threshold` skips the correction, so the noise thresholds are unchanged. `tests/proto_mp3_lattice.hybrid_at` drops its own flip, which would now apply twice.
- **Test:** `test_grid_strength_does_not_depend_on_the_granule_phase` shifts a LAME 320 round trip by 0/16/32/529/100 samples. Before: z 24.9 / 24.9 / 6.7 / 24.7 / 6.6. After: 24.9 / 24.9 / 24.9 / 24.7 / 24.5, at the right offset each time. `test_analyzer_verdicts.py` passes 73/73 and `test_full_suite.py` 27/27.

**Gate:** baseline = HEAD from a worktree, on the same machine. `corpus/` stays at 250/250 and the holdout at 839/839, in both modes, with **no category change on any file**.

**z before → after, lossless containers:**

| corpus, mode | genuine max | AAC/Opus max | MP3-fake median |
|---|---|---|---|
| `corpus/` fast | 1.33 → 1.65 | 1.77 → 1.05 | 29.3 → 35.3 |
| `corpus/` deep | 0.86 → 0.88 | 0.67 → 0.83 | 30.9 → 37.1 |
| holdout fast | 1.90 → 1.79 | 1.70 → 1.19 | 27.4 → 35.1 |
| holdout deep | 1.90 → 1.79 | 1.13 → 0.82 | 28.1 → 34.7 |

- Genuine files stay far below 4, so the thresholds stand. No lossless fake loses more than 1 z.
- **Biggest gains:** Einaudi, Vangelis and Stolzman 6 s from128 go 22–32 → 66–78; Torrent V2 → 24-bit goes 17 → 60 (fast).
- **Real-MP3 excerpts at non-48 offsets** gain 10–15: Isaak 256 17 → 31, Aurora 320 20 → 31, Hives 192 33 → 46, Eldorado 320 22 → 32.
- **Still below 6:**
  - Ferrier 320 → FLAC/WAV, z ≤ 1, Fake through other rules;
  - Garbarek 10 s from320, 3.7, Suspicious as before;
  - Amarok 320 → 96k/24, ≤ 0.35, where the upsample erases the grid.
- **Ferrier 256 → WAV:** fast 5.50 → **6.63**; deep 0.66 at a wrong offset → **5.44** at offset 48. Noted on [Decide the verdict for hole-free 19.4–19.8 kHz cliffs](15-band-limited-suspicious.md).
- **MP3-container grid drop moved:** Upscales +0.00–0.14, genuine median 0.22 → 0.265. Noted on [Catch sfb21-cliff 128 → V0 Upscales with grid depth](16-sfb21-vbr-upscales.md).
- **Runtime:** `grid_contrast` costs about +0.003–0.01 s per lossless track.
