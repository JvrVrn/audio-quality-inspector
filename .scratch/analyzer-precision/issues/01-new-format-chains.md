# New format chains in the corpus builder

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

How does the current analyzer score formats no corpus covers yet? Find out by adding these chains to `tests/build_corpus.py` and building them into `corpus_holdout/` (a **Tuning Corpus**), then scoring them:

- AAC → FLAC: PyAV `aac` at 128 and 256 kbps, decoded and saved as FLAC;
- Opus → FLAC: PyAV `libopus` at 96 and 160 kbps. Opus always low-passes at 20 kHz;
- VBR re-encodes: 128 kbps → V0 and V2 → V0, both labelled **Upscale**;
- genuine M4A: AAC 256 and ALAC from the same sources, plus any real iTunes M4A files from the share.

First check that the venv's PyAV build has the `libopus` and `aac` encoders. If one is missing, record that and skip its chain.

Done when the chains are in `build_corpus.py` behind a flag, so existing corpora don't change unless asked, and `corpus_holdout/results.md` has scores for them. The answer lists, per new chain, how many files scored ok and which verdict path caught or missed them. It does not change `core/`.

## Resolution

Resolved 2026-12-17. Per-file tables: [assets/01-format-tables.md](../assets/01-format-tables.md). `core/` is unchanged.

**Built.**
- `tests/build_corpus.py --formats` adds these chains to each lossless source:
  - fakes: AAC 256 → FLAC; Opus 96 and 160 → FLAC at 48 kHz; Opus 160 → 44.1 kHz WAV; MP3 128 → V0 and V2 → V0;
  - genuine: AAC 256 `.m4a` and ALAC `.m4a`;
  - library sources: `.m4a` files become `realm4a_*` AAC → FLAC fakes.
- AAC 128 → FLAC was already a baseline chain (22/22 ok).
- Without the flag the holdout manifest is byte-identical (733 entries). With it there are 918.
- PyAV 18.1.0 has `aac` (FFmpeg native), `libopus` and `alac`. It has no `libfdk_aac`, so every chain ran.
- **Library M4A sources** (copied read-only into `corpus_holdout/_sources/m4a_*`, each with a `.source.txt`): Leftfield (iTunes 9, 256k), Pat Metheny (iTunes 9, 256k), Zappa (Nero, ~242k), Neil Young (iTunes 7, 128k) and Paula Cole (iTunes Store, 256k).
- `corpus/` still scores 246/250 on this PC, and its per-file verdicts match the backup exactly. The 733 old holdout rows are unchanged.
- New holdout totals: fast 749 ok / 5 partial / 119 FAIL of 873; deep 741 / 7 / 125.

**Per chain** (ok counts as fast / deep):

| chain | ok | what caught or missed them |
|---|---|---|
| AAC 256 → FLAC | 0/22 / 1/22 | **Missed.** FFmpeg's AAC at 256k has no lowpass: **Cutoff** 22.05 kHz, no brickwall, hf/ref ratio 0.7–1.1. They score "Genuine Lossless", or "Acoustic / Warm Master" on historic files. |
| Opus 96 → FLAC 48k | 18/22 / 16/22 | Opus cuts at 20.0–20.2 kHz with a brickwall and leaves **no** MP3-style holes (hf holes 0.7–1.3 %). It is caught by the 320k path ("Fake FLAC (~320k MP3)") when the slope is ≥ 60 dB/kHz. Otherwise the smooth-lowpass veto calls it "Genuine Lossless (Band-Limited Master)". Skrillex deep: no cliff found (24 kHz). |
| Opus 160 → FLAC 48k | 13/22 / 12/22 | Same split, with the slope as the only separator (37–78 dB/kHz). |
| Opus 160 → 44.1k WAV | 13/21 / 11/21 | Same. R. Johnson gets **Suspicious** (band not measurable). Skrillex misses at 22.05 kHz. |
| MP3 128 → V0 | 1/22 / 1/22 | **Missed.** Brickwall at 16.04–16.8 kHz, nominal 150–217 kbps. That is above the <220k branch's 15.5 kHz limit, and in VBR a ~16 kHz cliff is treated as LAME's sfb21 cutoff. Only Skrillex is caught, by the ≥220k branch's ≤16.8 kHz rule. |
| MP3 V2 → V0 | 2/22 / 1/22 | **Missed.** Brickwall at 18.1–18.9 kHz (the V2 lowpass), or 16.0 kHz on quiet material. Nominal 162–245 kbps. The ≥220k branch only applies its 19.0 kHz limit to CBR. Caught: Torrent (13.2 kHz) and Django fast (10.4 kHz), by the ≤15.5 kHz rule. |
| genuine AAC 256 `.m4a` | 22/22 / 22/22 | "Genuine ~N kbps". The lossy branch has no AAC-specific rule. |
| genuine ALAC `.m4a` | 22/22 / 22/22 | Scored ok, but **for the wrong reason**: `core/metadata.py` reads ALAC as lossy AAC (see below), so ALAC files get the lossy branch's "Genuine N kbps". |
| library AAC → FLAC | 3/5 / 3/5 | Caught by the 17–19.8 kHz brickwall: Neil Young at 17.9 kHz, Leftfield at 18.8 and Zappa/Nero at 19.4–19.6. Missed: Paula Cole, whose iTunes Store AAC cuts at 20.7 kHz with slope 25 and no holes (the smooth-lowpass veto), and Metheny, a quiet excerpt (6.8 kHz, "Acoustic / Warm Master"). |

**Facts later tickets depend on.**
- **Genuine LAME V0 in the holdout:** 9/22 have a **Cutoff** at 16.03–16.07 kHz (sfb21 on quiet material) and the rest at 19.68–24 kHz. None falls between 16.1 and 19.6 kHz.
- **Genuine V2:** 16.04–16.07 kHz (quiet material) or 18.26–18.86 kHz. Two historic V2 files sit at 10.4 and 13.2 kHz.
- **128 → V0 and V2 → V0 Upscales** land at 16.04–16.8 kHz and 18.1–18.9 kHz. The 16.04–16.07 kHz cases overlap genuine sfb21 exactly.
- **Opus → lossless:** a 20.0–20.2 kHz brickwall with genuine-looking hole statistics. In fast mode 21 of the 65 Opus fakes are not ok: `_is_smooth_mastering_lowpass` hands 18 to **Genuine** (Band-Limited Master), the cliff search misses 2 (Skrillex) and 1 is **Suspicious**. The veto's `slope < 60` gate is all that separates them.
- **AAC:** FFmpeg-native AAC 256 is full band, so no **Cutoff** rule can see it. Apple's encoder cuts at 18.6–20.7 kHz. The FFmpeg chain is therefore a worst case and not typical of real AAC; only a grid feature could catch it.
- **ALAC bug:** `core/metadata.py` tests `audio.tracks` to detect ALAC. Mutagen's `MP4` has no `tracks`; the codec is `audio.info.codec == "alac"`. So every ALAC `.m4a` is classified as lossy "M4A/AAC". It is never checked for **Transcodes**, and its verdict text reads e.g. "Genuine 320 kbps".
