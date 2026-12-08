# Build the Sealed Set

Type: task
Status: open
Blocked by: 01

## Question

Build `tests/test_samples/corpus_sealed/` as this map's **Sealed Set**, before any rule changes:

- **Sources:** 15–20 lossless and 10–15 library MP3s copied read-only from the share. Exclude every track in `tests/test_samples/corpus*/_sources/*.source.txt`, including `corpus_final`.
- **Coverage:** the same mix as the held-out set (quiet and solo acoustic, historic transfers, ambient and choral, loud pop and metal, jazz, electronic, hi-res, non-LAME MP3s), plus a few real AAC/M4A files.
- **Chains:** every chain, including the new ones from ticket 01, and `--short` excerpts.

**Do not score it.** Don't run `run_corpus.py` on it or open any analyzer output for it until the final ticket. Record only the source list and the manifest size.

Done when the folder and `manifest.json` exist, and the answer lists the sources by genre/encoder (no scores).
