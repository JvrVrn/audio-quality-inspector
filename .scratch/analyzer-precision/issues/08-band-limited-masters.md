# Collect genuine masters with a 19.4–19.8 kHz low-pass

Type: task
Status: open
Assignee: Javier Verón
Blocked by: 02

## Question

Are there enough genuine lossless masters with a gentle 19.4–19.8 kHz **Cliff** in the share to judge moving the smooth-lowpass veto below 19.8 kHz?

- Look for 5–10 such masters: early-90s CDs, Harmonia Mundi and Alia Vox early music, ECM.
- Exclude every track already used, including the **Sealed Set** from ticket 02.
- Copy them read-only and add them to `corpus_holdout/` as a **Tuning Corpus** extension with genuine chains.
- Score them with `run_corpus.py --features`.

Done when the answer lists, per master: **Cutoff**, slope, hf holes, ratio, whether the band is measurable, and the current verdict. Put these next to the LAME 256 and 320 **Transcodes** that sit in the same range. The answer must say whether a veto edge exists that separates them, or that none does.
