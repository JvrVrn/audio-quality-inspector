# 320k MP3s whose top band LAME may have emptied: findings

Ticket: [Decide the verdict for 320k MP3s whose top band LAME may have emptied](../issues/24-lame-emptied-top-band.md). Date: 2026-12-20, macOS laptop. Measurements were taken on `core/` as of `7a2ce50`; "Built" describes the change.

## Answer

The **Cutoff** itself separates many of these files, which the [earlier ticket](23-older-lame-findings.md) missed. At 44.1 kHz, between 18.95 and 19.4 kHz, genuine LAME 320s are common and Upscales nearly absent.

| Cutoff | genuine LAME encodes called Fake (217) | tuning Upscales, all | of those, missed by the lattice (fast / deep) | library Fakes the lattice confirms |
|---|---|---|---|---|
| ≤ 16.8 kHz | 0 (lowest 17.33) | 77 | 25 / 22 | 27 of 117 |
| 16.8–18.95 kHz | 51, from 6 sources | 75 (77 deep) | 15 / 12 | 109 of 452 |
| **18.95–19.4 kHz** | **67, from 16 sources** | 1 (Muse 192 → 320, 48 kHz) | **0 / 0** | **4 of 206** |
| 19.4–19.8 kHz | 99, from 12 sources | 5 (4 deep) | 5 / 4 | 4 of 112 |

- **The gap in the tuning corpora:** at 44.1 kHz, 192k and V2 sources stop by 18.86 kHz, and the V0/256k ones start at 19.46 kHz (R. Johnson V2 → 320, the hiss of a 78 rpm transfer).
- **The library agrees.** The lattice confirms 24 % of the Fakes just below the window and 2 % of those inside it.
- **48 kHz differs:** 192k Upscales end at 18.94–19.0 kHz there (Hazbin, Muse), so the window is limited to 44.1 kHz.
- **Not shown:** an encoder with its own low-pass near 19 kHz at a lower bitrate would put real Upscales in the window. None is in the corpora, and this is why the window gives **Suspicious** and not **Genuine**.

Data: [lattice on every ≥ 300 kbps MP3 of both corpora](24-cutoff-rule-lattice.csv), [library, before the change](24-lone-cutoff-library.csv). The genuine encodes are those of the earlier ticket.

## The ticket's three checks

1. **Softening all the Cutoff rules** (Suspicious unless the lattice confirms) would cost 45 ok files in fast and 38 in deep, Baseline Corpus files included. Not possible.
2. **Faint music below the cliff (−76 dBFS) proves nothing here.** Genuine encodes reach −68 dBFS (*Pet Sounds*, LAME 3.97).
3. **The album check:** see the library numbers below.

## Library

The 88 albums behind the [LAME-tag sample](07-lame-tag-table.csv)'s 320k files with a cutoff of 16.8–19.8 kHz: 1,346 tracks, fast mode. They were chosen because a track was flagged, so **these aren't library rates**. "Lone" means at least 60 % of the folder's other tracks are Genuine 320s.

| Cutoff | Fake, lattice confirms | Fake, lone | Fake, other albums |
|---|---|---|---|
| ≤ 16.8 kHz | 27 | 0 | 90 |
| 16.8–18.95 kHz | 109 | 21 (9 albums) | 322 |
| 18.95–19.4 kHz | 4 | 30 (10 albums) | 172 |
| 19.4–19.8 kHz | 4 | 20 (13 albums) | 88 |

The 21 lone tracks below 18.95 kHz look like real Upscales in part: five tracks of one Van Morrison compilation stop at 18.68–18.83 kHz, where 192k sources do.

## Decision

Accepted by the human on 2026-12-20, all four as recommended:

1. **Median cliff:** unchanged. Fake at 0.75, with the album check. Blade 192 → 320 keeps its ok.
2. **18.95–19.4 kHz, 44.1 kHz CBR 320 MP3:** Suspicious, unless the lattice confirms an Upscale.
3. **19.4–19.8 kHz, same files:** Fake alone, Suspicious through the album check. Not extended below 18.95 kHz, where 192k Upscales sit.
4. **Cutoff Fakes above 16.8 kHz:** the lattice runs on them. Confirmed ones get its text (0.92). The rest drop from 0.88 to 0.75 and admit the genuine explanation.

## Built

- `core/analyzer.py`: `LAME_EMPTIED_CLIFF_HZ`, and `AnalysisResult.high_cliff_only` for the album step, next to `median_cliff_only`. The window wins over a median cliff in the same file (a genuine Enya encode shows both).
- The album step applies to 44.1 kHz CBR files only, like the window, because nothing was measured at 48 kHz.
- 14 verdict tests (`EmptiedTopBandTests`). One older fixture moved from 18.99 to 18.79 kHz, because it now falls in the window.

## Gate

Every verdict, score, cutoff and slope compared with HEAD (`7a2ce50`), both run on this laptop:

- `corpus/`: 250 / 250 ok (fast / deep), the same as HEAD. No category, score, cutoff or slope changed.
- `corpus_holdout/`: 897 / 899 ok, the same as HEAD on this machine (the Windows laptop has 898 in deep). No category, score, cutoff or slope changed.
- **Text only:** 16 / 17 corpus and 45 / 49 holdout Upscales now carry the lattice's explanation instead of the cutoff's.
- **The unverified Iron Maiden 320** (no Xing header, cutoff 18.99 kHz in fast) stays Fake, because its bitrate mode is unknown.
- `test_analyzer_verdicts.py` passes 146/146 and `test_full_suite.py` 27/27.
- **Runtime wasn't measured on the Windows laptop.** Only MP3 Fakes with a cutoff of 16.8–19.8 kHz get the lattice scan. Ticket 19 measured that scan at about +0.10 s in fast mode and +9 % in deep. Genuine files and lossless containers do no new work.

## The same 88 albums after the change

All 1,346 tracks went through the new `core/` and the album step, fast mode, streamed from the share again ([per track](24-album-replay-library.csv)). Compared with the [run before the change](24-lone-cutoff-library.csv):

- **180 tracks go Fake → Suspicious, and no other category changes.** No Genuine track moves.
  - 156 are in the window, per file, from 37 albums. Most are whole live albums (McCartney at the Apollo, five Slayer albums, Leonard Cohen at Wight).
  - 21 are at 19.4–19.8 kHz, through the album step, in 13 albums.
  - 3 are median-cliff tracks, through the existing album step.
- **The window caught 156, not the 202 that the cutoff table predicts.** The other 46 are 48 kHz files (Shatner's *Has Been*, Russian Red, Mostly Autumn live), files without the CBR mode, or cutoffs just under 18.95 kHz.
- **127 Fakes now carry the lattice's explanation.** The other Cutoff Fakes above 16.8 kHz carry the LAME caveat at confidence 0.75.
- One damaged track is an ERROR result, as before.

## Scripts (throwaway)

`tests/proto_cutoff_rule_lattice.py`, `tests/proto_lone_cutoff_fakes.py`, `tests/proto_lone_cutoff_report.py`. The share was only read, and the copies were deleted after each album.
