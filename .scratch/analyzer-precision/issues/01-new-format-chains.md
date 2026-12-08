# New format chains in the corpus builder

Type: task
Status: open
Blocked by: none

## Question

How does the current analyzer score formats no corpus covers yet? Find out by adding these chains to `tests/build_corpus.py` and building them into `corpus_holdout/` (a **Tuning Corpus**), then scoring them:

- AAC → FLAC: PyAV `aac` at 128 and 256 kbps, decoded and saved as FLAC;
- Opus → FLAC: PyAV `libopus` at 96 and 160 kbps. Opus always low-passes at 20 kHz;
- VBR re-encodes: 128 kbps → V0 and V2 → V0, both labelled **Upscale**;
- genuine M4A: AAC 256 and ALAC from the same sources, plus any real iTunes M4A files from the share.

First check that the venv's PyAV build has the `libopus` and `aac` encoders. If one is missing, record that and skip its chain.

Done when the chains are in `build_corpus.py` behind a flag, so existing corpora don't change unless asked, and `corpus_holdout/results.md` has scores for them. The answer lists, per new chain, how many files scored ok and which verdict path caught or missed them. It does not change `core/`.
