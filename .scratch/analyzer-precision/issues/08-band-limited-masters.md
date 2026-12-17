# Collect genuine masters with a 19.4–19.8 kHz low-pass

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: 02

## Question

Are there enough genuine lossless masters with a gentle 19.4–19.8 kHz **Cliff** in the share to judge moving the smooth-lowpass veto below 19.8 kHz?

- Look for 5–10 such masters: early-90s CDs, Harmonia Mundi and Alia Vox early music, ECM.
- Exclude every track already used, including the **Sealed Set** from ticket 02.
- Copy them read-only and add them to `corpus_holdout/` as a **Tuning Corpus** extension with genuine chains.
- Score them with `run_corpus.py --features`.

Done when the answer lists, per master: **Cutoff**, slope, hf holes, ratio, whether the band is measurable, and the current verdict. Put these next to the LAME 256 and 320 **Transcodes** that sit in the same range. The answer must say whether a veto edge exists that separates them, or that none does.

## Resolution

Resolved 2026-12-17. Findings and every table the question asks for: [08-band-limited-findings.md](../assets/08-band-limited-findings.md). Per-track scan: [08-band-limited-scan.csv](../assets/08-band-limited-scan.csv). Throwaway script: `tests/proto_band_limited_scan.py`. `core/` is unchanged.

**Answer: no. The share doesn't hold enough of these masters.** 2,555 tracks were screened: the middle track of all 761 FLAC albums, then every track of 112 candidate albums (in-range, early music, ECM, Windham Hill, classical). Corpus and **Sealed Set** tracks were excluded. Only **two albums, three tracks** are genuine masters with a hole-free brickwall at 19.35–19.85 kHz, confirmed by **Grid Contrast** z ≤ 0.45:
- Victoria, *Cantica Beatae Virginis*: 2 tracks at 19.77–19.83 kHz, beyond the `corpus_final` track that raised the question;
- Thank You Scientist, *Plague Accommodations*: *Soul Diver* at 19.46 kHz.

The other albums in range are library MP3 transcodes (grid z 12–72) or a lossy BBC broadcast source. Early-90s CDs, early music and ECM sit at 20.3–20.8 kHz or roll off naturally.

**Per master** (Cutoff, slope, hf holes, ratio, measurable, verdict):
- Victoria: 19.70–19.83 kHz, slope 33–41, holes 0.69–0.91, ratio 0.83–0.99, measurable. **Fake** in fast mode on all three tracks; deep mode calls *O magnum mysterium* (19.83 kHz) **Genuine**.
- Thank You Scientist: 19.46–19.49 kHz, slope 26–30, holes 0.68, ratio 0.96, measurable, **Fake**.

**Transcodes in the same range.** LAME 256 lands at 19.25–19.50 kHz (44.1 kHz) or 19.62–19.70 (48 kHz). LAME 320 lands at 19.60–19.86 on some sources. Both overlap the masters completely, so **no edge on Cutoff alone separates them.**

**With the veto's four gates moved down to 19.4 kHz,** every tuning-corpus Transcode would stay Fake and the masters would pass. But:
- **Ferrier 256 → WAV** matches Victoria on every feature, the grid included (z 2.4). Only the measurable gate stops it, and R. Johnson 256 is the same apart from its grid.
- **Garbarek 320** clears the ratio gate by 0.07.
- **Neither tuning corpus holds a genuine master in range.** So the map's "Fake → Genuine needs proof on both tuning corpora" can't be met. **The edge stays at 19.8 kHz.**

**Corpus.** *Soul Diver* is now a `corpus_holdout/` source (`flac_progrock_thankyouscientist.flac`, 38 new manifest entries, 956 in total). Its 50 s excerpt measures 20.11–20.14 kHz, because a gentle master low-pass moves with the content. So it is a veto-range master (Genuine, ok in both modes), not a 19.4–19.8 one. Its chains score 34 ok and 3 FAIL per mode. The FAILs are the known blind spots: AAC 256 → FLAC, 128 → V0 and V2 → V0. None of the 918 existing entries changed score or verdict text. Holdout totals:
- fast: 783 ok / 5 partial / 122 FAIL of 910;
- deep: 775 / 7 / 128.

The source, its chains, `manifest.json` and `results.*` are copied into the corpus backup. Victoria's extra tracks were **not** added: its album belongs to the report-only `corpus_final/`, and tuning on it is the "fitting on one album" the handoff warns about.

**Facts later tickets depend on.**
- A gentle master low-pass's **Cutoff** wanders about 0.7 kHz with content: 19.35–20.23 kHz within one Thank You Scientist track, and 19.70–20.78 across Victoria's album. A LAME lowpass doesn't wander. Cutoff stability across windows is an unmeasured candidate feature.
- Eight library CDs at 20.27–20.74 kHz are Fake only through the veto's slope ≥ 60 gate, with no holes and grid z ≤ 0.35. That gate is the one that separates Opus.
- Whether a hole-free, grid-free 19.4–19.8 kHz cliff should become **Suspicious** instead of Fake is a decision for the human. It goes to [Decide the verdict for hole-free 19.4–19.8 kHz cliffs](15-band-limited-suspicious.md).
