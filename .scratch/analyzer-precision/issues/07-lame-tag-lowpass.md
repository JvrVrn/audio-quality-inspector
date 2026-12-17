# What the LAME tag's lowpass tells us about library MP3s

Type: research
Status: open
Assignee: Javier Verón
Blocked by: none

## Question

How often do real library MP3s carry a LAME tag with a lowpass value, and how does that value relate to the audio's measured **Cutoff**? Use the MP3s in all `tests/test_samples/corpus*/_sources/` folders (results.csv has their cutoffs), and sample more from the share **read-only** if needed.

- Read the tag directly: in the Xing/Info frame, the byte after the 9-byte encoder string holds the lowpass in units of 100 Hz. Check whether mutagen exposes it too.
- For each file, record the encoder string, the tag lowpass, the measured **Cutoff** and the current verdict.
- Are there files whose **Cutoff** sits far below the tag lowpass, like the Isaak file with a `-b 256` tag cutting at 18.77 kHz? Does a cutoff matching the tag reliably mean **Genuine**?
- Which encoders write the field (LAME versions; Lavc writes 0) and which write no header at all?

Done when a findings file lists the table and recommends whether a rule is worth it. The rule would be: a cutoff matching the tag is supporting evidence for **Genuine**; a cutoff far below it gives **Suspicious**.
