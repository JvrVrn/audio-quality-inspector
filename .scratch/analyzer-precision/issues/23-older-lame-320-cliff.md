# Check whether older LAME versions leave a 16 kHz cliff at 320 kbps

Type: prototype
Status: open
Assignee: Javier Verón
Blocked by: none

## Question

Can LAME 3.97, 3.98 or 3.99 empty the band above 16 kHz in a genuine CBR 320, so that its median spectrum shows the cliff behind "Fake 320k from ~170-220k VBR" (p50 ≤ 17.5 kHz, slope ≥ 35)?

[Check the p50-branch Fakes on library LAME 320 files](22-p50-branch-lame-320.md) found that LAME 3.100 never does, in 186 encodes of 31 sources at six quality settings. Most library files on that branch were made by the older versions, and 18 of them are lone tracks in albums that are otherwise Genuine ([findings](../assets/22-p50-branch-findings.md)).

- The old encoders aren't on this machine. Getting them means downloading a build, so ask the human first and agree on the source.
- Encode the same lossless sources at 320 with each version and its usual presets, and measure with `tests/proto_p50_lame_quality.py`'s method. Add sources with weak treble (1970s–80s analogue recordings).

If an older version does it, the branch calls genuine files Fake, and the human decides whether it becomes Suspicious per file or needs the tag's encoder version. If none does, the lone tracks are more likely real Upscales, and the album check can be reconsidered.
