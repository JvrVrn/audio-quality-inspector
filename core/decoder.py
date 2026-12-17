import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
import numpy as np
import av

logger = logging.getLogger(__name__)

# Tracks shorter than this give the MP3-grid scan one stereo window over the whole decoded span.
STEREO_SHORT_TRACK_SECONDS = 45.0
STEREO_WINDOW_SECONDS = 10.0
DEEP_STEREO_WINDOWS = 8
# Where fast mode's windows start, as fractions of the track; each is 1/3 of sample_window_seconds.
FAST_WINDOW_FRACTIONS = (0.20, 0.50, 0.75)


@dataclass
class StereoWindow:
    """Unfaded stereo samples for the MP3-grid scan. `start` is the absolute index of
    samples[:, 0] in the track, so windows can be lined up on the codec's granule grid."""
    start: int
    samples: np.ndarray  # (2, n) float32; a mono source has L = R


class _StereoCollector:
    """Keeps the stereo version of the decoded frames that overlap the wanted spans
    ([start, end) in absolute samples), alongside the decoder's mono path."""

    def __init__(self, stream, sample_rate: int, spans: Sequence[Tuple[int, int]]):
        channels = getattr(stream, "channels", None) or getattr(stream.codec_context, "channels", 2) or 2
        self.mono = channels == 1
        self.sample_rate = sample_rate
        self.resampler = av.AudioResampler(format="fltp", layout="mono" if self.mono else "stereo", rate=sample_rate)
        self.spans = [(int(a), int(b)) for a, b in spans if b > a]
        self.parts: List[List[Tuple[int, np.ndarray]]] = [[] for _ in self.spans]

    def wants(self, pos: int, n: int) -> bool:
        return any(pos < b and pos + n > a for a, b in self.spans)

    def add(self, frame, pos: int) -> None:
        for rf in self.resampler.resample(frame):
            arr = rf.to_ndarray().astype(np.float32, copy=False)
            if self.mono:
                arr = np.vstack([arr[:1], arr[:1]])
            n = arr.shape[1]
            for i, (a, b) in enumerate(self.spans):
                lo, hi = max(a, pos), min(b, pos + n)
                if hi > lo:
                    self.parts[i].append((lo, arr[:, lo - pos:hi - pos]))
            pos += n

    def windows(self) -> List[StereoWindow]:
        out = []
        for parts in self.parts:
            if not parts:
                continue
            start = parts[0][0]
            data = np.concatenate([p for _, p in parts], axis=1)
            out.append(StereoWindow(start=start, samples=np.ascontiguousarray(data)))
        return out


def _frame_position(frame, stream, sample_rate: int) -> Optional[int]:
    if frame.pts is None or stream.time_base is None:
        return None
    return int(round(float(frame.pts * stream.time_base) * sample_rate))


def _stereo_spans(mode: str, total_duration: float, sample_rate: int,
                  first: int = 0, count: Optional[int] = None) -> List[Tuple[int, int]]:
    """Where the grid scan looks in a sequentially decoded track: the decoded span itself for
    fast mode and short tracks, otherwise DEEP_STEREO_WINDOWS 10 s windows spread across it."""
    if mode == "fast" or total_duration < STEREO_SHORT_TRACK_SECONDS:
        end = first + count if count is not None else first + int(STEREO_SHORT_TRACK_SECONDS * sample_rate)
        return [(first, end)]
    win = int(STEREO_WINDOW_SECONDS * sample_rate)
    n = int(total_duration * sample_rate)
    spans = []
    for f in np.linspace(0.05, 0.95, DEEP_STEREO_WINDOWS):
        a = int(max(0, min(n - win, f * n - win / 2)))
        spans.append((a, a + win))
    return spans


def _decode_sequential(
    container,
    stream,
    sample_rate: int,
    mode: str,
    sample_window_seconds: float,
    total_duration: float,
    stereo_out: Optional[list] = None,
) -> np.ndarray:
    """Sequential single-pass decode fallback (used for short tracks or unseekable streams)."""
    resampler = av.AudioResampler(format="flt", layout="mono", rate=sample_rate)

    skip_samples = 0
    target_samples = None
    if mode == "fast" and total_duration > (sample_window_seconds + 12.0):
        skip_seconds = min(25.0, total_duration * 0.20) if total_duration > 70.0 else min(10.0, total_duration * 0.10)
        skip_samples = int(skip_seconds * sample_rate)
        target_samples = int(sample_window_seconds * sample_rate)
    elif mode == "fast":
        target_samples = int(sample_window_seconds * sample_rate)

    collected_chunks = []
    skipped_samples = 0
    collected_samples = 0

    stereo = None
    if stereo_out is not None:
        stereo = _StereoCollector(
            stream, sample_rate,
            _stereo_spans(mode, total_duration, sample_rate, first=skip_samples, count=target_samples),
        )
    position: Optional[int] = None  # absolute sample index of the next decoded frame

    for frame in container.decode(stream):
        if stereo is not None:
            if position is None:
                position = _frame_position(frame, stream, sample_rate) or 0
            if stereo.wants(position, frame.samples):
                stereo.add(frame, position)
            position += frame.samples
        resampled_frames = resampler.resample(frame)
        if not resampled_frames:
            continue
        for rf in resampled_frames:
            arr = rf.to_ndarray()
            chunk = arr[0] if arr.ndim == 2 else arr.ravel()
            chunk_len = len(chunk)

            if skipped_samples < skip_samples:
                needed_to_skip = skip_samples - skipped_samples
                if chunk_len <= needed_to_skip:
                    skipped_samples += chunk_len
                    continue
                chunk = chunk[needed_to_skip:]
                chunk_len = len(chunk)
                skipped_samples = skip_samples

            collected_chunks.append(chunk)
            collected_samples += chunk_len
            if target_samples is not None and collected_samples >= target_samples:
                break
        if target_samples is not None and collected_samples >= target_samples:
            break

    flushed = resampler.resample(None)
    if flushed:
        for rf in flushed:
            arr = rf.to_ndarray()
            chunk = arr[0] if arr.ndim == 2 else arr.ravel()
            collected_chunks.append(chunk)

    if stereo is not None:
        stereo_out.extend(stereo.windows())

    if not collected_chunks:
        return np.array([], dtype=np.float32)

    samples = np.concatenate(collected_chunks, axis=0)
    if target_samples is not None and len(samples) > target_samples:
        samples = samples[:target_samples]
    return samples.astype(np.float32)


def _decode_multi_window(
    container,
    stream,
    sample_rate: int,
    sample_window_seconds: float,
    total_duration: float,
    stereo_out: Optional[list] = None,
    fractions: Sequence[float] = FAST_WINDOW_FRACTIONS,
) -> Optional[np.ndarray]:
    """
    Samples windows across the track (by default 20%, 50%, 75%) in fast mode so long quiet intros
    cannot hide high-frequency cutoffs later in the track. Every window lasts a third of
    sample_window_seconds, however many there are. Returns None if seeking fails.
    """
    window_sec = sample_window_seconds / len(FAST_WINDOW_FRACTIONS)
    target_per_window = int(window_sec * sample_rate)
    fade_len = min(int(0.02 * sample_rate), target_per_window // 10)

    window_arrays = []
    stereo_windows: List[StereoWindow] = []
    try:
        for frac in fractions:
            target_sec = max(0.0, min(total_duration - window_sec, total_duration * frac))
            if stream.time_base is not None:
                target_ts = int(target_sec / float(stream.time_base))
                container.seek(target_ts, stream=stream, any_frame=False, backward=True)
            else:
                container.seek(int(target_sec * av.time_base), any_frame=False, backward=True)

            resampler = av.AudioResampler(format="flt", layout="mono", rate=sample_rate)
            chunks = []
            got = 0
            stereo = None
            if stereo_out is not None:
                stereo = _StereoCollector(stream, sample_rate, [(0, 1 << 62)])
            position: Optional[int] = None

            for frame in container.decode(stream):
                if frame.pts is not None and stream.time_base is not None:
                    frame_sec = float(frame.pts * stream.time_base)
                    if frame_sec < target_sec - 0.5:
                        continue
                if stereo is not None:
                    if position is None:
                        position = _frame_position(frame, stream, sample_rate)
                        if position is None:  # no timestamps: the windows can't be lined up
                            position = int(target_sec * sample_rate)
                    stereo.add(frame, position)
                    position += frame.samples
                resampled_frames = resampler.resample(frame)
                if not resampled_frames:
                    continue
                for rf in resampled_frames:
                    arr = rf.to_ndarray()
                    chunk = arr[0] if arr.ndim == 2 else arr.ravel()
                    chunks.append(chunk)
                    got += len(chunk)
                    if got >= target_per_window:
                        break
                if got >= target_per_window:
                    break

            flushed = resampler.resample(None)
            if flushed:
                for rf in flushed:
                    arr = rf.to_ndarray()
                    chunk = arr[0] if arr.ndim == 2 else arr.ravel()
                    chunks.append(chunk)

            if not chunks:
                return None

            if stereo is not None:
                for w in stereo.windows():
                    stereo_windows.append(StereoWindow(w.start, w.samples[:, :target_per_window]))

            win = np.concatenate(chunks, axis=0)[:target_per_window].astype(np.float32)
            if fade_len > 1 and len(win) > 2 * fade_len:
                fade = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
                win[:fade_len] *= fade
                win[-fade_len:] *= fade[::-1]
            window_arrays.append(win)

        if stereo_out is not None:
            stereo_out.extend(stereo_windows)
        return np.concatenate(window_arrays, axis=0)
    except Exception as exc:
        logger.debug(f"Multi-window seek failed, falling back to sequential decode: {exc}")
        return None


def decode_audio(
    file_path: Path,
    mode: str = "fast",
    sample_window_seconds: float = 30.0,
    stereo_out: Optional[list] = None,
    window_fractions: Optional[Sequence[float]] = None,
) -> Tuple[np.ndarray, int, float]:
    """
    Decodes audio into a 1D float32 numpy array (mono) using PyAV.

    In fast mode on longer tracks (>45s), samples 3 distributed windows (20%, 50%, 75%)
    to avoid missing cutoffs after quiet intros, with automatic sequential fallback.

    If `stereo_out` is a list, it is filled with StereoWindow objects for the MP3-grid scan:
    the fast-mode windows unfaded (or the decoded span of a short track), or in deep mode
    DEEP_STEREO_WINDOWS windows of 10 s spread across the track. The mono result is unchanged.

    `window_fractions` replaces fast mode's window starts (an escalated fast scan decodes more
    windows of the same length). A track too short for windows is then decoded whole.
    """
    file_path = Path(file_path)
    container = av.open(str(file_path))

    if not container.streams.audio:
        container.close()
        raise ValueError(f"No audio streams found in {file_path.name}")

    stream = container.streams.audio[0]
    sample_rate = stream.sample_rate or 44100

    total_duration = 0.0
    if stream.duration is not None and stream.time_base is not None:
        total_duration = float(stream.duration * stream.time_base)
    elif container.duration is not None:
        total_duration = float(container.duration / av.time_base)

    samples: Optional[np.ndarray] = None
    try:
        if mode == "fast" and total_duration > (sample_window_seconds + 15.0):
            stereo: Optional[list] = [] if stereo_out is not None else None
            samples = _decode_multi_window(container, stream, sample_rate, sample_window_seconds, total_duration, stereo,
                                           window_fractions or FAST_WINDOW_FRACTIONS)
            if samples is not None and len(samples) >= int(sample_rate * 2.0) and stereo is not None:
                stereo_out.extend(stereo)
            if samples is None or len(samples) < int(sample_rate * 2.0):
                # Reopen cleanly if seek left the stream in an indeterminate state
                container.close()
                container = av.open(str(file_path))
                stream = container.streams.audio[0]
                samples = _decode_sequential(container, stream, sample_rate, mode, sample_window_seconds,
                                             total_duration, stereo_out)
        else:
            whole = mode == "deep" or window_fractions is not None
            samples = _decode_sequential(container, stream, sample_rate, "deep" if whole else mode,
                                         sample_window_seconds, total_duration, stereo_out)
    finally:
        container.close()

    if samples is None or len(samples) == 0:
        raise ValueError(f"Could not decode any audio samples from {file_path.name}")

    if total_duration <= 0.0:
        total_duration = len(samples) / float(sample_rate)

    return samples.astype(np.float32), sample_rate, total_duration
