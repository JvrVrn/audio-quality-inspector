# Bring deep mode back within the runtime budget

Type: grilling
Status: open
Assignee: Javier Verón
Blocked by: 18

## Question

With the AAC grid built, deep mode is **+41 %** slower than at the map's start on the desktop (median 1.74 → 2.42 s on the 9 library FLACs, up to +84 % on short tracks). The map's budget is ~+30 %, and the human accepted ~+32 % at the AAC-grid prototype on laptop numbers. Fast mode sits at +0.31 s against +0.3 s. See [Build the AAC-grid rule into core/](18-build-aac-grid-rule.md) and its [findings](../assets/18-aac-grid-build-findings.md).

Decide with the human whether to accept the overrun (and restate the budget) or cut deep-mode cost, and how. Per-track deep cost on the desktop: MP3 grid 0.31 s, AAC grid 0.21 s, codec edge 0.14 s, extra stereo decode 0.04 s.

Candidate cuts, each needing the acceptance gate if chosen:

- search only the loudest few deep windows in the MP3 grid, as the AAC grid already does;
- skip the AAC scan on any track that is already Fake;
- run the codec-edge Welch pass on fewer windows in deep mode.

Measure on the laptop too, where the earlier budget figures were taken, before deciding.

**After the lattice build (2026-12-18):** [Build the MP3 lattice rule into core/](19-build-mp3-lattice-rule.md) runs on MP3 containers only. On the 38 library MP3s the map's totals are +0.10 s fast and +9.4 % deep (median, paired, idle desktop). The lossless numbers above are unchanged.
