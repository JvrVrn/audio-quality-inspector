# Build the Sealed Set

Type: task
Status: closed
Assignee: Javier Verón
Blocked by: 01

## Question

Build `tests/test_samples/corpus_sealed/` as this map's **Sealed Set**, before any rule changes:

- **Sources:** 15–20 lossless and 10–15 library MP3s copied read-only from the share. Exclude every track in `tests/test_samples/corpus*/_sources/*.source.txt`, including `corpus_final`.
- **Coverage:** the same mix as the held-out set (quiet and solo acoustic, historic transfers, ambient and choral, loud pop and metal, jazz, electronic, hi-res, non-LAME MP3s), plus a few real AAC/M4A files.
- **Chains:** every chain, including the new ones from ticket 01, and `--short` excerpts.

**Do not score it.** Don't run `run_corpus.py` on it or open any analyzer output for it until the final ticket. Record only the source list and the manifest size.

Done when the folder and `manifest.json` exist, and the answer lists the sources by genre/encoder (no scores).

## Resolution

Resolved 2026-12-17. **Not scored**: neither `run_corpus.py` nor the analyzer has run on it. `core/` is unchanged.

**Built.** `tests/build_corpus.py --root tests/test_samples/corpus_sealed --short --formats` (every chain, `--short` excerpts, the `--formats` chains, synthetic cases).
- `corpus_sealed/manifest.json`: **840 entries**, all files present: 272 genuine, 528 fake, 3 not_fake, 1 inconclusive, 36 unverified (the sources as-is). By folder: fake_lossless 269, fake_mp3 171, short 140, genuine_mp3 120, genuine_lossless 44, genuine_m4a 40, synthetic 20, _sources 36. About 3.5 GB.
- **36 sources** in `corpus_sealed/_sources/`, each with a `.source.txt` holding its share path. They were chosen from a full server inventory (via `ssh home-server`), read-only. No artist from any `corpus*/_sources` was used, apart from one deliberate exception (below), so no track overlaps.
- A copy is in the corpus backup under `tests/test_samples/corpus_sealed/`.

**Lossless (20).** All are 44.1/16 unless noted.

| genre | source |
|---|---|
| quiet / solo acoustic | Tete Montoliu, *Songs for Love* (solo piano); Chet Atkins & Mark Knopfler, *Neck and Neck* (guitars); Bill Douglas, *Deep Peace* (new age) |
| historic transfers | Lester Young, *Le Dernier Message*; Francisco Canaro & Carlos Roldán, *Que Me Quiten Lo Bailao* (1940s tango, remastered); Sidney Bechet, *En concert avec Europe 1* (1957–58 live) |
| ambient / choral / orchestral | Francisco Guerrero, *Sacrae Cantiones*; Fauré, *Requiem*; Andreas Vollenweider, *White Winds*; Holst, *The Planets* (Ormandy, analogue era) |
| loud pop / rock / metal | The Ocean, *Holocene*; Green Day, *American Idiot*; ROSALÍA, *MOTOMAMI+* |
| jazz | Charles Mingus, *Mingus Ah Um*; Charlie Haden, *Nocturne* |
| electronic | Depeche Mode, *Violator*; Air, *Talkie Walkie* |
| hi-res | Rigoberta Bandini, *Jesucrista Superstar* (48/24); Extremoduro, *Para todos los públicos* (44.1/24); Panic! At The Disco, "Karma Police (Live in Denver)" (96/24) |

The library has no 96 kHz album by an unused artist. The only 96 kHz material is Amarok *Hero* and Panic! *A Fever You Can't Sweat Out (20th Anniversary)*, both already in a corpus. The Panic! pick is a **different recording** (a live track on disc 3) from the studio track `corpus*/` uses, and it is the one artist exception.

**Library MP3 (12).** Encoder IDs are from the Xing/Info/LAME header bytes, and mutagen where it reads them.

| encoder / format | source |
|---|---|
| GOGO, 128 CBR, no header | King Crimson tribute, *Schizoid Dimension* |
| Lavc, 320 CBR (Info) | ELO, *Balance of Power* |
| Lavf, VBR ~275k | The Claypool Lennon Delirium, *Monolith of Phobos* |
| Info header, no encoder string: 320 CBR and 192 CBR | Justice, *Hyperdrama* (electronic); Garbage, *Not Your Kind of People* |
| non-LAME VBR (Xing, no LAME tag): 48 kHz ~262k and 44.1 kHz ~201k | Tom Waits, *VH1 Storytellers*; The Breeders, *Last Splash* |
| "LAME ALT" string with no version, VBR ~264k | Weezer, *Pinkerton* |
| 320 CBR, no header, 48 kHz | Mark Knopfler, *Live Privatiers* |
| LAME 3.97 `-b 160`, **22.05 kHz** (MPEG-2) | Bob Dylan, *BobDylan.com Performances Vol. 7* |
| LAME 3.97 `-V 0 --vbr-new`, 48 kHz | Sarah Vaughan, *Songs of the Beatles* |
| LAME 3.99.1 `-b 320`, 48 kHz vinyl rip | Arctic Monkeys, *AM (Deluxe Vinyl Edition LP)* |

**Library AAC M4A (4).** iTunes Store 256k: Lissie, *Why You Runnin'*, and a *Dark Side of the Moon* covers album. iTunes 10 rip at 256k: The Chemical Brothers, *Come With Us*. iTunes 9 rip at 192k: Richard Thompson, *Best Of*. The library has no ALAC by an unused artist; the ALAC chain comes from the lossless sources.

**Facts later tickets depend on.**
- **PyAV 18.1 broke the builder's 24-bit writer:** `AudioCodecContext.bits_per_raw_sample` no longer exists. `write_pcm` now sets it only when it exists. The output is unchanged: FFmpeg's FLAC encoder defaults `s32` to 24 bits, and `pcm_s24le` is 24-bit by definition (both checked with mutagen). The existing corpora were built with an older PyAV and are unaffected.
- **Two library MP3s don't decode in PyAV** (`InvalidDataError` from `avcodec_send_packet`), so `build_corpus.load` aborts on them: The Smiths, *Complete John Peel Sessions* 03 (LAME 3.89, 128k, 48 kHz), and Portishead, *Dummy* 03 ("LAME EOS" string). They were swapped for Vaughan and Weezer. How the app's decoder handles such files is untested.
- Excluded from future picks (ticket 08 included): all 36 sources above, plus the two undecodable files.

