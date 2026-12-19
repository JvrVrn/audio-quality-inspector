# Check the p50-branch Fakes on library LAME 320 files

Type: prototype
Status: open
Blocked by: none

## Question

Does the 320k p50 branch in `evaluate_track` ("Fake 320k from ~170–220k VBR": `bw_p50 ≤ 17.5 kHz`, slope ≥ 35) over-fire on quiet material, and if so, what should those files get?

16 library albums are Fake only through that branch, while their p97 **Cutoff** (20.00–20.19 kHz) and LAME tag lowpass (20.5 kHz) both look like a genuine LAME 320. Most are live intros and quiet openers ([07 findings](../assets/07-lame-tag-findings.md), [07-lame-tag-table.csv](../assets/07-lame-tag-table.csv)). The **Lattice Hit** now exists and didn't when they were found. A V2 → 320 **Upscale** with aligned grids should show one.

- Measure the Lattice Hit and eligible bands on those 16 files and on the other tracks of their albums. The scan is skipped on files that are already Fake, so call it directly. The library is read-only.
- Look at their spectrograms: is the p50 cliff only there in quiet passages?
- Check which tuning-corpus Upscales only the p50 branch catches, and which of those the lattice catches too.

Then decide with the human: keep the branch, gate it, or make it **Suspicious** when the p97 Cutoff is in LAME 320's range and the lattice is low. A low Lattice Hit clears nothing by itself (Upscales cut from an excerpt look genuine), and turning **Fake** into **Genuine** needs proof on both tuning corpora.
