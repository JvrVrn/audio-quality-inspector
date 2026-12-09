# How published methods detect an earlier MP3 encode

Research for ticket [03](../issues/03-mp3-double-compression-research.md); feeds the prototype in ticket [04](../issues/04-mp3-grid-prototype.md).
Researched 2026-12-09. Terms follow `GLOSSARY.md`. One term used here isn't in the glossary yet:

- **Grid**: the framing of an earlier lossy encode, still visible in decoded audio. For MP3 it repeats every 576 samples (one granule). Analysed at the right offset, the coefficients the encoder zeroed come back as near-zeros. A **Codec Hole** is the same zeroing seen through our STFT, which is blurred because the STFT isn't aligned to the codec's transform.
- **Grid contrast**: how far the best offset stands out from the other offsets.

Both are candidates for the glossary if ticket 04 keeps the feature.

## Answer in one paragraph

Prototype first a **grid contrast from an active-coefficient count on the exact MP3 analysis filterbank**: the layer-III polyphase filterbank, an 18-line MDCT per subband, and the alias butterflies, long blocks only. For every offset 0–575, count the coefficients that stand above the 16-bit rounding-noise floor. Count on L/R and on M/S and keep the smaller count per granule. Then score the lowest-count offset as a robust z against the median of nearby offsets. This is the "number of active coefficients" (NAC) idea of Yang, Qu & Huang (2008), as refined in two current open-source detectors (`choon`, `trueflac`) and in Derrien's Lossless Audio Checker code. It is the only family that:

- works on decoded PCM, which is what a **Transcode** gives us;
- doesn't care where the **Cutoff** is;
- has been reported to survive 16-bit dither at 128–320 kbps and V0.

The bitstream methods from the "fake-quality MP3" literature (Yang/Shi/Huang 2009, Liu/Sung/Qiao 2010, Qiao 2013, Bianchi 2014) need the quantised values from the MP3 bitstream. They only cover **Upscales**, and none was tested at 256/320 kbps as the second bitrate. Treat them as a later, second step for the MP3-container case.

## The two problem settings are different

| | **Transcode** (MP3 → FLAC/WAV) | **Upscale** (MP3 → MP3 320/V0) |
|---|---|---|
| What we hold | 16-bit PCM, usually dithered | an MP3; PyAV decodes it to exact float PCM |
| Grid present? | yes, one grid from the earlier encode | always the container's own grid, plus maybe the earlier one |
| Question | is there *any* MP3 grid? | is there a *second* encode under the container's own? |
| Literature that fits | decoded-PCM grid methods (§1) | bitstream double-compression methods (§2) |

## 1. Methods that work on decoded PCM

### 1.1 Inverse decoder (Fraunhofer: Herre & Schug 2000; Moehrs, Herre & Geiger 2002)

- **Feature.** Recover the framing, filterbank and quantiser parameters of a past encode from the decoded audio alone. The 2000 paper works this out for AAC. The 2002 paper is "a first working Inverse Decoder based on MP3". Kim & Rafii summarise the idea as searching "for the compression parameters and framing conditions which match those used for the encoding, by measuring traces of compression … time-frequency coefficients quantized to zero".
- **Input.** Decoded PCM.
- **Other facts.** Both are AES preprints behind a paywall, so I read only the bibliographic records and the summaries in later papers. No accuracy figures were available.
- **Sources:** [Herre & Schug, AES 109, preprint 5256](https://www.aes.org/e-lib/browse.cfm?elib=9082); [Moehrs, Herre & Geiger, AES 112, preprint 5576](https://www.aes.org/e-lib/browse.cfm?elib=11346) (bibliographic record on [FAU CRIS](https://cris.fau.de/publications/106519864)); the summary is §I of [Kim & Rafii 2018](https://new.eurasip.org/Proceedings/Eusipco/Eusipco2018/papers/1570436395.pdf).

### 1.2 Frame offsets via the number of active coefficients (Yang, Qu & Huang 2008/2012; Korycki 2014)

- **Feature.** Count the "active" MDCT coefficients at each candidate frame shift. The NAC minimum falls on the encoder's grid, at shifts that are multiples of the window hop. Korycki gives the formula: shift the signal by j = 0…1023 samples (AAC long blocks), take the MDCT, and compute `M = log10(max(X²·10^10, 1))` per coefficient. That counts coefficients with |X| > 10⁻⁵ on a ±1 scale. The per-frame sum C is the NAC, and offset = argmin_j C. Hicsonmez et al. describe the 2008 MP3 method as using "the number of non-zero spectral coefficients and the properties of sorted spectral coefficient values".
- **Input.** Decoded PCM. It is meant for "recordings … decoded to lossless format, and without repeated encoding" (Korycki).
- **Accuracy.** Search summaries of Yang 2008 quote frame-offset detection above 94 % across bitrates, but I couldn't read that paper itself. Korycki measured tampering detection on AAC and Vorbis at 64–128 kbps: ALG3 reaches TAR 0.98–1.0 with 0–6 false acceptances. He found AAC 64k the worst, "caused by default bandwidth limitation".
- **Quiet material and dither.** The 10⁻⁵ floor is right at 16-bit rounding noise (2⁻¹⁵/√12 ≈ 8.8·10⁻⁶ on a ±1 scale). With dither, as written, it would count noise as active. Korycki adds a histogram test (no magnitudes between 10⁻⁵ and 10⁻⁴ at the right offset), which has the same problem. Inference: on 16-bit dithered files the floor has to be raised to a multiple of the rounding noise, as `choon` and `trueflac` do (§3).
- **Offset search.** Exhaustive, one MDCT per shift.
- **AAC.** Yes. Korycki runs the same scheme on AAC with 2048/256 windows and all four window types (long, start, short, stop).
- **Sources:** [Yang, Qu & Huang 2008, MM&Sec, doi:10.1145/1411328.1411334](https://doi.org/10.1145/1411328.1411334); [Yang, Qu & Huang 2012, ACM TOMM 8(2S), doi:10.1145/2344436.2344441](https://doi.org/10.1145/2344436.2344441); [Korycki 2014, Archives of Acoustics 39(1), doi:10.2478/aoa-2014-0007](https://journals.pan.pl/Content/101430/PDF/07_paper.pdf) (eqs. 16–19, Tables 1–2); [Hicsonmez, Uzun & Sencar 2013](https://yunus.hacettepe.edu.tr/~samethicsonmez/papers/iccspa2013.pdf) §I.

### 1.3 Energy differences between adjacent offsets (Kim & Rafii 2018, Gracenote)

- **Feature.** For each start sample i, compute the spectrogram in dB with the codec's transform: for MP3, a plain **1152-sample sine-window MDCT, hop 576**, explicitly not the real hybrid filterbank. Take the mean energy over all cells, then the difference between successive starts. At the true grid, zeroed coefficients make the energy drop sharply. The authors state that this measure is "more robust to changes in the audio content" than counting zeros. Per 1 s block they z-normalise the differences and take the maximum. They then combine blocks as a circular mean: score = radius, offset = angle modulo the hop.
- **Input.** Decoded PCM: one-minute excerpts encoded by FFmpeg and "converted back to WAV files".
- **Accuracy.** 20 excerpts per cell.
  - Digital set: MP3 1.0 at 96/128/192/256 kbps and **0.9 at 320 kbps**. AAC (2048, KBD α=4) 1.0 at every bitrate.
  - Analog set (adds noise and sample drift): MP3 0.95 / 0.75 / 0.7 at 192 / 256 / 320 kbps.
  - Errors cluster at high bitrates and "soft audio content (e.g. quiet scenes in movies)", where fewer coefficients are zeroed. Blocks with very low scores are discarded.
  - This is codec *identification*: there is no genuine-lossless class, so the paper reports no false-positive rate on genuine audio.
- **Cost.** One spectrogram per sample offset, on 1 s blocks. "Future work includes … a more efficient search algorithm."
- **AAC.** Yes, as a separate parameter set. It was the best-detected codec.
- **Source:** [Kim & Rafii, EUSIPCO 2018, doi:10.23919/EUSIPCO.2018.8553611](https://new.eurasip.org/Proceedings/Eusipco/Eusipco2018/papers/1570436395.pdf) §III–IV, Tables I–II.

### 1.4 Requantisation error on the codec lattice (Derrien / Lossless Audio Checker 2015–2019)

- **Feature.** Re-analyse with the exact MP3 hybrid filterbank: PQMF, then a 36-point MDCT per subband, then alias butterflies, with long, start, stop and short windows. For each scalefactor band and candidate scalefactor, apply MP3's |x|^(3/4) power law and measure the mean squared distance to the nearest integer. A band "hits" when that error is below a threshold tau derived from the uniform-rounding variance (mu = 1/12, false-hit probability 10⁻²). The score is hits / bands. A file is flagged when the best offset's score exceeds 0.025.
- **Input.** Decoded PCM (WAV).
- **Stereo and quiet material.** It analyses L, R, M = (L+R)/2 and S = (L−R)/2. **Only the 8 highest-energy 1152-sample windows are used**, which is the code's answer to quiet material.
- **Offset search.** All offsets 0…575, one sample apart. Each offset re-runs the filterbank, so there is no reuse.
- **Accuracy.** The 2015 AES paper reports "100 % of success for upscaling and transcoding", but its transcoding detector covered **AAC only** in that version. Derrien 2019 reports, on 1,576 iTunes AAC files, null false positives and very low false negatives, "provided a sufficiently long computation time is allowed". I found no published MP3 accuracy for this code. An anecdotal Hydrogenaudio report says MP3 → FLAC files made through lossyFLAC came back clean.
- **AAC.** It was built for AAC first; the MP3 detector is the port.
- **Sources:** [Lacroix, Prime, Remy & Derrien, AES 139, paper 9416](https://www.aes.org/e-lib/browse.cfm?elib=17972); [Derrien, JAES 67(3) 2019](https://www.aes.org/e-lib/browse.cfm?elib=19892); MIT-licensed MATLAB reference code at [craft-and-code/lac-transcoded](https://github.com/craft-and-code/lac-transcoded), files `MP3_detector/main_mp3.m`, `detect_mp3.m` and `init_mp3.m`; [Hydrogenaudio thread](https://hydrogenaud.io/index.php/topic,112815.0.html) (anecdotal).

### 1.5 Learned detectors on spectrograms (no grid)

These work on decoded PCM, but they learn the same **Cutoff**, **Cliff** and **Codec Hole** cues we already measure. Koops et al. show the weakness directly. A CNN that scores 98.4 % on MP3 320 under matched conditions falls to **60.9 %** when the encoder lowpass is varied (14–20 kHz). It recovers only after training with random spectrum masks. These papers also call codec-parameter search "computationally very expensive, especially when multiple codecs are considered". None of them gives us a cutoff-independent signal.

- Hennequin et al., ICASSP 2017 (Deezer): CNN on spectrograms, codec-independent. [Summary](https://newsroom-deezer.com/2017/04/codec-independent-lossy-audio-compression-detection/).
- Koops, Micchi & Quinton, ISMIR 2024: [arXiv:2407.21545](https://arxiv.org/abs/2407.21545).
- Seichter et al., ICASSP 2016 (Fraunhofer IDMT) does use the **grid**. It first finds the AAC framing offset with Gärtner et al.'s method, re-derives the quantised MDCT, and then a CNN estimates the bitrate: 94.65 % on 116 ms, 97.9 % on 2 s. [PDF](https://www.tu-ilmenau.de/fileadmin/Bereiche/IA/neurob/Publikationen/conferences_int/2016/Seichter-ICASSP-2016.pdf).
- Gärtner et al., AES 136 (2014), "Efficient cross-codec framing grid analysis", covers MP3, mp3PRO, AAC and HE-AAC. It is paywalled and only the abstract was read. [AES e-lib 17240](https://www.aes.org/e-lib/browse.cfm?elib=17240).
- D'Alessandro & Shi, MM&Sec 2009: high-frequency spectrum plus an SVM on decoded audio. They report 97 % bitrate classification and 99 % on 320 kbps files transcoded from 128/192. It is a cutoff method, the same family as our current rules. [PDF](https://briandalessandro.com/files/publications/2009_ACM_MMSEC.pdf).
- Luo, Luo, Yang & Huang, ICASSP 2012, and the 2014 TOMM paper identify MP3, WMA or AAC history and bitrate from WAV. Hicsonmez et al. describe the 2012 method as comparing "the average number of zero-valued MDCT coefficients and the mean values of MDCT coefficients grouped into 24 bins". Full text not read. [doi:10.1109/ICASSP.2012.6288233](https://doi.org/10.1109/ICASSP.2012.6288233), [doi:10.1145/2575978](https://doi.org/10.1145/2575978).

## 2. Methods that need the MP3 bitstream (the "fake-quality MP3" literature)

All of these read the **quantised** MDCT integers from the MP3 being tested, so they target **Upscales**, not **Transcodes**. All test LAME or similar encoders, with the second bitrate at most 192 kbps.

| method | feature | reported accuracy (BR1 → BR2) |
|---|---|---|
| **Yang, Shi & Huang 2009**, "Defeating fake-quality MP3" (MM&Sec, pp. 117–124) | Count of quantised MDCT coefficients equal to **±1**. A single encode has "many more" small values than a fake-quality file, whatever the source bitrate. Threshold detector. | Measured by Bianchi et al. on 4 s clips (Table 3 there): 64→96…192: 99.3–99.9 %; 128→160/192: 99.2/98.1 %; 160→192: 98.0 %; drops for BR1 > BR2. It falls below 2 s of audio. |
| **Yang, Shi & Huang 2010** (SPIE 7541) | **First-digit (Benford-like) distribution** of quantised MDCT coefficients, 9-D, overall or per band, with an SVM. | Not read first-hand. [doi:10.1117/12.838695](https://doi.org/10.1117/12.838695) |
| **Liu, Sung & Qiao 2010** (Cogn. Comput. 2:291–296); **Qiao, Sung & Liu 2010** (ACM MM '10) | Statistics of zero and non-zero quantised MDCT coefficients, over all frequencies and per scalefactor band (117 features), with an SVM. | Bianchi Table 2 ("LSQ"): 64→96…192: 99.9–100 %; 128→160/192: 98.1/100 %; 160→192: 99.9 %. Also works for many BR1 > BR2 pairs. Holds down to 1/8 s windows. |
| **Qiao, Sung & Liu 2013** (ICSPCC), "content-independent features" | Reference-based features on quantised MDCT, with SVM and a neuro-fuzzy classifier. | Abstract only, no figures retrieved. Cited in [Xiang et al. 2022](https://arxiv.org/abs/2203.16499) ref. [12]. |
| **Bianchi, De Rosa, Fontani, Rocciolo & Piva 2013/2014** | **Calibration.** Decode, drop a few PCM samples (10 in their example) so the trimmed signal no longer lines up with the MP3 frame borders, re-encode at the observed bitrate, and take the **χ² distance** between the two 2000-bin histograms of quantised MDCT values. One scalar, one threshold per BR2. Also estimates BR1 by nearest neighbour. | 4 s clips, BR2 ≤ 192: **99.9 % whenever BR2 > BR1**, about 50 % (chance) when BR2 ≤ BR1. Stable down to 1/8 s for BR2 = 192. |
| Ma et al. 2014; Yan et al. 2018 | Scalefactor and Huffman-table statistics, including the same-bitrate and triple-compression cases. | Cited in Xiang et al. 2022 ref. [13]–[15]; not read. |
| Xiang, Bestagini, Tubaro & Delp 2022 | Transformer on per-frame bitstream data: quantised MDCT, scalefactors, Huffman tables, block types. | Localisation; [arXiv:2203.16499](https://arxiv.org/abs/2203.16499). |

The primary source for the table is Bianchi et al., EURASIP J. Inf. Secur. 2014:10, [doi:10.1186/1687-417X-2014-10](https://doi.org/10.1186/1687-417X-2014-10): the related work, Tables 1–3, and Fig. 10. The YSH, LSQ and calibration rows above are their descriptions and measurements.

What carries over to us:

- **Quiet material and dither:** none of these papers address it, because they never leave the bitstream.
- **Cost:** a histogram (cheap) plus, for Bianchi, one extra LAME encode per file (not cheap).
- **AAC:** none of them cover it.
- **The key fact:** all of these features are computed on the *integers of the last encode*. PyAV doesn't expose those integers. We could still recover them from PyAV's float decode by re-analysing on the container's own grid and snapping to the |x|^(4/3)·2^(step/4) lattice, as `choon` and Derrien do. That makes YSH's ±1 count, and the zero and non-zero statistics, reachable without a bitstream parser. That is a second prototype, not the first.

## 3. Open-source implementations

| project | language / licence | MP3 transform | statistic | offsets | reported results |
|---|---|---|---|---|---|
| [`tetra-fox/choon`](https://github.com/tetra-fox/choon) | Rust, MPL-2.0 | exact layer-III hybrid: 512-tap polyphase, 18-line MDCT with sine window, alias butterflies. Long blocks only. (`src/grid/mp3.rs`) | Per granule, count of coefficients above `NOISE16 = 2⁻¹⁵/√12` × gain. Takes **min(L/R, M/S)** per granule and sums over granules. Robust z of the per-offset count against the **median within ±16 offsets** (MAD-scaled). Four stretches of 40,960 samples at 20/40/60/80 %. A stretch under −20 dBFS and > 10 dB below the loudest is replaced by the loudest. Grid if **z ≥ 7** and **≥ 3 of 4 stretches agree** (`thresholds.rs`). | All 576. The 32 polyphase phases (o mod 32) are each computed once and reused across the 18 subband-sample starts. | README: LAME CBR 96–320 and V0–V9 decoded to FLAC detected **100 %** (13,440 files). MP3 and AAC decodes "with gain, dither or peak normalization" 16,799/16,800. Lossless masters and their 16-bit dithered copies: **0 of 5,361** flagged. Caveat: thresholds "were tuned on these files". Dither type not stated. |
| [`opalehq/trueflac`](https://github.com/opalehq/trueflac) ([PyPI](https://pypi.org/project/trueflac/)) | Python + numpy, MIT; v0.1.2, released 2026-12-07 | MP3: the 576 **synthesis** shapes (decoder side), correlated with the signal through FFTs (`mp3grid.py`). AAC and Vorbis: 2048 MDCT with sine, KBD and Vorbis windows (`grid.py`). | Fraction of coefficients **above 3 kHz** whose magnitude is below 2⁻ᵉ (e = 13…18 for MP3). For AAC, the floor is 2 × the rounding noise for the file's bit depth. Contrast = (max − median) / (1.4826·MAD, min 0.002). Suspect from **10**; genuine stays **< 6**. Two chunks at 35 % and 65 % must agree on the start modulo 576/1024. | 6,912 lags (12 granules) per chunk for MP3; 1,024 for AAC. | 22-clip bench. MP3 128/192/256/320 flagged 22/22/21/21, V0 22/22, genuine 0/22. AAC 256 (ffmpeg / Apple) 19/22 and 18/22. The limitations section adds that noise-shaped dither "can hide AAC (Apple AAC: 11 of 22)". **~0.9–1.5 s per file** for all tests (Apple Silicon). Small bench, new release. |
| [`craft-and-code/lac-transcoded`](https://github.com/craft-and-code/lac-transcoded) | MATLAB, MIT (Derrien, CNRS 2018) | exact hybrid with all four block types | Requantisation error (§1.4) | All 576, re-run per offset | See §1.4. |
| [`spideyonmoon/audio-forensic`](https://github.com/spideyonmoon/audio-forensic) | not read | AAC MDCT | "re-round to integers" (per search snippet) | – | not checked |

Inference: the two maintained tools independently converged on the same design, which is also what the papers suggest. It has four parts: the exact codec filterbank, a count against the 16-bit noise floor, a robust z against neighbouring offsets, and agreement across stretches.

## 4. Answers to the ticket's questions, per feature family

| question | NAC / grid contrast (1.2, 1.3, `choon`, `trueflac`) | requantisation lattice (1.4) | bitstream statistics (§2) |
|---|---|---|---|
| needs the bitstream? | no | no (needs the exact filterbank) | **yes**; on PCM, only after lattice recovery |
| quiet material | weak; gate on energy (LAC keeps the 8 loudest windows; `choon` swaps in the loudest stretch) and fall back to **Inconclusive** | the same gating | not studied |
| 16-bit dither | works if the "active" floor is set above the rounding noise (`choon` 2⁻¹⁵/√12-based; `trueflac` 2×). Reported to survive dithered copies. Kim & Rafii survive analog noise at 0.7–1.0. | probably more fragile: dither moves values off the lattice. Untested in what I read. | n/a |
| 128–320 kbps | Kim & Rafii: 1.0 up to 256, 0.9 at 320. `choon`: 100 % at 96–320 and V0–V9. `trueflac`: 21–22/22. | AAC: no false positives on 1,576 files; MP3 unpublished | BR2 ≤ 192 only |
| MP3 → MP3 **Upscale** | `choon` flags MP3 → MP3 → FLAC (1,428/1,428), but any one grid suffices there. Separating a *second* grid inside an MP3 is not reported anywhere. | not reported | 98–100 % for BR2 > BR1 ≤ 192 (Bianchi, YSH, LSQ) |
| cost | the most expensive part is the offset search; see §5 | per-offset × per-band scalefactor search; the heaviest | cheap histogram, but needs integers |
| offset search | exhaustive 0–575; reuse the polyphase stage per phase (o mod 32) | exhaustive | not needed (bitstream) |
| AAC | yes: 2048 MDCT, hop 1024, sine/KBD α=4, 1,024 offsets (Kim & Rafii, Korycki, Gärtner, Seichter, `choon`, `trueflac`) | yes; that's where Derrien started | no |

## 5. Recommendation for ticket 04

**Prototype the grid contrast from an active-coefficient count on the exact MP3 hybrid analysis filterbank.** Use `choon`'s design as the template, written in numpy.

1. **Transform.** Use the layer-III analysis filterbank, long blocks only: 512-tap polyphase, 18-line MDCT with sine window on 36 subband samples, and the 8 alias butterflies. The constants are in `init_mp3.m` and `mp3.rs`, both from ISO/IEC 11172-3. Prefer it to a plain 1152-sample MDCT. The published tools that report high accuracy all use the exact filterbank (`choon`, `trueflac`, LAC). Kim & Rafii show that a plain MDCT can *locate* a grid with an energy-difference score, but it doesn't reproduce the zeros, so a count against the noise floor loses its contrast.
2. **Statistic.** For each offset, sum over granules the count of coefficients with |X| > k·σ, where σ is the 16-bit rounding noise: 2⁻¹⁵/√12 on a ±1 scale. Start the scan at k = 2 (`trueflac`'s factor) and also try k = 4. Use L, R, M and S, taking the per-granule minimum of the L/R and M/S counts as `choon` does. This needs a **stereo** decode: `core/decoder.py` currently down-mixes to mono in the resampler, which loses S, and on L/R-coded granules it mixes two different zero patterns. Also record the count per band region (for example < 6 kHz, 6–16 kHz, > 16 kHz). Music that ends at ~6 kHz can only show contrast where it has content: the band above holds only dither at every offset. So don't copy `trueflac`'s ≥ 3 kHz restriction.
3. **Score.** Robust z = (median of the ±16 neighbouring offsets − count at the offset) / (1.4826·MAD). Also log `trueflac`'s global (max − median)/MAD form so the two can be compared. Mask ±16 around the best offset and log the **second-best** offset and its z as the Upscale probe.
4. **Search on little audio, then confirm.** Search all 576 offsets on the loudest ~1–2 s of one fast-mode window; Kim & Rafii get usable estimates from 1 s blocks. Then evaluate only that offset, plus its neighbours for the z, on the other two windows. Fast-mode windows start wherever the seek landed, so convert each window's first-frame `pts` into an absolute sample index before comparing offsets. Otherwise search each window independently. Gate out windows below about −20 dBFS, or keep the loudest granules as LAC does, and return **Inconclusive** when no window passes.
5. **Runtime estimate.** This is arithmetic from the loop structure, not measured. For 2 s at 44.1 kHz:
   - the 32 polyphase passes cost ~80 MAC/sample each, about 0.23 G MAC per channel;
   - the hop-1 sliding 36→18 MDCT over all phases costs about 20.7 k MAC per input sample, about 1.8 G MAC per channel.

   As batched float32 `matmul` that is roughly 0.05–0.2 s per channel. M/S needs no extra transform, because the filterbank is linear. That is near the **0.3 s** fast-mode budget, so measure first, and shrink the search excerpt to ~1 s if needed. Deep mode adds the same constant plus one offset over the whole track, well inside **+30 %** of the 4.9 s median. `trueflac`'s FFT-correlation route is the alternative if matmul is too slow.
6. **Corpora to run** (ticket 04 list): genuine lossless against Transcodes from 128/320/V0, and the hard cases. Expectations from the literature:
   - **V0 → FLAC of dense jazz reaching Nyquist** (Miles Davis, BADBADNOTGOOD): should separate, since the grid doesn't depend on the **Cutoff** (`choon`, `trueflac` V0 = 100 %).
   - **320 → FLAC** (Skrillex): the weakest MP3 case everywhere (Kim & Rafii 0.9, `trueflac` 21/22).
   - **Music ending at ~6 kHz** (Django, Robert Johnson): contrast only from the low band. Unknown; this is a real test.
   - **Quiet files after dither** (Horowitz): energy gating will matter.
   - **Resampled chains** (`_from320_up96k`, `_sr44k`): the grid is destroyed by resampling (`choon`, `trueflac` both say so). Expect no grid. Don't count these as feature failures; the **Cliff** rules still cover them.

### Upscales: main risk, keep it exploratory

- **The two grids may coincide** (inference from LAME's source). LAME's `encoder.h` defines `ENCDELAY 576` and `DECDELAY 528` and states "total Encode+Decode delay = ENCDELAY + 528 + 1" (= 1105). A gapless decoder removes exactly that, so a LAME → gapless decode → LAME chain puts **both grids at the same phase** relative to the music. The second-grid idea in `HANDOFF-analyzer-next-steps.md` then sees one grid. A non-zero second offset is only expected when the intermediate decode wasn't trimmed, for example 1105 mod 576 = 529, or when the two encoders' delays differ (FhG, iTunes, old LAME). Ticket 04 should log the best and second-best offsets for genuine CBR MP3s and for each corpus upscale chain, and check which case `build_corpus.py` produces.
- **Fallback for coincident grids.** In the MP3 container, PyAV gives exact float output, so the last encode's integers can be recovered on the container's own grid. YSH's ±1 count, or Bianchi's calibrated histogram, can then run on them. That is a second prototype. It is also the only route to the **Band-Limited Master** CBR false hits (Mertens, Victoria, Iotunn), and none of the published accuracy covers BR2 = 256/320.

### Other risks to watch in ticket 04

- **Noise-shaped dither** raises the HF noise floor. `trueflac` lists it as a known limit: noise-shaped dither "can hide AAC", with Apple AAC caught in 11 of 22 such cases. If any corpus fake used shaped rather than TPDF dither, count from the low and mid bands, where shaped dither adds the least noise.
- **Fades and edits.** Our fast-mode windows have 20 ms fades. Exclude those granules. Gain doesn't move the grid, but it does move the quantiser lattice: `choon` notes "a gain after decoding moves every step off the whole powers". That only matters for the lattice follow-up.
- **Short blocks and joint stereo.** Short blocks are not analysed by `choon` or `trueflac`; transients will just not count. LAME switches between M/S and L/R per frame, so take the per-granule min.
- **Tuning leakage.** `choon`'s zero-false-positive figure is on the files its thresholds were tuned on, and `trueflac`'s bench has 22 clips. Neither is a substitute for our **Tuning Corpus** and **Sealed Set** numbers.

## Sources read first-hand

- Bianchi et al. 2014, full text (open access PDF).
- Kim & Rafii 2018, full text.
- Korycki 2014, full text.
- Seichter et al. 2016, full text.
- Hicsonmez et al. 2013, full text.
- Xiang et al. 2022, full text.
- Koops et al. 2024, arXiv HTML.
- LAME `encoder.h`.
- Source code of `choon` (`src/grid.rs`, `src/grid/mp3.rs`, `src/thresholds.rs`, README), `trueflac` (`src/trueflac/mp3grid.py`, `src/trueflac/grid.py`, README) and `lac-transcoded` (`MP3_detector/main_mp3.m`, `detect_mp3.m`, `init_mp3.m`).

Only abstracts, bibliographic records or secondary descriptions were available for Herre & Schug 2000, Moehrs et al. 2002, Yang/Qu/Huang 2008/2012, Yang/Shi/Huang 2009/2010, Liu/Sung/Qiao 2010, Qiao et al. 2010/2013, Luo et al. 2012/2014, Gärtner et al. 2014, Lacroix et al. 2015, Derrien 2019, Hennequin et al. 2017 and D'Alessandro & Shi 2009. Claims about them above are attributed to whoever described them.
