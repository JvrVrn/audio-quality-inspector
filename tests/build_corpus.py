"""Build a labelled genuine/fake audio corpus for end-to-end checks of the analyzer.

Input:  tests/test_samples/corpus/_sources/  (real FLAC / MP3 tracks copied by hand; never committed)
Output: tests/test_samples/corpus/<category>/...  plus  corpus/manifest.json  with the expected
        verdict for every generated file.

Every derived file is a 50 s excerpt (from 30 % into the source) so fast mode still uses its
three-window sampling (>45 s) while keeping the corpus small. All encoding goes through PyAV
(LAME for MP3, libFLAC-compatible FFmpeg FLAC, FFmpeg native AAC, PCM for WAV).

Expected labels:
  genuine       -> must be GENUINE
  fake          -> must be FAKE (SUSPICIOUS is reported as a partial miss)
  not_fake      -> GENUINE or SUSPICIOUS accepted (honest but band-limited / undecidable material)
  inconclusive  -> must be SUSPICIOUS (e.g. digital silence)
  unverified    -> real-world file whose provenance we cannot prove; verdict only reported

Usage: .venv\\Scripts\\python.exe tests\\build_corpus.py [--force] [--root DIR] [--sources DIR]
                                                     [--no-synthetic] [--short] [--formats]
  --root DIR       corpus folder (default tests/test_samples/corpus, the regression baseline)
  --sources DIR    source tracks (default <root>/_sources)
  --no-synthetic   skip the synthetic edge cases (they don't depend on the sources)
  --short          also write 5-15 s excerpts to short/ (below the hole measurement's cell minimum)
  --formats        also write AAC 256 / Opus 96+160 -> FLAC, MP3 128 / V2 -> V0, genuine AAC 256 and
                   ALAC .m4a, and use library .m4a sources (realm4a_*). Off by default so existing
                   corpora don't change.

Sources above 48 kHz (which MP3 can't carry) feed the lossy chains through a 44.1 kHz resample,
the way a real encoder front end would; their genuine files keep the native rate, and they also
get a genuine 44.1 kHz down-conversion and a fake "hi-res" (MP3 320 upsampled back to the
native rate).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import av
import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parent / "test_samples" / "corpus"
SOURCES = ROOT / "_sources"
EXCERPT_S = 50.0
FORCE = False
SHORT = False
FORMATS = False
# MPEG-1 layer III tops out at 48 kHz.
LOSSY_MAX_SR = 48000

manifest: list[dict] = []


# --------------------------------------------------------------------------- I/O helpers
def load(path: Path) -> tuple[np.ndarray, int]:
    """Decode any file to float32 (channels, n) at its native rate."""
    with av.open(str(path)) as c:
        st = c.streams.audio[0]
        sr = st.rate
        layout = "mono" if st.channels == 1 else "stereo"
        rs = av.AudioResampler(format="fltp", layout=layout, rate=sr)
        chunks = []
        for fr in c.decode(st):
            for r in rs.resample(fr):
                chunks.append(r.to_ndarray())
        for r in rs.resample(None):
            chunks.append(r.to_ndarray())
    return np.concatenate(chunks, axis=1).astype(np.float32), sr


def excerpt(x: np.ndarray, sr: int, start_frac: float = 0.30, seconds: float = EXCERPT_S) -> np.ndarray:
    n = x.shape[1]
    want = int(seconds * sr)
    if n <= want:
        return x
    start = min(int(n * start_frac), n - want)
    return x[:, start:start + want]


def resample(x: np.ndarray, sr: int, new_sr: int) -> np.ndarray:
    """Float (channels, n) -> new_sr with FFmpeg's resampler (swr defaults)."""
    layout = _layout(x)
    rs = av.AudioResampler(format="fltp", layout=layout, rate=new_sr)
    out = []
    step = 8192
    for i in range(0, x.shape[1], step):
        fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, i:i + step]), format="fltp", layout=layout)
        fr.sample_rate = sr
        for r in rs.resample(fr):
            out.append(r.to_ndarray())
    for r in rs.resample(None):
        out.append(r.to_ndarray())
    return np.concatenate(out, axis=1).astype(np.float32)


def _layout(x: np.ndarray) -> str:
    return "mono" if x.shape[0] == 1 else "stereo"


def _quantize(x: np.ndarray, bits: int) -> np.ndarray:
    """Float -> interleaved int with TPDF dither (what a real mastering chain does)."""
    scale = float(2 ** (bits - 1) - 1)
    lsb = 1.0 / scale
    rng = np.random.default_rng(1234)
    # Digital silence stays bit-exact zero (no dither), like a real silent track.
    d = (rng.random(x.shape) - rng.random(x.shape)) * lsb if np.any(x) else 0.0
    y = np.clip(x + d, -1.0, 1.0) * scale
    y = np.round(y).astype(np.int32)
    if bits == 24:
        y = y << 8  # left-justify in s32
    return y


def write_pcm(path: Path, x: np.ndarray, sr: int, codec: str, bits: int = 16) -> None:
    """codec: 'flac' | 'pcm_s16le' | 'pcm_s24le' | 'alac' (planar, in .m4a). bits 16 or 24."""
    planar = codec == "alac"
    fmt = ("s16" if bits == 16 else "s32") + ("p" if planar else "")
    q = _quantize(x, bits)
    q = q.astype(np.int16) if bits == 16 else q.astype(np.int32)
    with av.open(str(path), "w") as c:
        st = c.add_stream(codec, rate=sr, layout=_layout(x))
        st.codec_context.format = fmt
        if bits == 24 and hasattr(st.codec_context, "bits_per_raw_sample"):
            # PyAV >= 18 dropped this attribute; FFmpeg's FLAC encoder then defaults s32 input to
            # 24 bits, and pcm_s24le is 24-bit by definition, so the output is the same.
            st.codec_context.bits_per_raw_sample = 24  # type: ignore[attr-defined]
        step = 4096
        for i in range(0, q.shape[1], step):
            blk = q[:, i:i + step]
            data = blk if planar else blk.T.reshape(1, -1)
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(data), format=fmt, layout=_layout(x))
            fr.sample_rate = sr
            for p in st.encode(fr):
                c.mux(p)
        for p in st.encode(None):
            c.mux(p)


def write_lossy(path: Path, x: np.ndarray, sr: int, codec: str, kbps: int | None = None, vbr_q: int | None = None) -> None:
    """codec: 'libmp3lame' | 'aac' | 'libopus' (48 kHz only, VBR at the kbps target).
    kbps for CBR/ABR, vbr_q (0..9) for LAME VBR -V n."""
    frame = {"libmp3lame": 1152, "aac": 1024, "libopus": 960}[codec]
    # libopus takes only interleaved samples; LAME and FFmpeg's AAC take planar float.
    packed = codec == "libopus"
    fmt = "flt" if packed else "fltp"
    with av.open(str(path), "w") as c:
        st = c.add_stream(codec, rate=sr, layout=_layout(x))
        cc = st.codec_context
        if vbr_q is not None:
            cc.qscale = True
            cc.options = {"global_quality": str(vbr_q * 118)}  # FF_QP2LAMBDA
        else:
            cc.bit_rate = kbps * 1000
        n = x.shape[1]
        pad = (-n) % frame
        xp = np.pad(x, ((0, 0), (0, pad)))
        for i in range(0, xp.shape[1], frame):
            blk = xp[:, i:i + frame]
            data = blk.T.reshape(1, -1) if packed else blk
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(data), format=fmt, layout=_layout(x))
            fr.sample_rate = sr
            for p in st.encode(fr):
                c.mux(p)
        for p in st.encode(None):
            c.mux(p)


# --------------------------------------------------------------------------- bookkeeping
def emit(rel: str, expected: str, origin: str, chain: str, writer, *args, **kw) -> Path:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if FORCE or not path.exists():
        writer(path, *args, **kw)
    manifest.append(dict(file=rel.replace("\\", "/"), expected=expected, origin=origin, chain=chain))
    return path


def _source_rel(src: Path) -> str:
    """Manifest path of a source track: relative to ROOT when it lives inside it, else absolute."""
    try:
        return src.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return src.resolve().as_posix()


def lossy_roundtrip(tmp_name: str, x: np.ndarray, sr: int, codec: str, **kw) -> np.ndarray:
    """Encode to lossy in _tmp and decode back (the 'dirty' signal a faker starts from)."""
    tmp = ROOT / "_tmp" / tmp_name
    tmp.parent.mkdir(parents=True, exist_ok=True)
    if FORCE or not tmp.exists():
        write_lossy(tmp, x, sr, codec, **kw)
    y, _ = load(tmp)
    return y[:, : x.shape[1]] if y.shape[1] >= x.shape[1] else y


# --------------------------------------------------------------------------- real FLAC sources
def from_lossless_source(src: Path) -> None:
    tag = src.stem.replace("flac_", "")
    full, native_sr = load(src)
    xn = excerpt(full, native_sr)
    o = src.name
    hires = native_sr > 44100

    # genuine lossless
    emit(f"genuine_lossless/{tag}.flac", "genuine", o, "flac excerpt (16-bit)", write_pcm, xn, native_sr, "flac", 16)
    emit(f"genuine_lossless/{tag}.wav", "genuine", o, "wav 16-bit", write_pcm, xn, native_sr, "pcm_s16le", 16)
    if hires:
        emit(f"genuine_lossless/{tag}_24bit.wav", "genuine", o, "wav 24-bit", write_pcm, xn, native_sr, "pcm_s24le", 24)
        # a genuine master down-converted to CD rate (swr's default filter)
        x44 = resample(xn, native_sr, 44100)
        emit(f"genuine_lossless/{tag}_sr44k.flac", "genuine", o, f"{native_sr} -> 44.1 kHz resample, flac 16",
             write_pcm, x44, 44100, "flac", 16)

    # MP3 can't carry > 48 kHz: such sources go through a 44.1 kHz resample for the lossy chains.
    if native_sr > LOSSY_MAX_SR:
        x, sr = resample(xn, native_sr, 44100), 44100
    else:
        x, sr = xn, native_sr

    # genuine MP3 straight from lossless
    for k in (128, 192, 256, 320):
        emit(f"genuine_mp3/{tag}_cbr{k}.mp3", "genuine", o, f"lossless -> mp3 CBR {k}", write_lossy, x, sr, "libmp3lame", kbps=k)
    for q in (0, 2):
        emit(f"genuine_mp3/{tag}_V{q}.mp3", "genuine", o, f"lossless -> mp3 VBR V{q}", write_lossy, x, sr, "libmp3lame", vbr_q=q)

    # lossy intermediates
    d = {k: lossy_roundtrip(f"{tag}_{k}.mp3", x, sr, "libmp3lame", kbps=k) for k in (96, 128, 160, 192, 256, 320)}
    d["V0"] = lossy_roundtrip(f"{tag}_V0.mp3", x, sr, "libmp3lame", vbr_q=0)
    d["V2"] = lossy_roundtrip(f"{tag}_V2.mp3", x, sr, "libmp3lame", vbr_q=2)
    d["aac128"] = lossy_roundtrip(f"{tag}_aac128.m4a", x, sr, "aac", kbps=128)

    # fake lossless
    emit(f"fake_lossless/{tag}_from128.flac", "fake", o, "mp3 128 -> flac", write_pcm, d[128], sr, "flac", 16)
    emit(f"fake_lossless/{tag}_from192.flac", "fake", o, "mp3 192 -> flac", write_pcm, d[192], sr, "flac", 16)
    emit(f"fake_lossless/{tag}_from256.wav", "fake", o, "mp3 256 -> wav", write_pcm, d[256], sr, "pcm_s16le", 16)
    emit(f"fake_lossless/{tag}_from320.flac", "fake", o, "mp3 320 -> flac", write_pcm, d[320], sr, "flac", 16)
    emit(f"fake_lossless/{tag}_from320.wav", "fake", o, "mp3 320 -> wav", write_pcm, d[320], sr, "pcm_s16le", 16)
    emit(f"fake_lossless/{tag}_fromV0.flac", "fake", o, "mp3 V0 -> flac", write_pcm, d["V0"], sr, "flac", 16)
    emit(f"fake_lossless/{tag}_fromV2_24bit.wav", "fake", o, "mp3 V2 -> wav 24-bit", write_pcm, d["V2"], sr, "pcm_s24le", 24)
    emit(f"fake_lossless/{tag}_fromaac128.flac", "fake", o, "aac 128 -> flac", write_pcm, d["aac128"], sr, "flac", 16)
    if native_sr > sr:
        # fake "hi-res": a 320k MP3 upsampled back to the source's rate
        up = resample(d[320], sr, native_sr)
        emit(f"fake_lossless/{tag}_from320_up{native_sr // 1000}k_24bit.flac", "fake", o,
             f"mp3 320 -> {native_sr} Hz -> flac 24-bit", write_pcm, up, native_sr, "flac", 24)

    if SHORT:
        # 5-15 s files: the hole measurement is off below HOLE_MIN_CELLS, so these exercise the
        # cutoff-only paths. Taken from 45 % into the track, a different spot than the 50 s excerpt.
        def cut(seconds: float) -> np.ndarray:
            y = excerpt(full, native_sr, 0.45, seconds)
            return y if native_sr == sr else resample(y, native_sr, sr)

        s8, s12, s10, s6 = cut(8.0), cut(12.0), cut(10.0), cut(6.0)
        emit(f"short/{tag}_8s.flac", "genuine", o, "8 s flac", write_pcm, s8, sr, "flac", 16)
        emit(f"short/{tag}_12s.wav", "genuine", o, "12 s wav", write_pcm, s12, sr, "pcm_s16le", 16)
        y = lossy_roundtrip(f"{tag}_short10_320.mp3", s10, sr, "libmp3lame", kbps=320)
        emit(f"short/{tag}_10s_from320.flac", "fake", o, "10 s mp3 320 -> flac", write_pcm, y, sr, "flac", 16)
        y = lossy_roundtrip(f"{tag}_short12_V0.mp3", s12, sr, "libmp3lame", vbr_q=0)
        emit(f"short/{tag}_12s_fromV0.flac", "fake", o, "12 s mp3 V0 -> flac", write_pcm, y, sr, "flac", 16)
        y = lossy_roundtrip(f"{tag}_short6_128.mp3", s6, sr, "libmp3lame", kbps=128)
        emit(f"short/{tag}_6s_from128.flac", "fake", o, "6 s mp3 128 -> flac", write_pcm, y, sr, "flac", 16)
        emit(f"short/{tag}_10s_cbr320.mp3", "genuine", o, "10 s lossless -> mp3 CBR 320", write_lossy, s10, sr, "libmp3lame", kbps=320)
        y = lossy_roundtrip(f"{tag}_short12_128.mp3", s12, sr, "libmp3lame", kbps=128)
        emit(f"short/{tag}_12s_128to320.mp3", "fake", o, "12 s mp3 128 -> mp3 320", write_lossy, y, sr, "libmp3lame", kbps=320)

    # fake (upscaled) MP3
    emit(f"fake_mp3/{tag}_128to320.mp3", "fake", o, "mp3 128 -> mp3 320", write_lossy, d[128], sr, "libmp3lame", kbps=320)
    emit(f"fake_mp3/{tag}_160to320.mp3", "fake", o, "mp3 160 -> mp3 320", write_lossy, d[160], sr, "libmp3lame", kbps=320)
    emit(f"fake_mp3/{tag}_192to320.mp3", "fake", o, "mp3 192 -> mp3 320", write_lossy, d[192], sr, "libmp3lame", kbps=320)
    emit(f"fake_mp3/{tag}_V2to320.mp3", "fake", o, "mp3 V2 -> mp3 320", write_lossy, d["V2"], sr, "libmp3lame", kbps=320)
    emit(f"fake_mp3/{tag}_128to256.mp3", "fake", o, "mp3 128 -> mp3 256", write_lossy, d[128], sr, "libmp3lame", kbps=256)
    emit(f"fake_mp3/{tag}_96to192.mp3", "fake", o, "mp3 96 -> mp3 192", write_lossy, d[96], sr, "libmp3lame", kbps=192)

    if FORMATS:
        format_chains(tag, o, xn, native_sr, x, sr, d)


def format_chains(tag: str, o: str, xn: np.ndarray, native_sr: int, x: np.ndarray, sr: int, d: dict) -> None:
    """--formats: codecs and re-encodes the baseline chains don't cover (AAC 256, Opus, VBR targets,
    genuine M4A). aac 128 -> flac is already a baseline chain."""
    a256 = lossy_roundtrip(f"{tag}_aac256.m4a", x, sr, "aac", kbps=256)
    emit(f"fake_lossless/{tag}_fromaac256.flac", "fake", o, "aac 256 -> flac", write_pcm, a256, sr, "flac", 16)

    # Opus only runs at 48 kHz and decodes to 48 kHz, so a plain decode-and-save gives a 48 kHz FLAC.
    x48 = x if sr == 48000 else resample(x, sr, 48000)
    o96 = lossy_roundtrip(f"{tag}_opus96.opus", x48, 48000, "libopus", kbps=96)
    o160 = lossy_roundtrip(f"{tag}_opus160.opus", x48, 48000, "libopus", kbps=160)
    emit(f"fake_lossless/{tag}_fromopus96.flac", "fake", o, "opus 96 -> flac 48 kHz", write_pcm, o96, 48000, "flac", 16)
    emit(f"fake_lossless/{tag}_fromopus160.flac", "fake", o, "opus 160 -> flac 48 kHz", write_pcm, o160, 48000, "flac", 16)
    if sr != 48000:
        back = resample(o160, 48000, sr)
        emit(f"fake_lossless/{tag}_fromopus160_{sr // 1000}k.wav", "fake", o, f"opus 160 -> {sr} Hz -> wav",
             write_pcm, back, sr, "pcm_s16le", 16)

    # VBR targets: a V0 file that came from a worse MP3
    emit(f"fake_mp3/{tag}_128toV0.mp3", "fake", o, "mp3 128 -> mp3 VBR V0", write_lossy, d[128], sr, "libmp3lame", vbr_q=0)
    emit(f"fake_mp3/{tag}_V2toV0.mp3", "fake", o, "mp3 V2 -> mp3 VBR V0", write_lossy, d["V2"], sr, "libmp3lame", vbr_q=0)

    # genuine M4A from the same source: AAC 256 (lossy, honest) and ALAC (lossless, native rate)
    emit(f"genuine_m4a/{tag}_aac256.m4a", "genuine", o, "lossless -> aac 256 m4a", write_lossy, x, sr, "aac", kbps=256)
    emit(f"genuine_m4a/{tag}_alac.m4a", "genuine", o, "alac m4a (16-bit)", write_pcm, xn, native_sr, "alac", 16)


# --------------------------------------------------------------------------- real M4A sources
def from_m4a_source(src: Path) -> None:
    """A library AAC file (iTunes, Nero, ...): the original as-is, plus the real-encoder AAC -> FLAC fake."""
    from mutagen.mp4 import MP4

    tag = src.stem.replace("m4a_", "")
    info = MP4(str(src)).info
    o = src.name
    if "alac" in (info.codec or "").lower():
        manifest.append(dict(file=_source_rel(src), expected="unverified", origin=o, chain="library alac m4a"))
        return
    kbps = info.bitrate // 1000
    full, sr = load(src)
    x = excerpt(full, sr)
    manifest.append(dict(file=_source_rel(src), expected="unverified", origin=o, chain=f"library aac ~{kbps} kbps"))
    emit(f"fake_lossless/realm4a_{tag}.flac", "fake", o, f"library aac ~{kbps} -> flac", write_pcm, x, sr, "flac", 16)


# --------------------------------------------------------------------------- real MP3 sources
def from_mp3_source(src: Path) -> None:
    from mutagen.mp3 import MP3

    tag = src.stem.replace("mp3_", "")
    kbps = MP3(str(src)).info.bitrate // 1000
    full, sr = load(src)
    x = excerpt(full, sr)
    o = src.name
    # the original as-is (cannot prove it was encoded from lossless)
    manifest.append(dict(file=_source_rel(src), expected="unverified", origin=o, chain=f"library mp3 ~{kbps} kbps"))
    emit(f"fake_lossless/realmp3_{tag}.flac", "fake", o, f"library mp3 ~{kbps} -> flac", write_pcm, x, sr, "flac", 16)
    emit(f"fake_lossless/realmp3_{tag}.wav", "fake", o, f"library mp3 ~{kbps} -> wav", write_pcm, x, sr, "pcm_s16le", 16)
    if kbps < 300:
        emit(f"fake_mp3/realmp3_{tag}_to320.mp3", "fake", o, f"library mp3 ~{kbps} -> mp3 320", write_lossy, x, sr, "libmp3lame", kbps=320)
    if kbps < 200:
        emit(f"fake_mp3/realmp3_{tag}_to256.mp3", "fake", o, f"library mp3 ~{kbps} -> mp3 256", write_lossy, x, sr, "libmp3lame", kbps=256)
    if kbps <= 130:
        # double transcode: 128 -> 320 -> FLAC
        y = lossy_roundtrip(f"realmp3_{tag}_to320.mp3", x, sr, "libmp3lame", kbps=320)
        emit(f"fake_lossless/realmp3_{tag}_via320.flac", "fake", o, f"library mp3 ~{kbps} -> mp3 320 -> flac", write_pcm, y, sr, "flac", 16)


# --------------------------------------------------------------------------- synthetic edge cases
def synth_music(sr: int, seconds: float, seed: int = 0, channels: int = 2) -> np.ndarray:
    """Music-like signal: harmonic notes + hi-hat style noise bursts + air, full band to Nyquist."""
    rng = np.random.default_rng(seed)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    out = np.zeros(n)
    beat = int(sr * 0.25)
    for start in range(0, n, beat * 2):
        f0 = rng.choice([110, 147, 165, 196, 220, 262, 330])
        seg = slice(start, min(n, start + beat * 4))
        tt = t[seg] - t[start]
        env = np.exp(-tt * 2.5)
        note = sum((0.5 / h) * np.sin(2 * np.pi * f0 * h * tt + rng.random() * 6) for h in range(1, 40) if f0 * h < sr / 2)
        out[seg] += 0.3 * env * note
    hats = rng.standard_normal(n)
    hats = signal.sosfilt(signal.butter(4, 6000, "highpass", fs=sr, output="sos"), hats)
    gate = np.zeros(n)
    for s in range(0, n, beat):
        gate[s:s + int(sr * 0.06)] = np.exp(-np.arange(min(int(sr * 0.06), n - s)) / (sr * 0.015))
    out += 0.25 * hats * gate
    pink = signal.lfilter([0.049922, -0.095993, 0.050613, -0.004408], [1, -2.494956, 2.017265, -0.522189], rng.standard_normal(n))
    out += 0.02 * pink / (np.std(pink) + 1e-9)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.8
    if channels == 1:
        return out[None, :].astype(np.float32)
    # No inter-channel delay: a delayed copy comb-filters the mono downmix the analyzer uses.
    right = out * 0.95 + 0.01 * rng.standard_normal(n)
    return np.stack([out, right]).astype(np.float32)


def synthetic_cases() -> None:
    o = "synthetic"
    sr = 44100
    m = synth_music(sr, EXCERPT_S, seed=1)
    emit("synthetic/full_band_music.wav", "genuine", o, "synthetic full band wav 16", write_pcm, m, sr, "pcm_s16le", 16)
    m48 = synth_music(48000, EXCERPT_S, seed=2)
    emit("synthetic/full_band_48k_24bit.wav", "genuine", o, "synthetic 48k wav 24", write_pcm, m48, 48000, "pcm_s24le", 24)
    emit("synthetic/full_band_48k.flac", "genuine", o, "synthetic 48k flac 16", write_pcm, m48, 48000, "flac", 16)

    mono = synth_music(sr, EXCERPT_S, seed=3, channels=1)
    emit("synthetic/mono_genuine.wav", "genuine", o, "synthetic mono wav", write_pcm, mono, sr, "pcm_s16le", 16)
    mono128 = lossy_roundtrip("syn_mono128.mp3", mono, sr, "libmp3lame", kbps=128)
    emit("synthetic/mono_from128.wav", "fake", o, "mono mp3 128 -> wav", write_pcm, mono128, sr, "pcm_s16le", 16)

    silence = np.zeros((2, int(sr * 20)), np.float32)
    emit("synthetic/digital_silence.wav", "inconclusive", o, "all zeros", write_pcm, silence, sr, "pcm_s16le", 16)

    quiet = m * 10 ** (-48 / 20)
    emit("synthetic/very_quiet_-48dB.wav", "not_fake", o, "full band at -48 dB, dithered", write_pcm, quiet, sr, "pcm_s16le", 16)

    t = np.arange(int(sr * EXCERPT_S)) / sr
    sines = sum(0.2 / h * np.sin(2 * np.pi * 440 * h * t) for h in range(1, 9))
    sines = np.stack([sines, sines]).astype(np.float32) * 0.7
    emit("synthetic/sine_harmonics_only.wav", "not_fake", o, "440 Hz + 8 harmonics (no HF content)", write_pcm, sines, sr, "pcm_s16le", 16)

    warm = signal.sosfilt(signal.butter(2, 9000, "lowpass", fs=sr, output="sos"), m, axis=1).astype(np.float32)
    emit("synthetic/warm_rolloff_9k.wav", "not_fake", o, "gentle 2nd-order 9 kHz rolloff (analog-like)", write_pcm, warm, sr, "pcm_s16le", 16)

    short = synth_music(sr, 4.0, seed=4)
    emit("synthetic/short_4s_genuine.wav", "genuine", o, "4 s full band", write_pcm, short, sr, "pcm_s16le", 16)
    short128 = lossy_roundtrip("syn_short128.mp3", short, sr, "libmp3lame", kbps=128)
    emit("synthetic/short_4s_from128.flac", "fake", o, "4 s mp3 128 -> flac", write_pcm, short128, sr, "flac", 16)

    intro = np.concatenate([m[:, : sr * 20] * 10 ** (-70 / 20), synth_music(sr, 40.0, seed=5)], axis=1)
    intro128 = lossy_roundtrip("syn_intro128.mp3", intro, sr, "libmp3lame", kbps=128)
    emit("synthetic/quiet_intro_from128.flac", "fake", o, "20 s near-silent intro, mp3 128 -> flac", write_pcm, intro128, sr, "flac", 16)

    loud = np.clip(m * 4.0, -0.99, 0.99).astype(np.float32)  # heavily clipped modern master
    emit("synthetic/clipped_genuine.wav", "genuine", o, "hard-clipped full band", write_pcm, loud, sr, "pcm_s16le", 16)
    loud320 = lossy_roundtrip("syn_loud320.mp3", loud, sr, "libmp3lame", kbps=320)
    emit("synthetic/clipped_from320.flac", "fake", o, "hard-clipped, mp3 320 -> flac", write_pcm, loud320, sr, "flac", 16)

    syn64 = lossy_roundtrip("syn_64.mp3", m, sr, "libmp3lame", kbps=64)
    emit("synthetic/from64.wav", "fake", o, "mp3 64 -> wav", write_pcm, syn64, sr, "pcm_s16le", 16)
    syn48_192 = lossy_roundtrip("syn48_192.mp3", m48, 48000, "libmp3lame", kbps=192)
    emit("synthetic/48k_from192.flac", "fake", o, "48 kHz mp3 192 -> flac", write_pcm, syn48_192, 48000, "flac", 16)
    syn320 = lossy_roundtrip("syn_320.mp3", m, sr, "libmp3lame", kbps=320)
    emit("synthetic/from320_24bit.wav", "fake", o, "mp3 320 -> wav 24-bit", write_pcm, syn320, sr, "pcm_s24le", 24)
    syn128 = lossy_roundtrip("syn_128.mp3", m, sr, "libmp3lame", kbps=128)
    emit("synthetic/128to320.mp3", "fake", o, "mp3 128 -> mp3 320", write_lossy, syn128, sr, "libmp3lame", kbps=320)
    emit("synthetic/genuine_cbr320.mp3", "genuine", o, "wav -> mp3 320", write_lossy, m, sr, "libmp3lame", kbps=320)
    emit("synthetic/genuine_cbr128.mp3", "genuine", o, "wav -> mp3 128", write_lossy, m, sr, "libmp3lame", kbps=128)


def main() -> None:
    global ROOT, SOURCES, FORCE, SHORT, FORMATS
    ap = argparse.ArgumentParser(description="Build a labelled analyzer corpus.")
    ap.add_argument("--root", type=Path, default=ROOT, help="corpus folder (default: the baseline corpus)")
    ap.add_argument("--sources", type=Path, default=None, help="source tracks (default: <root>/_sources)")
    ap.add_argument("--force", action="store_true", help="rewrite files that already exist")
    ap.add_argument("--no-synthetic", action="store_true", help="skip the synthetic edge cases")
    ap.add_argument("--short", action="store_true", help="also write 5-15 s excerpts to short/")
    ap.add_argument("--formats", action="store_true",
                    help="also write the AAC 256 / Opus / VBR-target / genuine M4A chains and use .m4a sources")
    args = ap.parse_args()
    ROOT = args.root.resolve()
    SOURCES = (args.sources or ROOT / "_sources").resolve()
    FORCE, SHORT, FORMATS = args.force, args.short, args.formats
    if not SOURCES.exists():
        sys.exit(f"Put source tracks in {SOURCES} first.")
    srcs = sorted(SOURCES.iterdir())
    for s in srcs:
        if s.suffix.lower() == ".flac":
            print("lossless source:", s.name, flush=True)
            from_lossless_source(s)
    for s in srcs:
        if s.suffix.lower() == ".mp3":
            print("mp3 source:", s.name, flush=True)
            from_mp3_source(s)
    if FORMATS:
        for s in srcs:
            if s.suffix.lower() == ".m4a":
                print("m4a source:", s.name, flush=True)
                from_m4a_source(s)
    for s in srcs:
        if s.suffix.lower() == ".flac":
            manifest.append(dict(file=_source_rel(s), expected="unverified", origin=s.name, chain="library flac (full track)"))
    if not args.no_synthetic:
        print("synthetic cases", flush=True)
        synthetic_cases()
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{len(manifest)} entries -> {ROOT / 'manifest.json'}")


if __name__ == "__main__":
    main()
