# Catch sfb21-cliff 128 → V0 Upscales with grid depth

Type: task
Status: open
Blocked by: 12

## Question

[Catch MP3 → V0 Upscales](10-vbr-upscales.md) found that 8 of the 23 holdout 128 → V0 **Upscales** sit on the 16.0 kHz sfb21 cliff, where genuine V0–V3 also sit. They are Garbarek, Vangelis, Palestrina, Amarok, Torrent, Einaudi, Winston and Stolzman. The 12–16 kHz holes alone don't separate them, because genuine V1 reaches 3.35 % (Torrent, 186 kbps) and 3.95 % (Django, 172 kbps). Holes plus the depth of the container's own **Grid** do. The human agreed this rule (2026-12-17); it waits only for the grid scan in `core/`:

- **Rule (VBR/ABR MP3 containers):** brickwall **Cutoff** at 15.9–16.2 kHz, nominal ≥ 180 kbps, 12–16 kHz holes ≥ 3.0 % (with ≥ 40 000 reference cells) and grid drop ≥ 0.33 → Fake "Upscaled MP3 (… VBR from ~128k)".
- **Prototype values** (3 × 1 s, k = 2): Upscales have holes ≥ 3.47 and drop ≥ 0.38. Genuine files with holes ≥ 3 have drop ≤ 0.22, and genuine files with drop ≥ 0.33 on that cliff have holes ≤ 2.01. See [10-vbr-upscale-findings.md](../assets/10-vbr-upscale-findings.md).
- **Before building:** re-measure the drop with the grid scan as built in `core/` (the fast-mode budget configuration, not 3 × 1 s) on both tuning corpora and on the V1–V5 ladder (`tests/proto_vbr_ladder.py`). Re-pick the 0.33 limit if the budget configuration moves the values.
- **Runtime:** run the scan on an MP3 only when the first three conditions already hold, so other files pay nothing.

Done when the rule is in `core/analyzer.py` with verdict tests, the acceptance gate passes, and the answer gives the before/after for the 128 → V0 chain and the closest genuine files (Torrent V1, Django V1, Palestrina and Vangelis V2).
