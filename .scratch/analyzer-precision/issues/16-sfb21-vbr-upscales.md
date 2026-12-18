# Catch sfb21-cliff 128 → V0 Upscales with grid depth

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: 12, 19

## Question

[Catch MP3 → V0 Upscales](10-vbr-upscales.md) found that 8 of the 23 holdout 128 → V0 **Upscales** sit on the 16.0 kHz sfb21 cliff, where genuine V0–V3 also sit. They are Garbarek, Vangelis, Palestrina, Amarok, Torrent, Einaudi, Winston and Stolzman. The 12–16 kHz holes alone don't separate them, because genuine V1 reaches 3.35 % (Torrent, 186 kbps) and 3.95 % (Django, 172 kbps). Holes plus the depth of the container's own **Grid** do. The human agreed this rule (2026-12-17); it waits only for the grid scan in `core/`:

- **Rule (VBR/ABR MP3 containers):** brickwall **Cutoff** at 15.9–16.2 kHz, nominal ≥ 180 kbps, 12–16 kHz holes ≥ 3.0 % (with ≥ 40 000 reference cells) and grid drop ≥ 0.33 → Fake "Upscaled MP3 (… VBR from ~128k)".
- **Prototype values** (3 × 1 s, k = 2): Upscales have holes ≥ 3.47 and drop ≥ 0.38. Genuine files with holes ≥ 3 have drop ≤ 0.22, and genuine files with drop ≥ 0.33 on that cliff have holes ≤ 2.01. See [10-vbr-upscale-findings.md](../assets/10-vbr-upscale-findings.md).
- **Before building:** re-measure the drop with the grid scan as built in `core/` (the fast-mode budget configuration, not 3 × 1 s) on both tuning corpora and on the V1–V5 ladder (`tests/proto_vbr_ladder.py`). Re-pick the 0.33 limit if the budget configuration moves the values.
- **Runtime:** run the scan on an MP3 only when the first three conditions already hold, so other files pay nothing.

Done when the rule is in `core/analyzer.py` with verdict tests, the acceptance gate passes, and the answer gives the before/after for the 128 → V0 chain and the closest genuine files (Torrent V1, Django V1, Palestrina and Vangelis V2).

**After the grid build (2026-12-17):** `results.csv` in both corpora now carries `fast_grid_drop` / `deep_grid_drop` for MP3 containers, from the built scan (0.25 s stretches, confirm-only windows). Drop is relative to the median over the ±48 confirmed offsets instead of all 576. The 0.33 limit must be re-picked on these values. The MP3 scan isn't wired for MP3 containers in `evaluate_track` yet: call `analyzer._mp3_grid` with a `stereo_out` decode only when the other conditions hold.

**After the lattice prototype (2026-12-18):** [Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md) scores all 8 files above its decided Fake limit of 0.10: Garbarek 0.48, Vangelis 0.88, Palestrina 0.39, Amarok 0.45, Torrent 0.36, Einaudi 0.46, Winston 0.87 and Stolzman 0.52. The closest genuine files (Torrent V1, Django V1, Palestrina and Vangelis V2) score ≤ 0.031. This ticket now waits for [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md). If the built lattice rule catches all 8, close this ticket as superseded instead of building the holes + grid-drop rule.

**After the parity fix (2026-12-18):** [Fix the odd-subband parity in core/mp3_grid.py](20-fix-mp3-grid-parity.md) also moves the MP3-container grid drop. The holdout 128 → V0 Upscales rise by 0.00–0.14 (Torrent 0.35 → 0.43, Einaudi 0.33 → 0.42, fast). Genuine MP3s rise from a median of 0.22 to 0.265, with Torrent V2 0.24 → 0.33 and Vangelis V2 0.31 → 0.37 (fast). The 0.33 limit is stale. Re-pick it from the current `results.csv` if this rule is ever built rather than superseded by the lattice rule.

## Resolution

Closed 2026-12-18 as superseded, as this ticket's own note planned. [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md) makes all 8 files Fake in both modes: Garbarek 0.50, Vangelis 0.88, Palestrina 0.37, Amarok 0.39, Torrent 0.37, Einaudi 0.34, Winston 0.84 and Stolzman 0.54 (fast hits, ≥ 1,007 eligible bands). The closest genuine files score ≤ 0.018. The holes + grid-drop rule was not built.
