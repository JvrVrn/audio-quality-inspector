# Can the veto drop its slope gate now that the grid and edge rules exist?

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

Should the smooth-lowpass veto (`_is_smooth_mastering_lowpass`) stop requiring a slope under 60 dB/kHz, so that a hole-free, grid-free, edge-free cliff at 19.8–20.85 kHz is called a mastering low-pass however steep it is?

The gate was there to keep Opus and synthetic 320k Transcodes Fake ([08 findings](../assets/08-band-limited-findings.md)). Since then the codec-edge rule ([Tell Opus transcodes from band-limited masters](11-opus-vs-band-limited.md)), the MP3 grid ([Build the MP3-grid rule into core/](12-build-mp3-grid-rule.md)) and the AAC grid ([Build the AAC-grid rule into core/](18-build-aac-grid-rule.md)) all run after the veto.

**What the corpora show (gate run of 2026-12-20, `087a8ce`, fast and deep):** every lossless-container file-mode with a brickwall at 19.8–20.85 kHz, clean hole bounds and slope ≥ 60 is a Transcode, and each is also caught by another rule:

| corpus | MP3 grid z ≥ 6 | codec edge | both | slope gate only |
|---|---|---|---|---|
| `corpus/` | 4 | 0 | 2 | 0 |
| `corpus_holdout/` | 16 | 29 | 2 | 0 |

Neither corpus holds a genuine file there. The only genuine-looking examples are eight library CDs that are Fake today only through this gate: Springsteen *The River*, Hancock *Round Midnight*, *The Best of James Bond*, Cosecha del 55, Zappa *Waka-Jawaka*, Ronstadt *Canciones de mi padre*, Neil Diamond *Hot August Night*, Radio Futura live. They have hole rates of 0.65–0.87 %, grid z of 0.23–0.35 and cutoffs of 20.27–20.74 kHz.

To answer it, prototype the veto without the gate and replay it:

- on both tuning corpora in both modes, every file-mode, not only those in the table;
- on the synthetic noise cases in `tests/test_full_suite.py`, which the veto's docstring says depend on the gate;
- on the eight library CDs and a random library sample, to see what changes.

**Scope:** the veto is also used for the 19.6–19.8 kHz band-limited Suspicious rule and for high-bitrate Transcodes above 20.85 kHz. Say whether the gate can go there too, or only in the 19.8–20.85 kHz zone.

**The decision is the human's.** Removing the gate turns Fake into Genuine, which the map's strictness rule allows only with proof on both tuning corpora. The corpora can show that nothing is lost, but they hold no genuine master to show the gain. Whether the library CDs are enough proof, or whether those files should only become Suspicious, goes to them.

## Resolution

Resolved 2026-12-20 on the macOS laptop, with the human. Measurements, method and margins: [25-veto-gate-findings.md](../assets/25-veto-gate-findings.md). Prototype: `tests/proto_veto_slope_gate.py`.

**Answer:** at 19.8–20.85 kHz the gate no longer protects any tuning-corpus file.

- **Corpora:** without it, neither corpus loses an ok file in either mode. All 54 file-modes it held alone are Transcodes that stay Fake:
  - MP3 Transcodes through the MP3 grid (z ≥ 24).
  - Opus Transcodes through the codec edge, at 20.06–20.11 kHz against a window ending at 20.12.
- **Library:** 138 track-modes leave Fake, and the eight CDs' albums stop being split track by track on slope. In a random library sample, 1–3 of 150 tracks are affected.
- **What only the gate catches:** stationary synthetic noise through LAME 320 → 24-bit FLAC (no grid, edge at 20.18 kHz), and in principle a resampled 320k Transcode without holes. The corpora hold no genuine master in this zone, so they can't prove the gain.

**Decided by the human** (all three recommendations accepted):

1. A steep (≥ 60 dB/kHz), hole-free cliff at 19.8–20.85 kHz with no grid and no codec edge is **Suspicious** "Band-Limited Master or ~320k Transcode?", never Genuine. A faint MP3 or AAC grid (z 4–6) makes it Fake again, as it does for the 19.6–19.8 kHz band-limited cliff. The strong-grid and codec-edge rules still apply, and the album step doesn't clear it because it is a brickwall.
2. The gate stays everywhere else, at 19.6–19.8 kHz and above 20.85 kHz, because no genuine or library file reached it there.
3. The codec-edge window stays at 20.02–20.12 kHz. Known risk: Opus edges reach 20.112 kHz, so a slightly higher one would now be Suspicious instead of Fake.

**Built** in `core/analyzer.py` (`_has_clean_hole_bounds`, `VETO_MAX_SLOPE`, new branch in the 19.8–20.85 kHz zone):

- **Verdict tests:** one rewritten, four added for the faint MP3 grid, faint AAC grid, codec edge and > 20.85 kHz cases. Removing the branch's faint-grid flag makes the two grid tests fail.
- **`test_full_suite.py`:** the synthetic 320k cases may now be Fake or Suspicious, never Genuine, and the album step mustn't change any of them. The 24-bit case is Suspicious; the 16-bit one stays Fake through its codec edge (20.117 kHz).

**Gate:**

- **Corpora:** `corpus/` 250 / 250 and `corpus_holdout/` 897 / 899 ok (fast / deep), identical to before in every category and feature. Only explanations changed: 3 + 3 and 21 + 26 file-modes.
- **Test suites:** both pass.
- **Library:** the 138 track-modes go Fake → Suspicious rather than Genuine. This follows from the replay, whose changed files all have grid z < 0.5, AAC z < 0.8 and no edge; it wasn't re-run on the built code.
- **Runtime:** unchanged. The branch adds no scan, because the hole statistics are already computed.
