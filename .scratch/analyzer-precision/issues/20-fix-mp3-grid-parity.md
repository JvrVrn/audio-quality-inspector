# Fix the odd-subband parity in core/mp3_grid.py

Type: task
Status: open
Assignee: Javier Verón
Blocked by: none

## Question

[Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md) found that `core/mp3_grid._subbands` inverts odd subbands on odd **absolute** subband frames (`sub[:, 1::2, 1::2] *= -1`). The encoder inverts the odd samples *of each granule*, so the two agree only when a granule starts on an odd frame (`offset // 32` odd), as at offset 48 (gapless LAME decodes). At every other phase the alias butterflies see the wrong signs. `_ALIAS_SIGN = -1` was tuned at offset 48 ("z 29 vs 16") and only hides it there. In the prototype, shifting a genuine CBR 256 by 16, 32 or 529 samples dropped its lattice fit from 0.46 to 0.002. Negating odd subbands when `offset // 32` is even (see `hybrid_at` in `tests/proto_mp3_lattice.py`) restores 0.46 at every shift.

- **Fix:** make the inversion parity relative to each granule's start in `_subbands` / `_hybrid` and `_offset_counts`. The offset scan covers all phases, so the parity has to follow the offset being scored. Keep offset-48 results bit-identical if possible. Work with `/tdd`: a test that a known MP3 → PCM round trip, shifted by 0, 16, 32 and 529 samples, gives the same z within noise.
- **Measure:** Grid Contrast z before/after on lossless containers of both tuning corpora, fast and deep. Look especially at the `realmp3_*` excerpts and any other fake whose grid offset has `offset // 32` even. Check that genuine files stay below z 4 (today at most 1.87). Re-check the z ≥ 6 / 4–6 thresholds only if the genuine maximum moves.
- **Gate:** the map's acceptance gate. Expected: `corpus/` unchanged at 250, holdout no worse; transcodes at even-frame phases gain z.

Done when the fix is in `core/` with the shift test, the gate passes, and the answer gives the z before/after for the affected files.
