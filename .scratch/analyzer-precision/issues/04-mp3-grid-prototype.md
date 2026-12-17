# Prototype the MP3-grid quantisation feature

Type: prototype
Status: open
Assignee: Javier Verón
Blocked by: 03

## Question

Does a measure of MP3 quantisation, taken on decoded audio at the best grid offset, separate **Genuine** files from MP3-derived ones where today's features can't?

Use the feature [How published methods detect an earlier MP3 encode](03-mp3-double-compression-research.md) recommends (grid contrast on the exact MP3 filterbank, stereo decode), as a throwaway script under `tests/`, run on `corpus/` and `corpus_holdout/` only. Report its distribution for:

- **genuine lossless** against **Transcodes** from 128 kbps, 320 kbps and V0, including the cases that are still hard today (Miles Davis and BADBADNOTGOOD V0, Skrillex 320, Django and Robert Johnson, the Horowitz 128 and 192 kbps transcodes);
- **genuine CBR MP3s** against **Upscales**, including Mertens CBR 256 and Victoria and Iotunn CBR 320. Log the best and second-best offsets for each: a gapless LAME → LAME chain may put both grids at the same phase (see the research resolution), so first check which case `build_corpus.py` produces;
- **short excerpts**, and quiet files after dither;
- the **runtime** per track in fast and deep mode, against the map's budget.

Done when the human has seen the separation plots or tables and decided whether the feature goes into `core/`, and as what kind of evidence (upgrade **Suspicious** only, or a rule of its own). Record that decision and the measured margins in the answer.
