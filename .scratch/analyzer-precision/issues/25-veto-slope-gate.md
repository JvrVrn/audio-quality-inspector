# Can the veto drop its slope gate now that the grid and edge rules exist?

Type: prototype
Status: open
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
