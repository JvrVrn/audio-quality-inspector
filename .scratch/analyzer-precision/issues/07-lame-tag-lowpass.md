# What the LAME tag's lowpass tells us about library MP3s

Type: research
Status: closed
Assignee: Javier Verón
Blocked by: none

## Question

How often do real library MP3s carry a LAME tag with a lowpass value, and how does that value relate to the audio's measured **Cutoff**? Use the MP3s in all `tests/test_samples/corpus*/_sources/` folders (results.csv has their cutoffs), and sample more from the share **read-only** if needed.

- Read the tag directly: in the Xing/Info frame, the byte after the 9-byte encoder string holds the lowpass in units of 100 Hz. Check whether mutagen exposes it too.
- For each file, record the encoder string, the tag lowpass, the measured **Cutoff** and the current verdict.
- Are there files whose **Cutoff** sits far below the tag lowpass, like the Isaak file with a `-b 256` tag cutting at 18.77 kHz? Does a cutoff matching the tag reliably mean **Genuine**?
- Which encoders write the field (LAME versions; Lavc writes 0) and which write no header at all?

Done when a findings file lists the table and recommends whether a rule is worth it. The rule would be: a cutoff matching the tag is supporting evidence for **Genuine**; a cutoff far below it gives **Suspicious**.

## Resolution

Resolved 2026-12-17. Findings: [07-lame-tag-findings.md](../assets/07-lame-tag-findings.md). Per-file table: [07-lame-tag-table.csv](../assets/07-lame-tag-table.csv). Throwaway script: `tests/proto_lame_tag.py`. `core/` is unchanged.

**Measured.**
- **Share tags (read-only).** Tags were read for 12,690 MP3s (2 per album, 6,415 albums, corpus and **Sealed Set** albums excluded).
  - **79 % have no Xing/Info header at all.** 18.8 % carry a valid LAME tag with a lowpass, written by LAME 3.90–3.100.
  - Lavc/Lavf always write 0. So do the FFmpeg/PyAV encodes in every corpus chain, as FFmpeg's `mp3enc.c` confirms. LAME before 3.90, iTunes, FhG (VBRI), GOGO, BladeEnc and OMT write no lowpass at all.
  - mutagen exposes the value only internally, and only for `LAME…` strings.
- **Cutoffs.** One track per tagged album was measured in fast mode (1,258 albums), plus the 38 tuning-corpus library MP3s, of which 9 carry a lowpass.
  - The **Cutoff** matches the tag (±0.5 kHz) on 930 of 1,198 files, and 96.6 % of those are Genuine today. LAME CBR 320 sits at a median of 20.17 kHz under its 20.5 tag.
  - Isaak (`-b 256`, tag 19.7, Cutoff 18.77) is already Fake through the nominal bitrate.

**Recommendation: no verdict rule.**
- **Far below the tag.** At ≥ 250 kbps, 123 of 135 files are already Fake. The rest are the sfb21 16 kHz cliff or explicit 21.4–22.3 kHz lowpass values on full-band files. Below 250 kbps, 63 of 72 are normal LAME sfb21 or bit-starvation cuts. With those masked, 5 of 1,198 remain, too few and too ambiguous for a rule.
- **Matching the tag** supports Genuine only for LAME's default lowpass. 15 of the 31 matched Fakes match a deliberate `--lowpass` of 11–19 kHz (webcasts, radio, bootlegs). Matching can't be proved on the tuning corpora either, because no chain file carries a lowpass.
- **History.** The tag describes only the last encode, so it duplicates `nominal_bitrate_kbps`.
- **Later uses.** It may still serve later as an explanation line or a calibration feature; neither is needed for this map.

**Follow-ups.**
- [Catch MP3 → V0 Upscales](10-vbr-upscales.md) loses its LAME-tag candidate.
- New fog: 16 library LAME CBR 320 files are Fake only through the 320k p50 branch. Their p97 Cutoff (20.00–20.19) and tag (20.5) both say genuine.
