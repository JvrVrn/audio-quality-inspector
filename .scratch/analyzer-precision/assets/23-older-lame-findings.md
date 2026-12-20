# The 16 kHz cliff in genuine LAME 320s: findings

Ticket: [Check whether older LAME versions leave a 16 kHz cliff at 320 kbps](../issues/23-older-lame-320-cliff.md). Date: 2026-12-20, Windows laptop. All in fast mode, on `core/` as of `8c5fb5e`.

## Answer

Yes. LAME 3.97, 3.98 and 3.99 can all leave the cliff in a genuine CBR 320, and so can 3.100. It happens when the recording has weak treble.

**Cause.** LAME's source has a step, `psfb21_analogsilence` (`quantize.c`), that zeroes the band above 16 kHz from the top down while it is under the hearing threshold. It is the same in 3.98.2, 3.98.4 and 3.99.5; 3.97 only skips the transition blocks. Building 3.98.2 without that one call (`-h`, 3 sources) shows it is only part of the cause:

| source | 3.98.2 | without the step |
|---|---|---|
| Torrent (organ) | Fake, p50 cliff at 16.04 kHz | Genuine, no cliff at 17.5 kHz or below |
| Enya | Fake, Cutoff 18.70 kHz, p50 cliff at 16.04 | Fake, Cutoff 19.94 kHz, same p50 cliff |
| Bowie *Hunky Dory* | Fake, Cutoff 18.83 kHz, p50 cliff at 16.07 | Fake, Cutoff 19.97 kHz, same p50 cliff |

So the step pulls the **Cutoff** down, and the rest of the median cliff comes from something else in the encoder. The likely reason is ordinary quantisation: the band above 16 kHz has no scale factor of its own, so faint values there round to zero. That part wasn't tested.

This corrects [the earlier ticket](22-p50-branch-findings.md), which found that 3.100 never does it. Its 31 corpus sources held too few weak-treble recordings.

## Encoders

Official source archives from `downloads.sourceforge.net/project/lame`, downloaded with the human's approval and compiled with Visual Studio 2022 (x86, no assembler). Only build problems were patched (`snprintf`, a dead linker flag, one compile-time assertion).

| archive | SHA-256 | tag it writes |
|---|---|---|
| `lame-3.97.tar.gz` | `0a2334a6d11085298a9a3c46d5d310cca012f2e61d6efae90840a76a364dbe17` | `LAME3.97` |
| `lame-398-2.tar.gz` | `a17a28569d8ed1e514915c1f12bdf4eedac506e5fbdf9a429ba97d5d42c9af32` | `LAME3.98r` |
| `lame-3.98.4.tar.gz` | `ac3144c76617223a9be4aaa3e28a66b51bcab28141050c3af04cb06836f772c8` | `LAME3.98r` |
| `lame-3.99.5.tar.gz` | `24346b4158e4af3bd9f2e194bb23eb473c75fb7377011523353196b19b9a23ff` | `LAME3.99r` |

The plain `LAME3.98` tag belongs to the original 3.98, which wasn't built. The changelog lists no encoding change between it and 3.98.2. LAME 3.94a (Cactus) wasn't tested.

**Settings** come from the library files' own tags ([23-library-settings.csv](23-library-settings.csv)): `-q` 0, 2, 3 (default) and 5, joint and plain stereo. `--preset insane` gives the same result as `-b 320`. LAME 3.100 (PyAV) ran at `-q` 0, 3 and 5.

## Genuine encodes called Fake

Sources: the 31 corpus ones, 48 weak-treble library FLACs and 48 less extreme ones. The library sources come from one track per FLAC album ([scan](23-library-treble-scan.csv), 694 Genuine), ranked by their 16.5–18.5 kHz level: every other one of the weakest 96, then every fifth of ranks 97–336. They over-represent weak treble on purpose, so **these are not rates for a normal library**.

| LAME | encodes | Fake by the median cliff only | Fake by the Cutoff rules |
|---|---|---|---|
| 3.97 | 635 | 0 | 64 |
| 3.98.2 | 635 | 12 | 75 |
| 3.98.4 | 635 | 1 | 63 |
| 3.99.5 | 635 | 10 | 10 |
| 3.100 (library sources only) | 288 | 5 | 5 |

- **Median cliff only:** 9 of the 127 sources, among them Bowie *Hunky Dory*, Vangelis *Chariots of Fire*, Johnny Cash *American Recordings* and Tina Turner *Live in Europe*.
- **Cutoff rules:** 20 of the 127 sources, with cutoffs from 17.3 to 19.8 kHz. This is the larger problem, and the ticket didn't ask about it. Some are Band-Limited Masters (Thank You Scientist), a known miss. Others come from LAME emptying the band (Enya, *Hunky Dory*, The Ocean).
- Data: [corpus sources](23-old-lame-corpora.csv), [weak treble](23-old-lame-weak-treble.csv), [less extreme](23-old-lame-mid-treble.csv).

## Can one file show which it is?

Not with anything measured here.

| feature | genuine encodes | Upscales and flagged library tracks | verdict |
|---|---|---|---|
| encoder version in the tag | 3.97 to 3.100 all do it | same versions | no use |
| level at 15.0–15.8 kHz while the band above is empty, 90th percentile ([corpora](23-empty-band-corpora.csv), [library](23-empty-band-library.csv), [re-encodes](23-old-lame-levels.csv)) | up to −75.7 dBFS | 16 of the 61 flagged library tracks are louder, most by under 5 dB. Blade 192 → 320 is at −91 | proves only a few loud cases |
| does that level predict when the band is empty? (AUC, [data](23-empty-band-order.csv)) | 0.39 to about 1 | 0.10 to about 1, Blade 0.95 | no separation |

## Decision

Made by the agent on 2026-12-20, when the human asked it to make the session's choices.

- **Verdicts stay as they are**, with the album check. Making the branch Suspicious file by file would move Blade 192 → 320 from Fake to Suspicious and cost the holdout one ok file in each mode. The acceptance gate forbids that, and only the human can waive it.
- **The app stops overstating it.** The confidence goes from 0.90 to 0.75, and the explanation says that a genuine 320 of a weak-treble recording can look like this.
- The verdict question, with the Cutoff rules included, moves to [Decide the verdict for 320k MP3s whose top band LAME may have emptied](../issues/24-lame-emptied-top-band.md).

## Scripts (throwaway)

`tests/proto_lame_settings.py`, `tests/proto_weak_treble_scan.py`, `tests/proto_old_lame.py`, `tests/proto_empty_band_level.py`, `tests/proto_empty_band_order.py`, `tests/proto_old_lame_levels.py`. The share was only read. The encoders aren't in the repo: download the archives above again to repeat this.
