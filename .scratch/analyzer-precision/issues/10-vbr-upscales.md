# Catch MP3 → V0 Upscales

Type: prototype
Status: closed
Assignee: Javier Verón
Blocked by: 07

## Question

What evidence catches MP3 128 → V0 and V2 → V0 **Upscales** without flagging genuine V0 and V2 files? Today 1–2 of 22 per chain are caught ([New format chains in the corpus builder](01-new-format-chains.md)).

Measured on `corpus_holdout/`:
- **Upscales:** brickwall at 16.04–16.8 kHz (from 128) or 18.1–18.9 kHz (from V2); nominal 150–245 kbps.
- **Genuine V0:** 16.03–16.07 kHz (sfb21 on quiet material) or ≥ 19.68 kHz.
- **Genuine V2:** 16.04–16.07 or 18.26–18.86 kHz.

Candidates (the LAME tag's lowpass is ruled out: corpus Upscales are FFmpeg encodes with lowpass 0, and library V0-level files on the 16 kHz cliff look the same with either history; see [What the LAME tag's lowpass tells us about library MP3s](07-lame-tag-lowpass.md)):
- a VBR brickwall in 16.1–19.6 kHz at a V0-level bitrate. Check whether the nominal bitrate separates V2 → V0 from genuine V2;
- p50 against p97 cliffs;
- the depth of the container's own **Grid**. [Prototype the MP3-grid quantisation feature](04-mp3-grid-prototype.md) measured 128 → V0 at drop 0.37–0.57 against genuine V0 at ≤ 0.31, while V2 → V0 at 0.20–0.38 overlaps. The earlier grid itself is invisible, because the two grids coincide. The lattice test in [Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md) may cover V2 → V0.

The 16.04–16.07 kHz Upscales overlap genuine sfb21 exactly and may have to stay **Genuine** or become **Suspicious**.

Done when the human has seen the before/after on both tuning corpora (including every genuine VBR file) and agreed the rule. If it passes the acceptance gate, implement it in `core/analyzer.py` with verdict tests in the same ticket.

## Resolution

Resolved 2026-12-17. Findings and tables: [10-vbr-upscale-findings.md](../assets/10-vbr-upscale-findings.md). Throwaway scripts: `tests/proto_vbr_upscales.py`, `tests/proto_vbr_ladder.py` and `tests/proto_vbr_upscales_report.py`.

**New evidence.** The corpora hold only V0 and V2, so a **V-level ladder** encoded all 32 lossless excerpts at LAME V1, V3, V4 and V5. That gives each level's bitrate and **Cutoff** range:
- **128 → V0** keeps the 128k / V5 lowpass (16.54–16.80 kHz) at 188–244 kbps. A genuine V5 has the same **Cliff** but stays at ≤ 150 kbps, and genuine V0–V4 cut at ≥ 17.2 kHz or on the sfb21 edge.
- The 12–16 kHz holes alone don't work on the sfb21 cliff: genuine V1 reaches 3.35–3.95 % there. Holes plus **Grid** depth do separate.
- **V2 → V0** keeps the V2 lowpass at 221–245 kbps, only 6 kbps above the highest genuine V2 (Cream, 215 kbps). Grid depth doesn't separate it.

**Decided with the human (2026-12-17):**
- **Rule A, in `core/` now:** a VBR/ABR MP3 with a brickwall in (16.2, 16.85] kHz, nominal ≥ 170 kbps and 12–16 kHz holes ≥ 2.0 % (with ≥ 40 000 reference cells) → Fake "Upscaled MP3 (Fake N k VBR from ~128k)". The constants are `VBR_128K_*` in `core/analyzer.py`, and the rule sits in the < 220 kbps lossy branch. At ≥ 220 kbps the existing ≤ 16.8 kHz rule already fires.
- **Rule B (the sfb21-cliff Upscales):** agreed, but it needs grid depth in `core/`. It became [Catch sfb21-cliff 128 → V0 Upscales with grid depth](16-sfb21-vbr-upscales.md), blocked by [Build the MP3-grid rule into core/](12-build-mp3-grid-rule.md).
- **V2 → V0:** no bitrate rule; the 6 kbps margin is too thin. It's left to [Prototype the requantisation lattice test for Upscales](14-mp3-lattice-upscales.md), whose targets now include it.
- **Known misses:**
  - 128 → V0 below ~170 kbps (Piaf, Robert Johnson, Django). They match a genuine V4 or V5 in every feature measured;
  - the 7 sfb21-cliff V2 → V0 files.

**Tests** (`tests/test_analyzer_verdicts.py`, `VbrUpscaleTests`):
- Massive Attack 128 → V0 is Fake (red before the rule);
- Cream V5 on the same cliff at 150 kbps stays Genuine;
- a 205 kbps VBR with a 16.65 kHz lowpass but no source holes stays Genuine;
- Torrent 128 → V0 on the sfb21 cliff stays a known miss.

Each guard fails when its own condition (bitrate floor, holes, cutoff window) is weakened. `test_analyzer_verdicts.py` passes (39 tests) and so does `test_full_suite.py` (27 tests).

**Gate:**
- `corpus/` has 246 ok in both modes, with identical per-file verdicts.
- `corpus_holdout/` gains 11 ok in fast mode (781 → 792) and 11 in deep mode (773 → 784). The 11 are exactly the predicted 128 → V0 files: BADBADNOTGOOD, Massive Attack, Hedges, Muse, Coltrane, Krall, Rammstein, SOAD, Dua Lipa, Thank You Scientist and Occulta. Nothing else changes.
- The V1–V5 ladder has no verdict changes.

**Runtime:** no new decode or pass. The 12–16 kHz hole stats are computed lazily, and only for VBR files that already have a brickwall in the 16.2–16.85 kHz window at ≥ 170 kbps.

