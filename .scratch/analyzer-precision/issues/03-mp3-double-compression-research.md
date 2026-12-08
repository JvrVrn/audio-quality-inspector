# How published methods detect an earlier MP3 encode

Type: research
Status: open
Blocked by: none

## Question

What do published methods measure to detect that decoded audio once went through an MP3 encoder? Cover MP3 double-compression and compression-history detection, the "fake quality" MP3 literature, and any open-source implementations. For each method, find:

- the feature: small-MDCT-coefficient statistics, quantisation-step clustering, Benford-like distributions, frame-offset search, …;
- whether it needs the MP3 bitstream or works on decoded PCM, which is our case for **Transcodes**;
- how it behaves on quiet material and after 16-bit dither;
- reported accuracy at 128–320 kbps and for MP3 → MP3 **Upscales**;
- the compute cost, and how the frame offset is found;
- whether it carries over to AAC.

Done when a findings file exists, with sources linked, that recommends which feature to prototype first in ticket 04.
