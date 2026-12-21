# Audio Quality Inspector

Judges whether an audio file is what its container claims to be: real lossless, or a real lossy encode at the stated bitrate, rather than something made from a worse source.

## Verdicts

**Genuine**:
A file whose audio is consistent with its container and stated bitrate.
_Avoid_: Real, clean, OK

**Fake**:
A file whose audio shows positive evidence of a worse source than its container claims, either a **Transcode** or an **Upscale**.
_Avoid_: Bad, false

**Suspicious**:
A verdict for a file whose evidence fits both a **Genuine** and a **Fake** explanation. It is preferred over guessing either way.
_Avoid_: Unknown, maybe

**Inconclusive**:
The **Suspicious** verdict given when there is too little signal to judge at all, such as digital silence.

## What fakes are made of

**Transcode**:
Lossy audio decoded and saved in a lossless container (FLAC, WAV).
_Avoid_: Fake lossless (as a noun), conversion

**Upscale**:
A lossy file re-encoded at a higher bitrate than its source had, such as a 128 kbps MP3 saved as 320 kbps.
_Avoid_: Upconvert, re-encode (which is broader)

**Band-Limited Master**:
A **Genuine** recording whose own mastering or analog-to-digital chain removed the top of the spectrum. It looks like a lossy encoder's **Cliff** but isn't one.
_Avoid_: Bad master

## Evidence

**Cutoff**:
The highest frequency where the music still has meaningful energy.

**Cliff**:
A **Cutoff** where the energy drops steeply over a narrow band, the typical mark of a lossy encoder's low-pass.
_Avoid_: Brickwall (only in code names), lowpass (that's the filter, not what's seen)

**Codec Hole**:
A short time-frequency spot far quieter than its neighbours, left where a lossy encoder spent no bits.

**Measurable Band**:
A frequency band with enough active signal for its **Codec Hole** rate to be trusted.

**Grid**:
The framing of an earlier MP3 or AAC encode, still visible in decoded audio. It repeats every 576 samples for MP3 and every 1024 for AAC. Analysed with that codec's filterbank at the right offset, the coefficients the encoder zeroed come back as near-zeros. A **Codec Hole** is the same zeroing seen through the app's own STFT, blurred because that STFT isn't aligned to the codec's transform.
_Avoid_: Frame offset (that's where the **Grid** sits, not the **Grid** itself)

**Grid Contrast**:
How far the **Grid**'s offset stands out from its neighbouring offsets, as a robust z. It is measured separately for MP3 and for AAC. A file without that codec in its past stays near 0.

**Lattice Hit**:
The share of an MP3's measurable bands whose values sit both on the last encode's quantiser lattice and on a coarser lattice that an earlier MP3 encode left. Only an **Upscale** whose two encodes share the same **Grid** scores high. A genuine encode stays near 0, and so does an **Upscale** cut from an excerpt.
_Avoid_: Double-compression score, requantisation score

**Noise-Floor Step**:
A flat drop in the long-term noise floor above the music, left by a lossy encoder's low-pass when the music itself ends lower.

## Corpora

**Corpus**:
A folder of labelled audio files, each with the verdict it should get, built from source tracks copied from the music library.

**Baseline Corpus**:
The first **Corpus**. Every file that scores ok on it must keep scoring ok.

**Tuning Corpus**:
A **Corpus** that may be looked at while designing and adjusting rules. The **Baseline Corpus** and the held-out corpus are both tuning corpora now.

**Sealed Set**:
A **Corpus** built before a round of changes and scored only once, after the changes are frozen, so the result measures unseen material. Once scored it is seen, like `corpus_final/`: it may be reported but not tuned on, and the next round needs a new **Sealed Set**.
_Avoid_: Test set, validation set (both overloaded)
