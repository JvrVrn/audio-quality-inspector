# What the LAME tag's lowpass tells us about library MP3s: findings

Ticket: [What the LAME tag's lowpass tells us about library MP3s](../issues/07-lame-tag-lowpass.md). Date: 2026-12-17.

- **Per-file table:** [07-lame-tag-table.csv](07-lame-tag-table.csv), 1,296 rows: 1,258 share albums plus the 38 tuning-corpus library MP3s. Columns: encoder, VBR method, tag lowpass, nominal kbps, fast-mode **Cutoff**, gap (Cutoff − tag lowpass), brickwall, today's category and verdict.
- **Script:** `tests/proto_lame_tag.py` (throwaway). It reads the tag from the bytes, and its `--measure` mode adds today's fast-mode verdict.
- `core/` is unchanged.

## Method

- **Tag reading.** The script finds the first layer III frame after any ID3v2 tag and reads the Xing/Info header. Then it reads the 36-byte LAME extension: the 9-byte encoder string, the revision/VBR-method byte, the **lowpass byte in units of 100 Hz**, ABR bitrate, delay/padding and preset. An extension counts as valid only when its tag CRC matches: CRC-16/ARC over the frame's first 190 bytes. FFmpeg uses the same CRC (`AV_CRC_16_ANSI_LE`), and every LAME 3.90+ tag in the sample passed it.
- **mutagen.** It parses the extension only when the encoder string starts with `LAME` or `L3.99`, so Lavc/Lavf tags are invisible to it. The lowpass sits on an internal object (`mutagen.mp3._util.LAMEHeader.lowpass_filter`, reached through `MP3(...).info`'s private Xing parse), not in the public API. `core/metadata` would need its own ~40-line reader. That is cheap, because the first 64 KB of the file are enough.
- **Share sample (read-only).** The share holds 95,111 MP3s in 6,466 folders.
  - I read the tags of 2 tracks per folder (the first and the middle one) on the server over `ssh home-server`, with the script piped through stdin. Nothing was written on the server.
  - I left out every album that has a track in any `corpus*/_sources/*.source.txt` (123 albums, the **Sealed Set** included). That leaves 12,690 files in 6,415 albums.
  - For each album with a valid tag, the first track was measured with today's fast mode over SMB: 1,258 albums. Another 92 files with characters Windows can't open (`:`, `?`, trailing dot) were skipped.
  - The **Sealed Set** was not read or scored.

## Who writes the field

| tag found (share, 2 tracks per album) | files | albums |
|---|---|---|
| no Xing/Info/VBRI header at all | 9,996 (78.8 %) | 5,051 (78.7 %) |
| LAME tag, lowpass > 0 | 2,391 (18.8 %) | 1,212 (18.9 %) |
| Xing/Info without a valid LAME tag | 148 (1.2 %) | 75 |
| Lavc/Lavf tag, lowpass 0 | 68 (0.5 %) | 33 |
| LAME tag, lowpass 0 | 63 (0.5 %) | 32 |
| other valid tag, lowpass 0 (`Lame3.100` mixed case) | 10 | 5 |
| VBRI (FhG), no LAME tag | 14 | 7 |

- **LAME 3.90 – 3.100** write a lowpass: 3.97 is the most common, then 3.98r, 3.99r, 3.90, 3.92 and 3.96r. Only 0.5 % of LAME tags say 0, probably `--lowpass -1` or a resample.
- **LAME 3.82 / 3.89** write a Xing header with the version string but no extension (pre-3.90).
- **Lavc / Lavf** always write lowpass 0, and VBR method 0 as well.
  - FFmpeg's `mp3enc.c` writes these bytes as constants: "unknown lowpass filter value" and "tag revision 0 / unknown vbr method". `libmp3lame.c` turns LAME's own tag off (`lame_set_bWriteVbrTag(s->gfp,0)`).
  - So **no corpus chain file has a usable lowpass**: every PyAV encode, genuine or Upscale, says 0. Lavf54 (old FFmpeg) writes only the version string, with no valid extension.
- **`Lame3.100`** (mixed case) writes revision 0, method 0 and lowpass 0. It is not LAME itself.
- **No tag at all:** iTunes (`iTunes v4`, a string with no extension), GOGO and other first-frame-only headers, FhG VBRI, BladeEnc, OMT, and every pre-3.94 LAME CBR file (the Info tag for CBR came later). 79 % of library MP3s are in this group.

In the tuning corpora, only **9 of 38** library MP3s carry a lowpass (corpus 6, holdout 2, final 1):

| file | encoder | method | tag lowpass | Cutoff | verdict today |
|---|---|---|---|---|---|
| corpus `mp3_192cbr_hives` | LAME3.92 | cbr | 18.7 | 18.82 | Genuine |
| corpus `mp3_256cbr_isaak` | LAME3.98 | cbr | 19.7 | **18.77** | Fake 256k from ~224k |
| corpus `mp3_320cbr_aurora` | LAME3.100 | cbr | 20.5 | 20.23 | Genuine |
| corpus `mp3_320cbr_eldorado` | LAME3.98 | cbr | 20.5 | 20.21 | Genuine |
| corpus `mp3_vbr188_feist` | LAME3.97 | vbr-mtrh | 18.6 | 18.56 | Genuine |
| corpus `mp3_vbr249_hives` | LAME3.97 | vbr-mtrh | 19.5 | 19.49 | Genuine |
| holdout `mp3_abr256_cagetheelephant` | LAME3.98b | abr | 19.7 | 19.49 | Genuine |
| holdout `mp3_lamevbr_cocteau` | LAME3.92 | vbr-rh | 19.3 | 19.51 | Genuine |
| final `mp3_lamev0_deadweather` | LAME3.99a | vbr-mtrh | 19.5 | 19.08 | Genuine |

## Cutoff against the tag lowpass (1,198 files with lowpass > 0)

Gap = fast-mode **Cutoff** − tag lowpass, in kHz.

| gap | files | Fake today | Genuine today |
|---|---|---|---|
| < −3 | 66 | 50 | 16 |
| −3 … −1.5 | 78 | 50 | 28 |
| −1.5 … −0.8 | 64 | 33 | 31 |
| −0.8 … −0.5 | 52 | 13 | 39 |
| −0.5 … +0.5 (**matches**) | 930 | 31 | 899 |
| +0.5 … +1.5 | 8 | 0 | 8 (no brickwall) |

- **Where a match sits.** For brickwall files the median gap is −0.33 kHz for CBR (p25 −0.53, p75 −0.29), −0.17 for vbr-rh and +0.02 for vbr-mtrh. The measured Cutoff lands a little below the filter setting.
  - LAME CBR 320 (lowpass 20.5, n = 593) has a median of 20.17 kHz. That agrees with the handoff's 19.95–20.2.
  - V2 (vbr-mtrh 18.6, n = 96) has a median of 18.82; vbr-rh at 19.0 (n = 140) has 18.82.
- **Cutoff matching the tag:** 891 of 922 brickwall matches (96.6 %) are Genuine today. The 31 Fakes split into two groups:
  - **15 with a non-default lowpass** that the audio matches: 11.0 kHz at 160 kbps (BobDylan.com webcasts, 8 albums), 15.0 at 256 (Radio 3 podcasts, 3), 16.0 at 320 (bootleg intros, 3) and 19.0 at 320 (1).
    - These are deliberate `--lowpass` choices, the usual way to re-encode an already band-limited source. The match says only that the encoder was told to cut there.
    - **A match supports Genuine only when the tag value is LAME's default for that bitrate or preset.**
  - **16 CBR 320 files with the default 20.5 kHz** and a Cutoff of 20.00–20.19, exactly the genuine LAME 320 range. They are Fake only through the **p50** branch, "Fake 320k from ~170–220k VBR" (`bw_p50 ≤ 17.5`, slope ≥ 35). Most are live intros and quiet openers.
    - Here the tag disagrees with today's verdict. The truth is unknown: a V2 → 320 Upscale would cap p97 near 18.8, not 20.1. These need a spectrogram look, not a rule (see Not yet specified below).
- **Cutoff far below the tag (gap < −0.8 kHz, 182 files).**
  - **≥ 250 kbps (CBR 256/320, ABR/VBR at V0 level): 135 files, 123 already Fake today.** The nominal bitrate already sets the same expectation the tag does, so the tag adds nothing. That includes the Isaak file: LAME 3.98 `-b 256`, tag 19.7, Cutoff 18.77, already Fake.
    - Of the 12 not Fake, 5 are LAME 3.92/3.93 CBR 320 files with an explicit 21.4–22.3 kHz lowpass and Cutoffs of 20.3–20.9 kHz. They are full-band and plainly genuine: a high explicit lowpass sits above what the audio reaches.
    - A 6th 21.4 kHz file has no brickwall (Cutoff 15.4, quiet content).
    - Two are VBR at ~250 kbps that land 0.9–1.4 kHz below their tag (18.1 kHz under 19.5, 18.1 under 19.0). That is inside the VBR spread.
    - Four sit exactly on the sfb21 cliff at 16.04–16.11 kHz: two ABR-320 radio broadcasts (299 and 304 kbps), one V0-level 271 kbps file, and one VBR 315 kbps file with a non-default 17.5 kHz lowpass.
  - **< 250 kbps: 72 files, 63 Genuine today.** 39 are on the sfb21 cliff (15.9–16.3 kHz), which LAME produces at 128–192 kbps and in VBR on quiet material. The rest are LAME 3.96 CBR 192, which carries a 19.5 kHz lowpass but measures 16.3–18.1 kHz. That is normal bit starvation, not history.

## Recommendation: no verdict rule

Neither half of the proposed rule is worth building.

1. **"Cutoff far below the tag → Suspicious"** fires on genuine LAME behaviour. At ≥ 250 kbps it duplicates the nominal-bitrate rules (123 of 135 already Fake). What's left is the sfb21 16 kHz cliff, which genuine VBR/ABR shares with Upscales (the open question of [Catch MP3 → V0 Upscales](../issues/10-vbr-upscales.md)), and explicit high lowpass values. Below 250 kbps, 63 of 72 far-below files are ordinary LAME encodes cut by sfb21 or bit starvation, not history. Masking those (sfb21 band, ≤ 192 kbps, lowpass > 20.5) leaves 5 of 1,198 files not already Fake. All 5 are VBR/ABR at 193–250 kbps, cutting at 17.4–18.1 kHz under a 19.0–19.5 tag, and three are lo-fi records (Guided by Voices, The Fall, Sonic Youth). That is too few, and too ambiguous, to justify a rule.
2. **"Cutoff matching the tag → supporting Genuine"** is true only for default lowpass values. It would only change the 16 p50-branch Fakes, and the tuning corpora can't prove that change: they hold no file with a usable lowpass apart from 9 library sources, all already Genuine except Isaak. The map's strictness rule needs proof on both tuning corpora before a Fake becomes Genuine.
3. **The tag can't see history.** It describes only the **last** encode. An Upscale made with the LAME CLI carries its final bitrate's default lowpass, which is the same expectation `nominal_bitrate_kbps` already gives. And 79 % of library MP3s have no tag at all.

**Possible later uses (not verdict rules):** the tag lowpass as an explanation line ("encoder lowpass 20.5 kHz; audio stops at 16.0 kHz"), or as a feature for item 7's calibration. Neither is needed to reach the destination.

## Consequences for other tickets

- **[Catch MP3 → V0 Upscales](../issues/10-vbr-upscales.md):** drop the LAME-tag candidate. Corpus Upscales are PyAV encodes (lowpass 0), and in the library the V0-level files on the 16.0–16.1 kHz cliff (tag 19.5–20.5) look the same whether they are genuine sfb21 or Upscales.
- **Observation for the fog:** the 320k p50 branch calls 16 library LAME CBR 320 files Fake (see the CSV: `category=fake`, `tag_lowpass_khz=20.5`, `gap_khz` −0.50…−0.31). Their p97 Cutoff and the tag both say genuine 320. Before any rule changes, decide by spectrogram whether they are false Fakes.
