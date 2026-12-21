import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, List
import numpy as np
from scipy import ndimage, signal

from core.models import (
    TrackInfo,
    AnalysisResult,
    SpectrogramData,
    VerdictCategory
)
from core.decoder import StereoWindow, decode_audio
from core.aac_grid import AacGridResult, aac_grid_contrast
from core.mp3_grid import GridResult, grid_contrast
from core.mp3_lattice import LatticeResult, lattice_scan

logger = logging.getLogger(__name__)

# Decoded float samples peaking below -100 dBFS are treated as digital silence
SILENCE_PEAK_THRESHOLD = 1e-5


def estimate_bitrate_from_cutoff(cutoff_hz: float, nyquist_hz: float) -> int:
    """Map detected frequency cutoff (Hz) to typical MP3/lossy equivalent bitrate (kbps)."""
    if cutoff_hz >= min(20800, nyquist_hz * 0.95):
        return 320
    elif cutoff_hz >= 19500:
        return 320
    elif cutoff_hz >= 18000:
        return 224
    elif cutoff_hz >= 17000:
        return 192
    elif cutoff_hz >= 16000:
        return 160
    elif cutoff_hz >= 14500:
        return 128
    elif cutoff_hz >= 12000:
        return 96
    else:
        return 64


def _detect_brickwall_in_profile(
    frequencies: np.ndarray,
    smoothed: np.ndarray,
    nyquist: float,
    p_peak: float,
    search_hi_hz: float = 20650.0,
    min_slope_override: Optional[float] = None,
    min_drop_override: Optional[float] = None,
) -> Tuple[Optional[float], float]:
    """
    Scans a smoothed frequency profile (10.5 kHz .. search_hi_hz) for a sharp
    encoder brickwall cliff whose upper shelf remains below the musical passband.
    Returns (brickwall_freq_hz_or_None, cliff_or_max_slope_db_per_khz).
    """
    search_hi = min(nyquist - 500.0, search_hi_hz)
    best_score = 0.0
    cliff_slope = 0.0
    max_observed_slope = 0.0
    brickwall_freq: Optional[float] = None

    if search_hi <= 10500.0:
        return None, 0.0

    for fc in np.arange(10500.0, search_hi, 50.0):
        lo_i0 = int(np.searchsorted(frequencies, fc - 550.0, side="left"))
        lo_i1 = int(np.searchsorted(frequencies, fc - 150.0, side="right"))
        hi_i0 = int(np.searchsorted(frequencies, fc + 150.0, side="left"))
        hi_i1 = int(np.searchsorted(frequencies, min(nyquist - 50.0, fc + 750.0), side="right"))
        broad_i0 = int(np.searchsorted(frequencies, max(8000.0, fc - 2000.0), side="left"))
        shelf_i0 = int(np.searchsorted(frequencies, fc + 350.0, side="left"))
        shelf_i1 = int(np.searchsorted(frequencies, min(nyquist - 100.0, fc + 3000.0, 23000.0), side="right"))
        full_shelf_i1 = int(np.searchsorted(frequencies, min(nyquist - 100.0, 23000.0), side="right"))

        if lo_i1 <= lo_i0 or hi_i1 <= hi_i0 or shelf_i1 <= shelf_i0 or lo_i1 <= broad_i0:
            continue

        val_lower = float(np.percentile(smoothed[lo_i0:lo_i1], 75))
        val_upper = float(np.median(smoothed[hi_i0:hi_i1]))
        broad_lower_med = float(np.median(smoothed[broad_i0:lo_i1]))
        shelf_slice = smoothed[shelf_i0:shelf_i1]
        shelf_med = float(np.median(shelf_slice))
        shelf_p90 = float(np.percentile(shelf_slice, 90))
        full_shelf_med = float(np.median(smoothed[shelf_i0:full_shelf_i1]))

        drop_db = val_lower - val_upper

        nlo_i0 = int(np.searchsorted(frequencies, fc - 350.0, side="left"))
        nlo_i1 = int(np.searchsorted(frequencies, fc - 100.0, side="right"))
        nhi_i0 = int(np.searchsorted(frequencies, fc + 100.0, side="left"))
        nhi_i1 = int(np.searchsorted(frequencies, fc + 350.0, side="right"))
        if nlo_i1 > nlo_i0 and nhi_i1 > nhi_i0:
            n_lo = float(np.median(smoothed[nlo_i0:nlo_i1]))
            n_hi = float(np.median(smoothed[nhi_i0:nhi_i1]))
            slope = (n_lo - n_hi) / 0.45
        else:
            slope = drop_db / 0.6

        if slope > max_observed_slope:
            max_observed_slope = slope

        into_void = (shelf_med <= -95.0)
        min_drop = min_drop_override if min_drop_override is not None else (10.0 if into_void else 14.0)
        min_slope = min_slope_override if min_slope_override is not None else (18.0 if into_void else 22.0)
        min_broad = 8.0 if into_void else 12.0

        shelf_stays_below = (
            (shelf_p90 < max(val_lower - 8.0, -100.0))
            and (full_shelf_med < max(val_lower - 6.0, -75.0))
        )
        upper_is_quiet = (shelf_med < p_peak - 40.0) and (shelf_med < -76.0)

        if (
            slope >= min_slope
            and drop_db >= min_drop
            and (broad_lower_med - shelf_med) >= min_broad
            and shelf_stays_below
            and upper_is_quiet
        ):
            score = drop_db + 0.5 * slope
            if score > best_score:
                best_score = score
                cliff_slope = slope
                mid_db = (val_lower + val_upper) / 2.0
                tr_i0 = int(np.searchsorted(frequencies, fc - 500.0, side="left"))
                tr_i1 = int(np.searchsorted(frequencies, fc + 500.0, side="right"))
                trans_f = frequencies[tr_i0:tr_i1]
                trans_v = smoothed[tr_i0:tr_i1]
                below_mid = trans_f[trans_v <= mid_db]
                brickwall_freq = float(below_mid[0]) if len(below_mid) > 0 else float(fc)

    return brickwall_freq, (cliff_slope if brickwall_freq is not None else max_observed_slope)


@dataclass
class HoleStats:
    """Codec 'spectral hole' measurement for the 16-19.5 kHz band (see _hf_hole_stats)."""
    hf_holes_pct: float = 0.0   # % of measurable 16-19.5 kHz cells >20 dB below their neighbourhood
    ref_holes_pct: float = 0.0  # the same for the 12-16 kHz reference band
    hf_coverage: float = 0.0    # fraction of 16-19.5 kHz cells with enough signal to measure
    hf_cells: int = 0           # measurable cells behind each percentage
    ref_cells: int = 0
    # One-sided upper confidence bounds (HOLE_BOUND_Z) on hf_holes_pct and on ratio, from a
    # block jackknife over time; None when there are too few blocks to estimate them.
    hf_holes_upper: Optional[float] = None
    ratio_upper: Optional[float] = None

    @property
    def measurable(self) -> bool:
        return (
            self.hf_coverage >= HOLE_MIN_COVERAGE
            and self.hf_cells >= HOLE_MIN_CELLS
            and self.ref_cells >= HOLE_MIN_CELLS
            and self.ref_holes_pct > 0.0
        )

    @property
    def ratio(self) -> float:
        return self.hf_holes_pct / max(self.ref_holes_pct, 0.25)


@dataclass
class CodecEdge:
    """The steepest level drop near 20 kHz on a fine spectrum (see _codec_edge)."""
    edge_hz: float          # centre of the steepest drop in 19.5-21.0 kHz
    drop_db: float          # level of [edge-200, edge-50] Hz minus [edge+50, edge+200] Hz
    blocks: int             # ~3 s blocks that show their own edge with a drop >= 10 dB
    block_iqr_hz: float     # spread of those blocks' edges

    @property
    def steady(self) -> bool:
        return self.drop_db >= CODEC_EDGE_MIN_DROP_DB and self.blocks >= 3 and self.block_iqr_hz <= 60.0


# Opus fullband codes MDCT bands only up to 20.0 kHz and LAME 320 lowpasses at the same place, so a
# coded-band edge lands at 20.03-20.11 kHz (all 68 Opus fakes, 48 and 44.1 kHz). Genuine masters near
# 20 kHz fall <= 6.1 dB per +-200 Hz there; the steep ones (Thank You Scientist) sit at >= 20.2 kHz.
# 19.98-20.02 kHz holds a library album of unknown provenance with the same signature: Suspicious.
CODEC_EDGE_FAKE_HZ = (20020.0, 20120.0)
CODEC_EDGE_SUSPICIOUS_HZ = (19980.0, 20020.0)
CODEC_EDGE_MIN_DROP_DB = 9.0


CODEC_EDGE_NFFT = 8192
CODEC_EDGE_BLOCK_S = 3.0


def _steepest_drop(spec_db: np.ndarray, df: float) -> Tuple[float, float]:
    """(edge_hz, drop_db): the bin in 19.5-21.0 kHz with the largest mean-level drop from
    [f-200, f-50) Hz to (f+50, f+200] Hz, on a 5-bin median-smoothed dB spectrum."""
    s = ndimage.median_filter(spec_db, size=5, mode="nearest")
    c = np.concatenate(([0.0], np.cumsum(s)))
    near, far = int(np.ceil(50.0 / df)), int(np.floor(200.0 / df))
    lo = int(np.ceil(19500.0 / df))
    hi = min(int(np.floor(21000.0 / df)), len(s) - 1 - far)
    if hi < lo:
        return float("nan"), float("nan")
    i = np.arange(lo, hi + 1)
    below = (c[i - near] - c[i - far]) / (far - near)          # bins [i-far, i-near)
    above = (c[i + far + 1] - c[i + near + 1]) / (far - near)  # bins (i+near, i+far]
    drop = below - above
    k = int(np.argmax(drop))
    return float(i[k] * df), float(drop[k])


def _codec_edge(samples: np.ndarray, sample_rate: int) -> Optional[CodecEdge]:
    """
    Measures the edge a lossy codec leaves at 20 kHz on a fine (8192-point Blackman-Harris) Welch
    spectrum of the active frames: where the level drops most within +-200 Hz, by how much, and
    whether ~3 s blocks of the track put their own edge at the same place. A codec's coded-band
    edge is fixed; a mastering filter's measured edge moves with the music's level near it.
    Returns None when the signal is too short or the sample rate leaves no room above 21 kHz.
    """
    nfft = CODEC_EDGE_NFFT
    hop = nfft // 2
    df = sample_rate / nfft
    if sample_rate / 2.0 < 21000.0 + 250.0 + 2 * df or len(samples) < nfft * 4:
        return None
    x = np.asarray(samples, dtype=np.float32)
    window = signal.get_window("blackmanharris", nfft).astype(np.float32)
    n_frames = 1 + (len(x) - nfft) // hop
    power = np.empty((n_frames, nfft // 2 + 1), dtype=np.float32)
    for start in range(0, n_frames, 256):
        idx = np.arange(start, min(start + 256, n_frames))
        frames = np.lib.stride_tricks.as_strided(
            x[idx[0] * hop:], shape=(len(idx), nfft), strides=(hop * x.strides[0], x.strides[0])
        )
        power[idx] = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2
    energy = power.sum(axis=1)
    active = energy > energy.max() * 1e-4  # frames within 40 dB of the loudest
    if not active.any():
        return None

    def db(p: np.ndarray) -> np.ndarray:
        return 10.0 * np.log10(p.astype(np.float64) + 1e-30)

    edge_hz, drop_db = _steepest_drop(db(power[active].mean(axis=0)), df)
    if np.isnan(edge_hz):
        return None
    per_block = max(1, int(round(CODEC_EDGE_BLOCK_S * sample_rate / hop)))
    block_edges = []
    for b in range(0, n_frames, per_block):
        blk = power[b:b + per_block]
        if len(blk) < per_block // 2:
            continue
        e, d = _steepest_drop(db(blk.mean(axis=0)), df)
        if d >= 10.0:
            block_edges.append(e)
    iqr = float(np.subtract(*np.percentile(block_edges, [75, 25]))) if block_edges else 0.0
    return CodecEdge(edge_hz=edge_hz, drop_db=drop_db, blocks=len(block_edges), block_iqr_hz=iqr)


# A cell counts as a hole when it is this far below the median of its time-frequency neighbourhood.
HOLE_DEPTH_DB = 20.0
# Below this share of measurable cells the band is too quiet to judge.
HOLE_MIN_COVERAGE = 0.2
# Holes are rare (~0.7 % of cells in genuine audio) and neighbouring cells are correlated, so
# the percentages are noisy on short inputs: on 6 s of smooth noise the hf/ref ratio spreads up
# to ~1.5, at 30 s it stays within ~1.05. Below this many measurable cells (about 10-20 s of
# music) the measurement is not used.
HOLE_MIN_CELLS = 40000
# The hole rate is not binomial: it changes from one section of a track to the next, so its
# error shrinks much more slowly than 1/sqrt(cells) (the variance is 1-190x binomial on the
# corpora). The smooth-lowpass veto therefore uses a delete-one-block jackknife over blocks of
# HOLE_BOUND_BLOCK active frames (~0.75 s) and the one-sided 99 % upper bound.
HOLE_BOUND_BLOCK = 64
HOLE_BOUND_MIN_BLOCKS = 4
HOLE_BOUND_Z = 2.326
# Below this coverage the measurable cells are only the loudest scraps of the band, where even a
# 320k MP3 leaves no holes (quiet historic transfers measure 0.02-0.05).
HOLE_BOUND_MIN_COVERAGE = 0.1


def _band_hole_masks(band_db: np.ndarray) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """(measurable, hole) cell masks for one band of a dB spectrogram (rows = bins, cols = frames)."""
    if band_db.shape[0] < 9 or band_db.shape[1] < 20:
        return None
    # Separable 9-bin x 5-frame median (frequency pass, then time pass): within 0.05 points
    # of the true 2-D median on the corpus and about 3x faster.
    ref = ndimage.median_filter(band_db, size=(9, 1), mode="nearest")
    ref = ndimage.median_filter(ref, size=(1, 5), mode="nearest")
    floor = float(np.percentile(band_db, 5))
    measurable = ref > floor + 15.0
    return measurable, measurable & ((band_db - ref) < -HOLE_DEPTH_DB)


def _band_hole_pct(band_db: np.ndarray) -> Tuple[float, float, int]:
    """(hole %, coverage, measurable cells) for one band of a dB spectrogram (rows = bins, cols = frames)."""
    return _hole_pct_from_masks(_band_hole_masks(band_db))


def _hole_pct_from_masks(masks: Optional[Tuple[np.ndarray, np.ndarray]]) -> Tuple[float, float, int]:
    if masks is None:
        return 0.0, 0.0, 0
    measurable, holes = masks
    coverage = float(np.mean(measurable))
    cells = int(np.sum(measurable))
    if cells < 200:
        return 0.0, coverage, cells
    return 100.0 * float(np.sum(holes)) / cells, coverage, cells


def _hole_upper_bounds(hf: Tuple[np.ndarray, np.ndarray],
                       ref: Tuple[np.ndarray, np.ndarray]) -> Tuple[Optional[float], Optional[float]]:
    """Jackknife upper bounds (hf hole %, hf/ref ratio) over blocks of frames; (None, None) if too few."""
    n_frames = hf[0].shape[1]
    n_blocks = n_frames // HOLE_BOUND_BLOCK
    if n_blocks < HOLE_BOUND_MIN_BLOCKS:
        return None, None
    edges = np.linspace(0, n_frames, n_blocks + 1).astype(int)

    def per_block(mask: np.ndarray) -> np.ndarray:
        return np.add.reduceat(mask.sum(axis=0), edges[:-1]).astype(float)

    n_h, k_h, n_r, k_r = per_block(hf[0]), per_block(hf[1]), per_block(ref[0]), per_block(ref[1])
    N_h, K_h, N_r, K_r = n_h.sum(), k_h.sum(), n_r.sum(), k_r.sum()
    if N_h == 0 or N_r == 0 or np.any(N_h - n_h == 0) or np.any(N_r - n_r == 0):
        return None, None
    # Ratio floor as in HoleStats.ratio (0.25 %), so the bound is on the same quantity.
    p_h_loo = (K_h - k_h) / (N_h - n_h)
    log_ratio_loo = np.log(np.maximum(p_h_loo, 1e-6) / np.maximum((K_r - k_r) / (N_r - n_r), 0.0025))

    def jackknife_se(v: np.ndarray) -> float:
        return float(np.sqrt((n_blocks - 1) / n_blocks * np.sum((v - v.mean()) ** 2)))

    p_h = K_h / N_h
    log_ratio = np.log(max(p_h, 1e-6) / max(K_r / N_r, 0.0025))
    hf_upper = 100.0 * (p_h + HOLE_BOUND_Z * jackknife_se(p_h_loo))
    ratio_upper = float(np.exp(log_ratio + HOLE_BOUND_Z * jackknife_se(log_ratio_loo)))
    return hf_upper, ratio_upper


def _hf_hole_stats(samples: np.ndarray, sample_rate: int) -> HoleStats:
    """
    Measures codec "spectral holes" in the 16-19.5 kHz band.

    A perceptual codec quantizes each scalefactor band per granule; in the upper bands many
    time-frequency cells are rounded to zero while their neighbours keep energy. After decoding
    (and even after re-dithering) those cells sit far below the local level: a "Swiss cheese"
    texture. A mastering low-pass, analog roll-off or anti-alias filter only scales the band,
    so cell levels keep the natural spread of music/noise (a hole fraction of about 0.4-1.1 %
    at -20 dB for genuine masters).

    The 12-16 kHz band is measured the same way as a reference: in genuine material the two
    bands have about the same hole fraction; in a transcode the upper band has 2-6x more.
    """
    nyquist = sample_rate / 2.0
    if nyquist < 20000.0 or len(samples) < 1024 * 40:
        return HoleStats()

    frequencies, _, Zxx = signal.stft(
        samples, fs=sample_rate, window="hann", nperseg=1024, noverlap=512, boundary=None
    )
    used = (frequencies >= 200.0) & (frequencies <= 19500.0)
    frequencies = frequencies[used]
    spec_db = 10.0 * np.log10(np.abs(Zxx[used]) ** 2 + 1e-30)

    # Same "active frame" idea as the main analysis: ignore quiet passages
    active_mask = (frequencies >= 200.0) & (frequencies <= 10000.0)
    frame_energy = np.percentile(spec_db[active_mask, :], 90, axis=0)
    active = frame_energy >= float(np.max(frame_energy)) - 25.0
    if int(np.sum(active)) < 20:
        return HoleStats()
    spec_db = spec_db[:, active]

    hf_mask = (frequencies >= 16000.0) & (frequencies <= 19500.0)
    ref_mask = (frequencies >= 12000.0) & (frequencies <= 16000.0)
    hf = _band_hole_masks(spec_db[hf_mask, :])
    ref = _band_hole_masks(spec_db[ref_mask, :])
    hf_pct, hf_cov, hf_cells = _hole_pct_from_masks(hf)
    ref_pct, _, ref_cells = _hole_pct_from_masks(ref)
    hf_upper, ratio_upper = _hole_upper_bounds(hf, ref) if hf is not None and ref is not None else (None, None)
    return HoleStats(hf_holes_pct=hf_pct, ref_holes_pct=ref_pct, hf_coverage=hf_cov,
                     hf_cells=hf_cells, ref_cells=ref_cells,
                     hf_holes_upper=hf_upper, ratio_upper=ratio_upper)


# Thresholds below are set from the labelled real-music corpus (tests/build_corpus.py):
# genuine masters measure hf holes 0.4-1.1 % with an hf/ref ratio of 0.5-1.25; MP3-derived
# files with a measurable band measure 1.35-5.2 % with a ratio of 1.45-6.7.

VETO_MAX_HF_HOLES = 1.3   # % of 16-19.5 kHz cells, 99 % upper bound
VETO_MAX_RATIO = 1.45     # hf/ref hole ratio, 99 % upper bound
# Below the 19.8 kHz veto edge, a hole-free gentle cliff from here up is Suspicious rather than Fake.
# LAME 256 at 44.1 kHz lands at 19.25-19.50 kHz, so its hole-free quiet transcodes (Ferrier,
# R. Johnson) stay outside; genuine band-limited masters measured 19.70-19.83 kHz (ticket 15).
BAND_LIMITED_SUSPICIOUS_MIN_HZ = 19600.0


VETO_MAX_SLOPE = 60.0  # dB/kHz; LAME 320k lowpasses measure 60-140


def _has_clean_hole_bounds(holes: HoleStats) -> bool:
    """
    True when the 16-19.5 kHz band provably has none of the holes an MP3 leaves: the 99 % upper
    bounds, not the point estimates, are clean, so a quiet or short band qualifies only when its
    measurement is steady enough. Many 320k and Opus transcodes have genuinely hole-free bands;
    the codec-edge and grid rules, which run after the cliff verdicts, are what keep those FAKE.
    """
    return (
        holes.hf_coverage >= HOLE_BOUND_MIN_COVERAGE
        and holes.hf_holes_upper is not None
        and holes.ratio_upper is not None
        and holes.hf_holes_upper < VETO_MAX_HF_HOLES
        and holes.ratio_upper < VETO_MAX_RATIO
    )


def _is_smooth_mastering_lowpass(holes: HoleStats, slope_db_per_khz: float) -> bool:
    """
    True when a cliff is better explained by a mastering / resampling low-pass than by a 320k MP3:
    the band below it has clean hole bounds, and the cliff is gentler than a LAME 320k lowpass
    usually is (60-140 dB/kHz; the gentler ones in the corpus all show holes).

    At 19.8-20.85 kHz a steep cliff with clean bounds is Suspicious rather than Fake (ticket 25):
    there the grid and codec-edge rules catch every tuning-corpus Transcode the slope used to hold,
    and only stationary synthetic noise through LAME 320 -> 24-bit, or a resampled 320k transcode
    without holes, would rest on the slope alone.
    """
    return _has_clean_hole_bounds(holes) and slope_db_per_khz < VETO_MAX_SLOPE


def _hole_bound_borderline(holes: HoleStats) -> bool:
    """
    True when the smooth-lowpass veto's hole evidence can't be trusted either way: the band is too
    quiet to bound, or the point estimates are clean while their 99 % upper bounds are not. A fast
    scan's three windows then decide on chance; more windows usually settle it (ticket 06).
    """
    if holes.hf_holes_upper is None or holes.ratio_upper is None or holes.hf_coverage < HOLE_BOUND_MIN_COVERAGE:
        return True
    return (
        holes.hf_holes_pct < VETO_MAX_HF_HOLES <= holes.hf_holes_upper
        or holes.ratio < VETO_MAX_RATIO <= holes.ratio_upper
    )


def _has_codec_holes(holes: HoleStats) -> bool:
    """
    True when the 16-19.5 kHz band is clearly 'Swiss-cheesed' the way MP3 decoding leaves it.

    Across both corpora genuine masters stay at hf holes <= 1.2 % and an hf/ref ratio <= 1.21;
    V0 transcodes of loud material (metal, jazz) can sit as low as 1.66 % but keep a ratio >= 2.4.
    The ratio does the separating; the hf floor only keeps tiny percentages from qualifying.
    """
    return holes.measurable and holes.hf_holes_pct >= 1.5 and holes.ratio >= 2.0


# Every LAME 320k lowpass in the corpora (about 100 transcodes) lands at 19.95-20.2 kHz. Genuine
# masters with a gentle ~20.5 kHz cliff (early-digital anti-alias filters: George Winston,
# Vangelis remasters) sit at 20.49-20.7 kHz. When the hole band is too quiet to measure, a gentle
# cliff up there is not enough to call a file fake.
EARLY_DIGITAL_LOWPASS_MIN_HZ = 20300.0
GENTLE_CLIFF_MAX_SLOPE = 45.0


NOISE_STEP_MAX_SECONDS = 120.0


def _noise_floor_step(samples: np.ndarray, sample_rate: int) -> Optional[Tuple[float, float]]:
    """
    Looks for an encoder lowpass hidden in the noise floor of a recording whose music ends
    well below it (solo piano, historic mono, ...).

    The music cliff detector has nothing to find there, but the transcode still removed the
    source's own hiss/dither above the encoder's lowpass, and the re-export dithered the whole
    band again. In the long-term spectrum this shows as a sharp step: a flat floor below the
    lowpass, then the bare (lowest) dither floor above it. A genuine recording's floor slides
    smoothly to Nyquist.

    Returns (step_frequency_hz, step_db) for the strongest qualifying step in 15.5-20.25 kHz,
    or None.
    """
    nyquist = sample_rate / 2.0
    if nyquist < 21000.0 or len(samples) < 4096 * 4:
        return None
    # A long-term average needs a couple of minutes at most: a deep scan of an 11-minute track
    # spent ~3 s here. Longer inputs average 8 evenly spaced chunks instead (same estimator,
    # fewer segments). Fast-mode windows and the 50 s corpus excerpts stay below the cap.
    max_n = int(NOISE_STEP_MAX_SECONDS * sample_rate)
    if len(samples) > max_n:
        chunk = max_n // 8
        starts = np.linspace(0, len(samples) - chunk, 8).astype(int)
        samples = np.stack([samples[s:s + chunk] for s in starts])
    frequencies, psd = signal.welch(samples, fs=sample_rate, window="hann", nperseg=4096, axis=-1)
    if psd.ndim == 2:
        psd = psd.mean(axis=0)
    floor_db = signal.medfilt(10.0 * np.log10(psd + 1e-30), 15)

    def band_median(lo_hz: float, hi_hz: float) -> float:
        m = (frequencies >= lo_hz) & (frequencies <= hi_hz)
        return float(np.median(floor_db[m]))

    best: Optional[Tuple[float, float]] = None
    best_score = 0.0
    for fc in np.arange(15500.0, min(20250.0, nyquist - 1600.0) + 1.0, 50.0):
        below = band_median(fc - 600.0, fc - 150.0)
        above = band_median(fc + 150.0, fc + 600.0)
        step = below - above
        flat_below = abs(band_median(fc - 1500.0, fc - 600.0) - below)
        flat_above = abs(above - band_median(fc + 600.0, fc + 1500.0))
        tail = (frequencies >= fc + 150.0) & (frequencies <= nyquist - 200.0)
        above_is_floor = above - float(np.min(floor_db[tail])) <= 0.5
        if step >= 3.5 and flat_below <= 0.3 and flat_above <= 0.3 and above_is_floor:
            score = step - flat_below - flat_above
            if score > best_score:
                best_score = score
                best = (float(fc), float(step))
    return best


# Encoder lowpasses that a noise-floor step at these frequencies matches unambiguously:
# LAME sfb21 / 128k (~16 kHz), AAC 128k (~17.3 kHz), LAME 192k / 256k (~18.6 / ~19.4 kHz).
# Above this, a 320k lowpass (~19.8-20.1 kHz) overlaps the passband edge of common
# sample-rate converters, so a step there only makes the file suspicious.
NOISE_STEP_FAKE_MAX_HZ = 19600.0


# LAME zeroes scalefactor band 21 (everything above 16.0 kHz at 44.1 kHz) whenever it isn't
# worth the bits. In VBR mode that happens on quiet material even at V0, so a cliff in this
# window is not evidence of a low-bitrate source there.
SFB21_CLIFF_HZ = (15900.0, 16200.0)


def _is_sfb21_cliff(cutoff_hz: Optional[float]) -> bool:
    return cutoff_hz is not None and SFB21_CLIFF_HZ[0] <= cutoff_hz <= SFB21_CLIFF_HZ[1]


# A 128k MP3 re-encoded at V0 keeps the 128k lowpass (16.5-16.8 kHz) and the 128k encode's
# 12-16 kHz holes. Genuine LAME V5 has the same cliff but stays at or below ~150 kbps, and V0-V4
# cut at 17.2 kHz or above, so the cliff plus the holes at a V0-level bitrate is an Upscale.
VBR_128K_LOWPASS_HZ = (SFB21_CLIFF_HZ[1], 16850.0)
VBR_128K_MIN_KBPS = 170.0
VBR_128K_MIN_REF_HOLES = 2.0


def _analyze_spectrum_details(
    samples: np.ndarray,
    sample_rate: int,
    n_fft: int = 4096,
    hop_length: int = 1024,
    debug: Optional[dict] = None,
) -> Tuple[float, float, bool, bool, SpectrogramData, Optional[float], float, bool]:
    """
    Computes STFT and evaluates 97th/99th/50th-percentile active-frame profiles
    to catch hard brickwalls, sfb21 median zeroing, and dither-masked 320k lowpass steps.
    """
    nyquist = sample_rate / 2.0
    nperseg = max(64, min(n_fft, len(samples)))
    noverlap = min(nperseg - 1, max(0, nperseg - hop_length))

    frequencies, times, Zxx = signal.stft(
        samples,
        fs=sample_rate,
        window="hann",
        nperseg=nperseg,
        noverlap=noverlap,
        boundary=None
    )

    # C-contiguous (bins, frames), so the per-bin percentiles below read contiguous rows
    spec_db = np.abs(Zxx).copy(order="C")
    del Zxx
    max_mag = float(np.max(spec_db))
    if max_mag <= 0:
        max_mag = 1e-12

    # 20 log10(max(mag / max_mag, 1e-7)), in place: a deep scan's array is hundreds of MB
    spec_db /= max_mag
    np.maximum(spec_db, 1e-7, out=spec_db)
    np.log10(spec_db, out=spec_db)
    spec_db *= 20.0

    # Select active musical frames so quiet intros/outros don't mask spectral energy
    active_band_mask = (frequencies >= 200) & (frequencies <= min(10000.0, nyquist * 0.9))
    if np.any(active_band_mask) and spec_db.shape[1] >= 10:
        frame_energy = np.percentile(spec_db[active_band_mask, :], 90, axis=0)
        peak_frame_energy = float(np.max(frame_energy))
        active_indices = np.where(frame_energy >= peak_frame_energy - 25.0)[0]
        use_active = 5 <= len(active_indices) < spec_db.shape[1]
        active_spec_db = spec_db[:, active_indices] if use_active else spec_db
    else:
        active_spec_db = spec_db

    bin_hz = sample_rate / nperseg
    window_bins = max(3, int(110 / bin_hz))
    if window_bins % 2 == 0:
        window_bins += 1

    p99, p97, p95, p50 = np.percentile(active_spec_db, [99, 97, 95, 50], axis=1)
    smoothed_p99 = signal.medfilt(p99, kernel_size=window_bins)
    smoothed_p97 = signal.medfilt(p97, kernel_size=window_bins)
    smoothed_p95 = signal.medfilt(p95, kernel_size=window_bins)
    smoothed_p50 = signal.medfilt(p50, kernel_size=window_bins)

    passband_mask = (frequencies >= 1000) & (frequencies <= min(10000.0, nyquist * 0.8))
    p_peak_99 = float(np.max(smoothed_p99[passband_mask])) if np.any(passband_mask) else 0.0
    p_peak_97 = float(np.max(smoothed_p97[passband_mask])) if np.any(passband_mask) else 0.0
    p_peak_50 = float(np.max(smoothed_p50[passband_mask])) if np.any(passband_mask) else 0.0

    # Primary brickwall check on active 97th-percentile envelope (capped at 20.65 kHz so 21+ kHz CD filters don't false-trigger)
    bw_p97, slope_p97 = _detect_brickwall_in_profile(
        frequencies, smoothed_p97, nyquist, p_peak_97, search_hi_hz=20650.0
    )
    # Secondary brickwall check on 50th-percentile (catches sfb21 ~16 kHz zeroing even when 3% clipping splatter fills p97)
    bw_p50, slope_p50 = _detect_brickwall_in_profile(
        frequencies, smoothed_p50, nyquist, p_peak_50, search_hi_hz=20650.0,
        min_slope_override=30.0, min_drop_override=22.0
    )

    has_brickwall = bw_p97 is not None
    brickwall_freq = bw_p97
    reported_slope = slope_p97

    if not has_brickwall and bw_p50 is not None:
        has_brickwall = True
        brickwall_freq = bw_p50
        reported_slope = slope_p50

    # Check high-bitrate (~320k) MP3 signatures that survive 16-bit dither or relaxed lowpass filters
    is_high_bitrate_transcode = False
    if nyquist >= 21800.0:
        m_15_16 = (frequencies >= 15200) & (frequencies <= 16200)
        m_pre = (frequencies >= 19400) & (frequencies <= 20100)
        m_post = (frequencies >= 20500) & (frequencies <= 21100)
        m_top = (frequencies >= 21200) & (frequencies <= min(nyquist - 100.0, 22000.0))

        if np.any(m_15_16) and np.any(m_pre) and np.any(m_post) and np.any(m_top):
            pre_99 = float(np.median(smoothed_p99[m_pre]))
            post_99 = float(np.median(smoothed_p99[m_post]))
            mid_99 = float(np.median(smoothed_p99[m_15_16]))
            top_95 = float(np.median(smoothed_p95[m_top]))
            slope_16_19 = (mid_99 - pre_99) / 4.05
            step_drop = pre_99 - post_99

            # Rule 1: Accelerated 20.0-20.5 kHz lowpass step in p99 above 16-bit TPDF dither floor
            rule1 = (
                pre_99 >= max(-85.0, p_peak_99 - 62.0)
                and step_drop >= max(8.0, 2.0 * max(0.0, slope_16_19))
                and top_95 <= min(-92.0, pre_99 - 12.0)
            )
        else:
            rule1 = False
            step_drop = 0.0

        # Rule 2: MP3 sfb21 psychoacoustic zeroing + 21.36 kHz (31/32 Nyquist) PQMF subband-31 cutoff
        m_17_20 = (frequencies >= 17500) & (frequencies <= 20000)
        m_20_21 = (frequencies >= 20200) & (frequencies <= 21200)
        m_21_22 = (frequencies >= 21400) & (frequencies <= 22000)
        if nyquist >= 21900.0 and np.any(m_17_20) and np.any(m_20_21) and np.any(m_21_22):
            fz20 = float(np.mean(np.median(active_spec_db[m_20_21, :], axis=0) < -115.0))
            fz21 = float(np.mean(np.median(active_spec_db[m_21_22, :], axis=0) < -115.0))
            hi_trans_99 = float(np.median(smoothed_p99[m_17_20]))
            rule2 = (fz20 >= 0.45 and fz21 >= 0.85 and hi_trans_99 >= -82.0)
        else:
            rule2 = False

        if debug is not None:
            debug.update(rule1=rule1, rule2=rule2, step_drop=step_drop)
            if np.any(m_pre):
                debug.update(pre_99=pre_99, post_99=post_99, mid_99=mid_99, top_95=top_95, slope_16_19=slope_16_19, p_peak_99=p_peak_99)
        if rule1 or rule2:
            is_high_bitrate_transcode = True
            if not has_brickwall:
                has_brickwall = True
                brickwall_freq = 20300.0 if rule1 else 21300.0
                if rule1:
                    reported_slope = max(reported_slope, step_drop / 0.5)

    dither_lo = min(21000.0, nyquist * 0.94)
    dither_mask = (frequencies >= dither_lo) & (frequencies <= nyquist - 100.0)
    dither_energy = float(np.median(smoothed_p97[dither_mask])) if np.any(dither_mask) else -120.0
    has_continuous_dither = (
        (dither_energy > max(-90.0, p_peak_97 - 55.0))
        and not has_brickwall
        and not is_high_bitrate_transcode
    )

    threshold_db = max(-85.0, p_peak_97 - 55.0)
    upper_band_mask = frequencies >= nyquist * 0.94
    has_full_nyquist_energy = np.any(smoothed_p97[upper_band_mask] >= threshold_db)

    if has_brickwall and brickwall_freq is not None:
        cutoff_hz = min(nyquist, brickwall_freq)
    elif has_full_nyquist_energy:
        cutoff_hz = nyquist
    else:
        active_bins = np.where(smoothed_p97 >= threshold_db)[0]
        if len(active_bins) > 0:
            cutoff_hz = min(nyquist, float(frequencies[active_bins[-1]]))
        else:
            cutoff_hz = 12000.0

    cutoff_hz = min(cutoff_hz, nyquist)
    if debug is not None:
        debug.update(bw_p97=bw_p97, slope_p97=slope_p97, bw_p50=bw_p50, slope_p50=slope_p50,
                     dither_energy=dither_energy, p_peak_97=p_peak_97, has_dither=has_continuous_dither)

    if len(times) > 600:
        time_step = len(times) // 600
        display_times = times[::time_step]
        display_spec = spec_db[:, ::time_step].copy()  # a view would keep the whole spectrogram alive
    else:
        display_times = times
        display_spec = spec_db

    spec_data = SpectrogramData(
        frequencies=frequencies,
        times=display_times,
        spec_db=display_spec,
        sample_rate=sample_rate,
        cutoff_hz=cutoff_hz
    )

    return cutoff_hz, reported_slope, has_brickwall, has_continuous_dither, spec_data, bw_p50, slope_p50, is_high_bitrate_transcode


# MP3 Grid Contrast (wayfinder ticket "Prototype the MP3-grid quantisation feature"): genuine
# lossless files reach z 1.86 at most, AAC/Opus transcodes 1.74, while 343 of 348 MP3-derived
# fakes score z >= 6. Quiet historic MP3 transcodes sit at 1-5.
GRID_FAKE_Z = 6.0
GRID_SUSPICIOUS_Z = 4.0


def _mp3_grid(stereo_windows: List[StereoWindow], sample_rate: int) -> Optional[GridResult]:
    """The MP3 Grid Contrast over the decoder's stereo windows; None when inconclusive."""
    if not stereo_windows:
        return None
    return grid_contrast(stereo_windows, sample_rate)


# AAC Grid Contrast (wayfinder ticket "Prototype the AAC-grid variant"): the MP3 grid's thresholds.
# Genuine lossless files reach z 1.77 (short excerpts 1.97), MP3/Opus transcodes 2.51, while FFmpeg
# AAC -> lossless scores 22.6+ and library AAC 32-76 (quiet live iTunes material can sit near 3).
# Deep mode searches only the loudest windows, then confirms on all of them.
AAC_DEEP_SEARCH_WINDOWS = 3


def _aac_grid(stereo_windows: List[StereoWindow], sample_rate: int, mode: str) -> Optional[AacGridResult]:
    """The AAC Grid Contrast over the decoder's stereo windows; None when inconclusive."""
    if not stereo_windows:
        return None
    return aac_grid_contrast(
        stereo_windows, sample_rate, search_windows=AAC_DEEP_SEARCH_WINDOWS if mode == "deep" else None
    )


# Requantisation lattice (wayfinder ticket "Prototype the requantisation lattice test for Upscales"):
# genuine LAME/FhG/iTunes encodes in both tuning corpora and corpus_final/ score hit 0.00-0.033
# (0.082 at most with >= 100 eligible bands), synthetic MP3 -> MP3 Upscales have medians of
# 0.18-0.55. Upscales cut from an excerpt have misaligned grids and look genuine, so a low hit
# clears nothing.
# Measured again at the built granule counts (ticket "Build the MP3 lattice rule into core/"): with
# >= 100 eligible bands genuine files reach 0.042 (fast, 150 granules) and 0.038 (deep, 300).
LATTICE_FAKE_HIT = 0.10
LATTICE_MIN_ELIGIBLE = 100
# Fast mode's budget allows 150 granules; deep mode spreads 300 over its 8 windows.
LATTICE_GRANULES = {"fast": 150, "deep": 300}


# LAME 3.97-3.100 can empty the top band of a genuine CBR 320 where the recording's treble is weak, which
# leaves a cliff the cutoff rules read as an Upscale. At 44.1 kHz such cliffs spread over 17.3-19.8 kHz, but
# between these limits the tuning corpora hold no Upscale the lattice misses (192k/V2 sources stop by
# 18.86 kHz, V0/256k ones start at 19.46), while 67 of 217 such genuine encodes land there. Not applied at
# 48 kHz, where a 192k source ends at 19.0 kHz. Wayfinder ticket "Decide the verdict for 320k MP3s whose top
# band LAME may have emptied".
LAME_EMPTIED_CLIFF_HZ = (18950.0, 19400.0)


def _mp3_lattice(stereo_windows: List[StereoWindow], sample_rate: int, mode: str = "fast") -> Optional[LatticeResult]:
    """The requantisation lattice over the decoder's stereo windows; None when not measurable."""
    if not stereo_windows:
        return None
    return lattice_scan(stereo_windows, sample_rate, granules=LATTICE_GRANULES.get(mode, LATTICE_GRANULES["fast"]))


def _frame_grids(
    stereo_windows: List[StereoWindow], sample_rate: int, mode: str
) -> Tuple[Optional[GridResult], Optional[AacGridResult]]:
    """Both Grid Contrasts. A strong MP3 grid already names the source, so the AAC scan is skipped."""
    grid = _mp3_grid(stereo_windows, sample_rate)
    if grid is not None and grid.z >= GRID_FAKE_Z:
        return grid, None
    return grid, _aac_grid(stereo_windows, sample_rate, mode)


def analyze_audio_cutoff(
    samples: np.ndarray,
    sample_rate: int,
    n_fft: int = 4096,
    hop_length: int = 1024
) -> Tuple[float, float, bool, bool, SpectrogramData]:
    """
    Computes STFT, evaluates frequency profile across active musical frames,
    and detects frequency cutoff, brickwall cliffs, and high-frequency dither/noise floor.

    Returns:
        (detected_cutoff_hz, cliff_slope_db_per_khz, has_brickwall, has_continuous_dither, spectrogram_data)
    """
    cutoff_hz, reported_slope, has_brickwall, has_dither, spec_data, _, _, _ = _analyze_spectrum_details(
        samples, sample_rate, n_fft=n_fft, hop_length=hop_length
    )
    return cutoff_hz, reported_slope, has_brickwall, has_dither, spec_data


# Fast mode's 3 windows (20/50/75 %) plus 3 more, used when a fast verdict is borderline.
ESCALATED_WINDOW_FRACTIONS = (0.20, 0.35, 0.50, 0.62, 0.75, 0.90)


def evaluate_track(
    track_info: TrackInfo,
    mode: str = "fast"
) -> AnalysisResult:
    """
    Analyzes an audio track, evaluates frequency cutoff against container metadata,
    and returns a structured AnalysisResult with verdicts and explanation.

    In fast mode a lossless verdict that hangs on a borderline hole measurement in the
    smooth-lowpass veto zone is decided again on 6 windows (ESCALATED_WINDOW_FRACTIONS).
    """
    return _evaluate_track(track_info, mode, None)


def _evaluate_track(
    track_info: TrackInfo,
    mode: str,
    window_fractions: Optional[Tuple[float, ...]],
) -> AnalysisResult:
    try:
        # Stereo windows feed the MP3- and AAC-grid scans, which only judge lossless containers, and
        # the requantisation lattice, which only judges MP3 containers.
        is_mp3_container = not track_info.is_lossless and track_info.container == "MP3"
        stereo: Optional[List[StereoWindow]] = [] if track_info.is_lossless or is_mp3_container else None
        samples, sample_rate, duration = decode_audio(
            track_info.file_path, mode=mode, stereo_out=stereo, window_fractions=window_fractions
        )
        track_info.duration_seconds = max(track_info.duration_seconds, duration)
        track_info.sample_rate = sample_rate

        nyquist = sample_rate / 2.0

        # Digital silence has no spectrum to judge: the cutoff search would otherwise fall
        # through to its 12 kHz default and report a confident "Genuine (Warm Master)".
        peak_level = float(np.max(np.abs(samples))) if len(samples) else 0.0
        if peak_level < SILENCE_PEAK_THRESHOLD:
            scope = "the sampled windows of this track" if mode == "fast" else "this track"
            return AnalysisResult(
                track_info=track_info,
                detected_cutoff_hz=0.0,
                nyquist_hz=nyquist,
                estimated_bitrate_kbps=0,
                confidence=0.0,
                verdict_text="Inconclusive (Silent Audio)",
                verdict_category=VerdictCategory.SUSPICIOUS,
                explanation=(
                    f"No audible signal in {scope} (peak below -100 dBFS), so there is no spectrum to analyze."
                    + (" Try Deep Scan." if mode == "fast" else "")
                ),
                scan_mode=mode,
            )

        # The grid scans need only the stereo windows, so they run beside the spectrum analysis.
        frame_grids = None
        if track_info.is_lossless:
            pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="frame-grids")
            frame_grids = pool.submit(_frame_grids, stereo or [], sample_rate, mode)
            pool.shutdown(wait=False)

        lossless_label = track_info.container or "Lossless"
        cutoff_hz, max_slope, has_brickwall, has_dither, spec_data, bw_p50, slope_p50, is_high_bitrate_transcode = _analyze_spectrum_details(
            samples, sample_rate
        )
        
        est_bitrate = estimate_bitrate_from_cutoff(cutoff_hz, nyquist)
        cutoff_khz = cutoff_hz / 1000.0
        
        is_lossless = track_info.is_lossless
        nominal_kbps = track_info.nominal_bitrate_kbps or (320 if not is_lossless else 1000)
        bitrate_mode = track_info.bitrate_mode
        is_cbr = bitrate_mode == "CBR"
        is_vbr = bitrate_mode in ("VBR", "ABR")

        # The hole measurement costs ~0.3 s, so it only runs on the branches that use it.
        _holes_cache: List[HoleStats] = []

        def holes() -> HoleStats:
            if not _holes_cache:
                _holes_cache.append(_hf_hole_stats(samples, sample_rate))
            return _holes_cache[0]

        def mastering_lowpass_verdict() -> Tuple[VerdictCategory, str, str, float]:
            h = holes()
            return (
                VerdictCategory.GENUINE,
                "Genuine Lossless (Band-Limited Master)",
                (
                    f"Low-pass at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz), but the band below it has none of the "
                    f"time-frequency holes an MP3 leaves ({h.hf_holes_pct:.1f}% of 16-19.5 kHz cells vs "
                    f"{h.ref_holes_pct:.1f}% at 12-16 kHz). Consistent with a mastering or resampling filter."
                ),
                0.75,
            )

        verdict_category = VerdictCategory.GENUINE
        verdict_text = "Genuine"
        explanation = ""
        confidence = 0.90
        grid: Optional[GridResult] = None
        aac: Optional[AacGridResult] = None
        lattice: Optional[LatticeResult] = None
        median_cliff_only = False
        high_cliff_only = False
        lattice_may_confirm = False  # a Fake resting on a cliff LAME can leave too
        band_limited_cliff = False

        if is_lossless:
            # Container is Lossless (FLAC, WAV, ALAC, AIFF)
            if cutoff_hz >= min(20800, nyquist * 0.94) and not has_brickwall:
                verdict_category = VerdictCategory.GENUINE
                verdict_text = "Genuine Lossless"
                explanation = f"Full frequency spectrum extending to {cutoff_khz:.1f} kHz without artificial brickwall filter."
                confidence = 0.96

            elif has_dither and not has_brickwall:
                verdict_category = VerdictCategory.GENUINE
                if cutoff_hz >= min(19000, nyquist * 0.86):
                    verdict_text = "Genuine Lossless"
                    explanation = f"Continuous high-frequency dither/noise floor with natural roll-off at {cutoff_khz:.1f} kHz and no brickwall filter."
                    confidence = 0.93
                else:
                    verdict_text = "Genuine Lossless (Acoustic / Warm Master)"
                    explanation = (
                        f"Natural roll-off at {cutoff_khz:.1f} kHz with continuous CD dither/analog noise floor "
                        f"and no artificial brickwall filter."
                    )
                    confidence = 0.90

            elif has_brickwall:
                # An actual encoder brickwall cliff was detected
                if cutoff_hz <= 16800:
                    verdict_category = VerdictCategory.FAKE
                    if cutoff_hz < 14500:
                        verdict_text = f"Fake {lossless_label} (Transcoded from ~{est_bitrate}k lossy)"
                    else:
                        verdict_text = f"Fake {lossless_label} (Transcoded from ~128k MP3)"
                    explanation = f"Steep brickwall cutoff at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz, typical of low-bitrate MP3). Wastes file size."
                    confidence = 0.98
                elif (
                    cutoff_hz <= 19800
                    and cutoff_hz >= BAND_LIMITED_SUSPICIOUS_MIN_HZ
                    and _is_smooth_mastering_lowpass(holes(), max_slope)
                ):
                    # Below the veto edge a hole-free gentle cliff is either a band-limited master or a
                    # quiet LAME 256 (48 kHz) / 320 transcode; no tuning corpus holds such a master, so
                    # this is never Genuine. A faint MP3 or AAC grid turns it back to Fake (after the grid checks).
                    band_limited_cliff = True
                    h = holes()
                    verdict_category = VerdictCategory.SUSPICIOUS
                    verdict_text = f"Suspicious {lossless_label} (Band-Limited Master or ~256-320k Transcode?)"
                    explanation = (
                        f"Gentle low-pass at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz), where LAME's 256k "
                        f"(48 kHz) and some 320k lowpasses land too, but the 16-19.5 kHz band has none of the holes an "
                        f"MP3 leaves ({h.hf_holes_pct:.1f}% of cells vs {h.ref_holes_pct:.1f}% at 12-16 kHz) and no MP3 "
                        f"or AAC frame grid. Consistent with a mastering low-pass; could be either."
                    )
                    confidence = 0.6
                elif cutoff_hz <= 19800:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Fake {lossless_label} (Transcoded from ~{est_bitrate}k lossy)"
                    explanation = f"Steep brickwall cutoff at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz, characteristic of ~{est_bitrate}k lossy compression)."
                    confidence = 0.94
                elif cutoff_hz <= 20850:
                    looks_320 = (max_slope >= 25.0 or is_high_bitrate_transcode) and not has_dither
                    if _is_smooth_mastering_lowpass(holes(), max_slope):
                        verdict_category, verdict_text, explanation, confidence = mastering_lowpass_verdict()
                    elif _has_clean_hole_bounds(holes()):
                        # As steep as a LAME 320 lowpass, but hole-free. Library CDs (Springsteen *The River*,
                        # Zappa, Ronstadt) look exactly like this; so does stationary noise through LAME 320 ->
                        # 24-bit, and a resampled 320k transcode would. A faint MP3 or AAC grid turns it back
                        # to Fake, and the codec-edge and strong-grid rules below still apply.
                        band_limited_cliff = True
                        h = holes()
                        verdict_category = VerdictCategory.SUSPICIOUS
                        verdict_text = f"Suspicious {lossless_label} (Band-Limited Master or ~320k Transcode?)"
                        explanation = (
                            f"Steep low-pass at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz), as steep as a 320 kbps "
                            f"MP3's, but the 16-19.5 kHz band has none of the holes an MP3 leaves ({h.hf_holes_pct:.1f}% of "
                            f"cells vs {h.ref_holes_pct:.1f}% at 12-16 kHz) and no MP3 or AAC frame grid or 20 kHz codec edge. "
                            f"Consistent with a steep mastering filter; could be either."
                        )
                        confidence = 0.6
                    elif (
                        looks_320
                        and not holes().measurable
                        and cutoff_hz >= EARLY_DIGITAL_LOWPASS_MIN_HZ
                        and max_slope < GENTLE_CLIFF_MAX_SLOPE
                    ):
                        verdict_category = VerdictCategory.SUSPICIOUS
                        verdict_text = "Suspicious Lossless (Band-Limited Master or ~320k Transcode?)"
                        explanation = (
                            f"Gentle low-pass at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz). That is above where "
                            f"LAME's 320k lowpass usually lands (~20.0-20.2 kHz) and matches early-digital anti-alias "
                            f"filters, and the 16-19.5 kHz band is too quiet to check for codec holes. Could be either."
                        )
                        confidence = 0.6
                    elif looks_320:
                        verdict_category = VerdictCategory.FAKE
                        verdict_text = f"Fake {lossless_label} (Transcoded from ~320k MP3)"
                        explanation = (
                            f"Brickwall / lowpass cutoff at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz) "
                            f"with dead high-frequency floor, characteristic of a 320 kbps MP3 transcode."
                        )
                        confidence = 0.88
                    else:
                        verdict_category = VerdictCategory.SUSPICIOUS
                        verdict_text = "Suspicious Lossless (~320k Transcode?)"
                        explanation = f"Brickwall cliff at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz). Could be a 320 kbps MP3 transcode or a band-limited master."
                        confidence = 0.78
                elif is_high_bitrate_transcode and _is_smooth_mastering_lowpass(holes(), max_slope):
                    verdict_category, verdict_text, explanation, confidence = mastering_lowpass_verdict()
                elif is_high_bitrate_transcode:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Fake {lossless_label} (Transcoded from ~320k MP3)"
                    explanation = (
                        f"MP3 psychoacoustic zeroing and PQMF subband cutoff at {cutoff_khz:.1f} kHz "
                        f"with silent upper band, characteristic of a high-bitrate MP3 transcode."
                    )
                    confidence = 0.86
                else:
                    verdict_category = VerdictCategory.SUSPICIOUS
                    verdict_text = "Suspicious Lossless (Band-Limited Master)"
                    explanation = f"Brickwall cliff at {cutoff_khz:.1f} kHz. Could be an upsampled 44.1 kHz source or band-limited master."
                    confidence = 0.72

            else:
                # NO brickwall cliff! Natural harmonic decay
                if cutoff_hz < 17000:
                    verdict_category = VerdictCategory.GENUINE
                    verdict_text = "Genuine Lossless (Acoustic / Warm Master)"
                    explanation = (
                        f"Soft natural roll-off at {cutoff_khz:.1f} kHz without an artificial brickwall filter. "
                        f"Consistent with quiet/acoustic instrumentation (piano, cello, vocals) or vintage analog tape."
                    )
                    confidence = 0.85
                else:
                    verdict_category = VerdictCategory.GENUINE
                    verdict_text = "Genuine Lossless (Band-Limited Master)"
                    explanation = f"Natural musical roll-off at {cutoff_khz:.1f} kHz without encoder brickwall cutoff."
                    confidence = 0.88

            # A high-bitrate MP3 (LAME V0, or 320k from encoders without a lowpass) can keep content
            # up to Nyquist, so there is no cutoff to find. Its 16-19.5 kHz band is still
            # quantized per granule and shows the codec's holes.
            if (
                verdict_category == VerdictCategory.GENUINE
                and not has_brickwall
                and cutoff_hz >= 19500
                and _has_codec_holes(holes())
            ):
                h = holes()
                verdict_category = VerdictCategory.FAKE
                verdict_text = f"Fake {lossless_label} (Transcoded from high-bitrate MP3)"
                explanation = (
                    f"Spectrum reaches {cutoff_khz:.1f} kHz with no lowpass, but {h.hf_holes_pct:.1f}% of 16-19.5 kHz "
                    f"time-frequency cells are codec holes (vs {h.ref_holes_pct:.1f}% at 12-16 kHz; genuine masters show "
                    f"about the same in both bands). Typical of a LAME V0 / high-bitrate MP3 decoded to lossless."
                )
                confidence = 0.80

            # Music that ends far below any encoder lowpass hides the cutoff from the cliff
            # detector; look for the lowpass in the noise floor instead. This also covers sparse
            # material whose loudest frames graze Nyquist (pipe organ through V0) while the
            # long-term floor still shows the encoder's sfb21 step. No genuine file in either
            # corpus (quiet, historic, resampled or full-band) has a qualifying step at all.
            if (
                verdict_category == VerdictCategory.GENUINE
                and not has_brickwall
            ):
                step = _noise_floor_step(samples, sample_rate)
                if step is not None:
                    step_hz, step_db = step
                    music = (
                        f"The music rolls off naturally at {cutoff_khz:.1f} kHz"
                        if cutoff_hz < 15000 else
                        f"The music shows no encoder cliff (spectrum to {cutoff_khz:.1f} kHz)"
                    )
                    if step_hz <= NOISE_STEP_FAKE_MAX_HZ:
                        verdict_category = VerdictCategory.FAKE
                        verdict_text = f"Fake {lossless_label} (Transcoded from lossy, lowpass {step_hz/1000.0:.1f} kHz)"
                        explanation = (
                            f"{music}, but the noise floor drops "
                            f"{step_db:.1f} dB in a sharp step at {step_hz/1000.0:.1f} kHz onto the bare dither floor. "
                            f"That is a lossy encoder's lowpass removing the recording's own hiss, then re-dithered on export."
                        )
                        confidence = 0.82
                    else:
                        verdict_category = VerdictCategory.SUSPICIOUS
                        verdict_text = f"Suspicious {lossless_label} (~320k Transcode?)"
                        explanation = (
                            f"{music}, but the noise floor drops "
                            f"{step_db:.1f} dB in a sharp step at {step_hz/1000.0:.1f} kHz. Could be a 320 kbps MP3 "
                            f"lowpass or a sample-rate converter's filter."
                        )
                        confidence = 0.65

            # A coded-band edge at 20 kHz (Opus fullband, LAME 320) is narrower and steadier than any
            # mastering low-pass; it overrides the smooth-lowpass veto and the early-digital benefit of
            # the doubt.
            if verdict_category != VerdictCategory.FAKE:
                edge = _codec_edge(samples, sample_rate)
                if edge is not None and edge.steady:
                    edge_khz = edge.edge_hz / 1000.0
                    if CODEC_EDGE_FAKE_HZ[0] <= edge.edge_hz <= CODEC_EDGE_FAKE_HZ[1]:
                        verdict_category = VerdictCategory.FAKE
                        verdict_text = f"Fake {lossless_label} (Transcoded from lossy, 20 kHz codec edge)"
                        explanation = (
                            f"The spectrum falls {edge.drop_db:.0f} dB within 200 Hz at {edge_khz:.2f} kHz, at the same "
                            f"frequency in every part of the track. That is a lossy codec's coded-band edge (Opus "
                            f"fullband stops at 20.0 kHz, LAME 320 cuts there too), not a mastering filter."
                        )
                        confidence = 0.85
                    elif CODEC_EDGE_SUSPICIOUS_HZ[0] <= edge.edge_hz < CODEC_EDGE_SUSPICIOUS_HZ[1]:
                        verdict_category = VerdictCategory.SUSPICIOUS
                        verdict_text = f"Suspicious {lossless_label} (Opus / 320k Transcode or 20 kHz Master?)"
                        explanation = (
                            f"The spectrum falls {edge.drop_db:.0f} dB within 200 Hz at {edge_khz:.2f} kHz, steady across "
                            f"the track. Lossy codecs leave such an edge at 20.0-20.1 kHz; a hard 20 kHz mastering "
                            f"low-pass could too."
                        )
                        confidence = 0.6

            # Decoded MP3 audio keeps the encoder's granule grid whatever its cutoff. A strong grid is
            # a rule of its own; a weak one only casts doubt. No grid clears nothing: AAC, Opus and
            # resampled transcodes have none either.
            grid, aac = frame_grids.result()
            if grid is not None and grid.z >= GRID_FAKE_Z and verdict_category != VerdictCategory.FAKE:
                verdict_category = VerdictCategory.FAKE
                verdict_text = f"Fake {lossless_label} (Transcoded from MP3)"
                explanation = (
                    f"The audio carries an MP3 encoder's frame grid: re-analysed with the MP3 filterbank at granule "
                    f"offset {grid.offset}, {grid.drop:.0%} fewer coefficients rise above the 16-bit noise floor than at "
                    f"the neighbouring offsets (z {grid.z:.1f}). Genuine lossless audio has no such grid "
                    f"(z below 2), whatever its cutoff ({cutoff_khz:.1f} kHz here)."
                )
                confidence = 0.95
            elif (
                grid is not None and grid.z >= GRID_SUSPICIOUS_Z
                and band_limited_cliff and verdict_category == VerdictCategory.SUSPICIOUS
            ):
                # A LAME-range cliff and a faint grid point the same way: a quiet 256k transcode.
                verdict_category = VerdictCategory.FAKE
                verdict_text = f"Fake {lossless_label} (Transcoded from ~{est_bitrate}k MP3)"
                explanation = (
                    f"Gentle brickwall at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz), inside LAME's 256-320k "
                    f"lowpass range, and a faint MP3 frame grid at granule offset {grid.offset} (z {grid.z:.1f}; "
                    f"genuine lossless stays below 2). Together they point to a quiet MP3 transcode."
                )
                confidence = 0.85
            elif grid is not None and grid.z >= GRID_SUSPICIOUS_Z and verdict_category == VerdictCategory.GENUINE:
                verdict_category = VerdictCategory.SUSPICIOUS
                verdict_text = f"Suspicious {lossless_label} (Faint MP3 Grid)"
                explanation = (
                    f"A faint MP3 frame grid at granule offset {grid.offset} (z {grid.z:.1f}; genuine lossless stays "
                    f"below 2, most MP3 transcodes score above 6). Quiet material decoded from a high-bitrate MP3 can "
                    f"look like this. Spectrum: {explanation}"
                )
                confidence = 0.6

            # The same test on the AAC filterbank follows the MP3 grid's rules.
            if aac is not None:
                aac_where = (
                    f"frame offset {aac.offset} ({'KBD' if aac.shape == 'kbd' else 'sine'} window, z {aac.z:.1f})"
                )
            if aac is not None and aac.z >= GRID_FAKE_Z and verdict_category != VerdictCategory.FAKE:
                verdict_category = VerdictCategory.FAKE
                verdict_text = f"Fake {lossless_label} (Transcoded from AAC)"
                explanation = (
                    f"The audio carries an AAC encoder's frame grid: re-analysed with the AAC MDCT at {aac_where}, "
                    f"{aac.drop:.0%} fewer coefficients rise above the 16-bit noise floor than at the neighbouring "
                    f"offsets. Genuine lossless audio has no such grid (z below 2), whatever its cutoff "
                    f"({cutoff_khz:.1f} kHz here)."
                )
                confidence = 0.95
            elif (
                aac is not None and aac.z >= GRID_SUSPICIOUS_Z
                and band_limited_cliff and verdict_category == VerdictCategory.SUSPICIOUS
            ):
                # A lossy-range cliff and a faint AAC grid point the same way: a quiet AAC transcode.
                verdict_category = VerdictCategory.FAKE
                verdict_text = f"Fake {lossless_label} (Transcoded from AAC)"
                explanation = (
                    f"Gentle brickwall at {cutoff_khz:.1f} kHz (slope {max_slope:.0f} dB/kHz), where lossy encoders "
                    f"put their lowpass, and a faint AAC frame grid at {aac_where}; genuine lossless stays below 2. "
                    f"Together they point to a quiet AAC transcode."
                )
                confidence = 0.85
            elif aac is not None and aac.z >= GRID_SUSPICIOUS_Z and verdict_category == VerdictCategory.GENUINE:
                verdict_category = VerdictCategory.SUSPICIOUS
                verdict_text = f"Suspicious {lossless_label} (Faint AAC Grid)"
                explanation = (
                    f"A faint AAC frame grid at {aac_where}; genuine lossless stays below 2, most AAC transcodes "
                    f"score above 20. Quiet material decoded from an AAC file can look like this. "
                    f"Spectrum: {explanation}"
                )
                confidence = 0.6

        else:
            # Container is Lossy (MP3, AAC, OGG, Opus)
            # LAME VBR zeroes sfb21 on quiet material even at V0, giving a 16.0 kHz cliff that a
            # genuine encode and an upscale share; it is not upscaling evidence on its own.
            vbr_sfb21 = is_vbr and has_brickwall and _is_sfb21_cliff(cutoff_hz)
            vbr_sfb21_p50 = is_vbr and _is_sfb21_cliff(bw_p50)
            vbr_note = (
                f" The {cutoff_khz:.1f} kHz cliff is LAME's VBR sfb21 cutoff on quiet material, which a genuine "
                f"VBR encode also shows, so it is not treated as upscaling evidence."
                if vbr_sfb21 else ""
            )
            # LAME CBR lowpass lands at ~19.3-19.7 kHz for 256k and ~20.0-20.7 kHz for 320k, so a
            # CBR file cut well below that came from a lower-bitrate source. VBR and unknown-mode
            # files keep the looser limits because other encoders pick their own lowpass.
            limit_320 = 19800 if is_cbr else 19400
            if nominal_kbps >= 300:
                if has_brickwall and cutoff_hz <= 16800 and not vbr_sfb21:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = "Upscaled MP3 (Fake 320k from ~128k)"
                    explanation = f"Nominal 320 kbps file has a ~128 kbps cutoff ({cutoff_khz:.1f} kHz). Wastes file size."
                    confidence = 0.96
                elif (
                    is_mp3_container and is_cbr and has_brickwall and sample_rate == 44100
                    and LAME_EMPTIED_CLIFF_HZ[0] <= cutoff_hz <= LAME_EMPTIED_CLIFF_HZ[1]
                ):
                    verdict_category = VerdictCategory.SUSPICIOUS
                    verdict_text = f"Suspicious 320 kbps ({cutoff_khz:.1f} kHz Cliff)"
                    explanation = (
                        f"Cutoff at {cutoff_khz:.1f} kHz does not reach standard 320 kbps range (~20 kHz). It may come from "
                        f"a lower-bitrate source, but LAME also leaves this cliff in a genuine 320 kbps encode of a "
                        f"recording with weak treble, and no earlier encode's quantiser lattice was found."
                    )
                    confidence = 0.6
                elif has_brickwall and cutoff_hz <= limit_320 and not vbr_sfb21:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled MP3 (Fake 320k from ~{min(est_bitrate, 256)}k)"
                    explanation = f"Cutoff at {cutoff_khz:.1f} kHz does not reach standard 320 kbps range (~20 kHz)."
                    confidence = 0.88
                    if is_mp3_container:
                        explanation += (
                            " LAME can also leave such a cliff in a genuine 320 kbps encode of a recording with weak treble."
                        )
                        confidence = 0.75
                        lattice_may_confirm = True
                        high_cliff_only = is_cbr and sample_rate == 44100 and cutoff_hz > LAME_EMPTIED_CLIFF_HZ[1]
                elif bw_p50 is not None and bw_p50 <= 17500 and slope_p50 >= 35.0 and not vbr_sfb21_p50:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = "Upscaled MP3 (Fake 320k from ~170-220k VBR)"
                    explanation = (
                        f"Median active spectrum has a sharp {bw_p50/1000.0:.1f} kHz sfb21 cutoff (slope {slope_p50:.0f} dB/kHz) "
                        f"characteristic of a lower-bitrate VBR/MP3 source re-encoded to 320 kbps. LAME can also leave "
                        f"it in a genuine 320 kbps encode of a recording with very weak treble."
                    )
                    # Known-genuine LAME 3.97-3.100 encodes of weak-treble sources show it too (see ALBUM_GENUINE_SHARE).
                    confidence = 0.75
                    median_cliff_only = lattice_may_confirm = is_mp3_container  # the lattice can only confirm MP3s
                else:
                    verdict_category = VerdictCategory.GENUINE
                    verdict_text = "Genuine 320 kbps"
                    explanation = f"Spectrum reaches {cutoff_khz:.1f} kHz, fully consistent with genuine 320 kbps encoding." + vbr_note
                    # No surer than the other genuine MP3 paths: Upscales from misaligned library MP3s pass here (ticket 26).
                    confidence = 0.80 if vbr_sfb21 else 0.90
            elif nominal_kbps >= 220:
                # 224k CBR has a lower LAME lowpass (~19.2 kHz) than 256k, so it gets a looser limit.
                limit_256 = 19000 if nominal_kbps >= 240 else 18000
                if has_brickwall and cutoff_hz <= 16800 and not vbr_sfb21:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = "Upscaled MP3 (Fake 256k from ~128k)"
                    explanation = f"Cutoff at {cutoff_khz:.1f} kHz indicates upscaling from low-bitrate source."
                    confidence = 0.90
                elif is_cbr and has_brickwall and cutoff_hz <= limit_256:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled MP3 (Fake {int(nominal_kbps)}k from ~{est_bitrate}k)"
                    explanation = (
                        f"Constant-bitrate {int(nominal_kbps)} kbps file with a brickwall at {cutoff_khz:.1f} kHz; an encoder at this "
                        f"bitrate keeps content to ~{limit_256/1000.0 + 0.4:.1f} kHz or more, so the audio came from a lower-bitrate source."
                    )
                    # As unsure as the 320k cliff: a genuine 256k encode of weak treble cuts as low (Mertens, 18.84 kHz).
                    confidence = 0.75
                else:
                    verdict_category = VerdictCategory.GENUINE
                    verdict_text = f"Genuine ~{int(nominal_kbps)} kbps"
                    explanation = f"Cutoff at {cutoff_khz:.1f} kHz matches ~{int(nominal_kbps)} kbps profile." + vbr_note
                    confidence = 0.80 if vbr_sfb21 else 0.88
            else:
                expected_cutoff = 16000 if nominal_kbps <= 140 else 18500
                if has_brickwall and cutoff_hz <= 15500 and nominal_kbps >= 170:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled Lossy (Fake {int(nominal_kbps)}k from ~{est_bitrate}k)"
                    explanation = f"Cutoff at {cutoff_khz:.1f} kHz is below expected ~18.5 kHz for {int(nominal_kbps)} kbps."
                    confidence = 0.86
                elif (
                    is_vbr
                    and has_brickwall
                    and VBR_128K_LOWPASS_HZ[0] < cutoff_hz <= VBR_128K_LOWPASS_HZ[1]
                    and nominal_kbps >= VBR_128K_MIN_KBPS
                    and holes().ref_cells >= HOLE_MIN_CELLS
                    and holes().ref_holes_pct >= VBR_128K_MIN_REF_HOLES
                ):
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled MP3 (Fake {int(nominal_kbps)}k VBR from ~128k)"
                    explanation = (
                        f"VBR file at {int(nominal_kbps)} kbps with a brickwall at {cutoff_khz:.1f} kHz, LAME's 128 kbps "
                        f"lowpass, and {holes().ref_holes_pct:.1f}% of 12-16 kHz cells are codec holes. A genuine VBR "
                        f"encode with that lowpass stays near 150 kbps or below, so the audio came from a ~128 kbps MP3."
                    )
                    confidence = 0.88
                elif (
                    is_cbr
                    and nominal_kbps >= 170
                    and bw_p50 is not None
                    and bw_p50 <= 15600
                    and slope_p50 >= 30.0
                    and holes().ref_cells >= HOLE_MIN_CELLS
                    and holes().ref_holes_pct >= 3.5
                ):
                    # The loudest frames reach the 16 kHz sfb21 edge, but the median frame stops at a
                    # <=128k lowpass and the 12-16 kHz band is riddled with the source's holes.
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled Lossy (Fake {int(nominal_kbps)}k from ~96-128k)"
                    explanation = (
                        f"Median active spectrum stops at {bw_p50/1000.0:.1f} kHz (slope {slope_p50:.0f} dB/kHz) and "
                        f"{holes().ref_holes_pct:.1f}% of 12-16 kHz cells are codec holes, far more than a genuine "
                        f"{int(nominal_kbps)} kbps encode leaves. The audio came from a ~96-128 kbps source."
                    )
                    confidence = 0.82
                elif has_brickwall and cutoff_hz <= 12000 and nominal_kbps > 96 and is_vbr:
                    # A VBR encoder drops a near-empty band above narrow-band music (a 78 rpm
                    # transfer whose hiss ends at ~10 kHz), so the cliff alone doesn't prove a
                    # low-bitrate source here.
                    verdict_category = VerdictCategory.SUSPICIOUS
                    verdict_text = f"Suspicious Lossy (~{int(nominal_kbps)}k VBR, cutoff {cutoff_khz:.1f} kHz)"
                    explanation = (
                        f"Brickwall at {cutoff_khz:.1f} kHz in a VBR file. Could be a ~64k source re-encoded, or a VBR "
                        f"encoder dropping the empty band above narrow-band (historic / band-limited) music."
                    )
                    confidence = 0.6
                elif has_brickwall and cutoff_hz <= 12000 and nominal_kbps > 96:
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = f"Upscaled Lossy (Fake {int(nominal_kbps)}k from ~64k)"
                    explanation = f"Cutoff at {cutoff_khz:.1f} kHz is below expected {expected_cutoff/1000:.1f} kHz."
                    confidence = 0.85
                else:
                    verdict_category = VerdictCategory.GENUINE
                    verdict_text = f"Genuine {int(nominal_kbps)} kbps"
                    explanation = f"Detected cutoff {cutoff_khz:.1f} kHz is appropriate for {int(nominal_kbps)} kbps."
                    confidence = 0.90

            # An Upscale's last encode still holds the earlier, coarser encode's quantiser lattice
            # whatever its cutoff. Too few bands or a low hit is no information: excerpts and
            # resampled sources misalign the two grids. Fakes resting on a cliff that LAME can leave
            # itself are scanned too: the lattice proves them, and the album step may soften the rest.
            if is_mp3_container and (verdict_category != VerdictCategory.FAKE or lattice_may_confirm):
                lattice = _mp3_lattice(stereo or [], sample_rate, mode)
                if (
                    lattice is not None
                    and lattice.eligible >= LATTICE_MIN_ELIGIBLE
                    and lattice.hit >= LATTICE_FAKE_HIT
                ):
                    verdict_category = VerdictCategory.FAKE
                    verdict_text = "Upscaled MP3 (re-encoded from a coarser MP3)"
                    explanation = (
                        f"In {lattice.hit:.0%} of {lattice.eligible} measurable bands, the values of this MP3's own "
                        f"encode also sit on a coarser quantiser lattice that an earlier MP3 encode left (genuine "
                        f"encodes stay below 4 %). The audio was decoded from a lower-quality MP3 and encoded "
                        f"again, whatever its cutoff ({cutoff_khz:.1f} kHz here)."
                    )
                    confidence = 0.92
                    median_cliff_only = high_cliff_only = False

        # Three windows can leave the veto's hole evidence on a knife edge; on the early-digital
        # library masters 3 more windows settle most of them the way a deep scan does. A FAKE
        # verdict is never re-opened (more windows must not clear a transcode).
        if (
            mode == "fast"
            and window_fractions is None
            and verdict_category != VerdictCategory.FAKE
            and is_lossless
            and has_brickwall
            and 19800 < cutoff_hz <= 20850
            and _hole_bound_borderline(holes())
        ):
            wider = _evaluate_track(track_info, mode, ESCALATED_WINDOW_FRACTIONS)
            if wider.verdict_category != VerdictCategory.ERROR:
                wider.explanation += (
                    f" (Fast scan widened to {len(ESCALATED_WINDOW_FRACTIONS)} windows: the hole "
                    f"measurement on 3 was borderline.)"
                )
                return wider

        return AnalysisResult(
            track_info=track_info,
            detected_cutoff_hz=cutoff_hz,
            nyquist_hz=nyquist,
            estimated_bitrate_kbps=est_bitrate,
            confidence=confidence,
            verdict_text=verdict_text,
            verdict_category=verdict_category,
            explanation=explanation,
            scan_mode=mode,
            spectrogram=spec_data,
            has_brickwall=has_brickwall,
            cliff_slope_db_per_khz=max_slope,
            mp3_grid_z=grid.z if grid is not None else None,
            mp3_grid_offset=grid.offset if grid is not None else None,
            aac_grid_z=aac.z if aac is not None else None,
            aac_grid_offset=aac.offset if aac is not None else None,
            aac_grid_shape=aac.shape if aac is not None else None,
            lattice_hit=lattice.hit if lattice is not None else None,
            lattice_eligible=lattice.eligible if lattice is not None else None,
            median_cliff_only=median_cliff_only,
            high_cliff_only=high_cliff_only,
        )

    except Exception as e:
        logger.exception(f"Error evaluating {track_info.file_name}: {e}")
        return AnalysisResult(
            track_info=track_info,
            detected_cutoff_hz=0.0,
            nyquist_hz=track_info.sample_rate / 2.0,
            estimated_bitrate_kbps=0,
            confidence=0.0,
            verdict_text="Error Analyzing Track",
            verdict_category=VerdictCategory.ERROR,
            explanation=str(e),
            scan_mode=mode,
            error_message=str(e)
        )


# LAME 3.97-3.100 can leave the band above 16 kHz empty where the recording is faint there, so a genuine
# 320k encode of a weak-treble recording can show the median cliff too (wayfinder ticket "Check whether
# older LAME versions leave a 16 kHz cliff at 320 kbps"). 18 of the 61 library tracks it flags sit alone
# in albums that are otherwise Genuine 320 kbps, and no per-file feature we measured tells them from real
# Upscales. Such a track is Suspicious when at least this share of the album's other tracks is Genuine.
# The same goes for a cliff at 19.4-19.8 kHz, where genuine encodes and V0/256k Upscales overlap.
ALBUM_GENUINE_SHARE = 0.6


def _soften_lone_cliffs(tracks: List[AnalysisResult]) -> None:
    """Turns Fakes that rest only on a median or 19.4-19.8 kHz cliff Suspicious in a Genuine 320 kbps album."""
    def vouches(t: AnalysisResult) -> bool:
        return (
            t.track_info.container == "MP3"
            and t.verdict_category == VerdictCategory.GENUINE
            and (t.track_info.nominal_bitrate_kbps or 0) >= 300
        )

    genuine = sum(1 for t in tracks if vouches(t))
    others = len(tracks) - 1
    if genuine < others * ALBUM_GENUINE_SHARE:
        return
    for t in tracks:
        if (t.median_cliff_only or t.high_cliff_only) and t.verdict_category == VerdictCategory.FAKE:
            cliff = "Median" if t.median_cliff_only else f"{t.detected_cutoff_hz / 1000.0:.1f} kHz"
            t.verdict_category = VerdictCategory.SUSPICIOUS
            t.verdict_text = f"Suspicious 320 kbps ({cliff} Cliff)"
            t.confidence = 0.6
            t.explanation += (
                f" But {genuine} of the {others} other tracks in this album are genuine 320 kbps, and no earlier "
                f"encode's quantiser lattice was found, so this may be one track from a lossy source or an "
                f"encoder that dropped the top band."
            )


def apply_album_consistency(results: List[AnalysisResult]) -> None:
    """
    Cross-checks tracks within the same folder. If the majority of an album
    is confirmed Genuine Lossless, any suspicious track on the same album without
    an encoder brickwall cliff is confirmed Genuine Lossless (Acoustic / Warm Master).
    Confirmed FAKE tracks or tracks with detected brickwall cliffs are never overridden.

    One kind of FAKE is softened to Suspicious, never to Genuine: a 320k MP3 that rests only on its
    median-spectrum cliff or on a 19.4-19.8 kHz cliff, in an album whose other tracks are mostly
    Genuine 320 kbps.
    """
    folders: dict = {}
    for r in results:
        folder = r.track_info.file_path.parent
        folders.setdefault(folder, []).append(r)

    for folder, tracks in folders.items():
        if len(tracks) < 3:
            continue

        _soften_lone_cliffs(tracks)

        genuine_lossless_count = sum(
            1 for t in tracks
            if t.track_info.is_lossless and t.verdict_category == VerdictCategory.GENUINE and t.detected_cutoff_hz >= 20000
        )

        # Only rescue uncertain SUSPICIOUS tracks without brickwall cliffs when >= 60% of the album is confirmed Genuine Lossless
        if genuine_lossless_count >= max(2, len(tracks) * 0.6):
            for t in tracks:
                if (
                    t.track_info.is_lossless
                    and t.verdict_category == VerdictCategory.SUSPICIOUS
                    and t.detected_cutoff_hz > 0  # silent/inconclusive tracks have nothing to confirm
                    and not t.has_brickwall
                    and t.cliff_slope_db_per_khz < 20.0
                    # a faint MP3 or AAC grid is evidence about this track, which companions can't outvote
                    and (t.mp3_grid_z is None or t.mp3_grid_z < GRID_SUSPICIOUS_Z)
                    and (t.aac_grid_z is None or t.aac_grid_z < GRID_SUSPICIOUS_Z)
                ):
                    t.verdict_category = VerdictCategory.GENUINE
                    t.verdict_text = "Genuine Lossless (Acoustic / Warm Master)"
                    t.confidence = 0.85  # the warm-master path's own value, not the Suspicious one it replaces
                    t.explanation = (
                        f"Natural musical roll-off at {t.detected_cutoff_hz/1000.0:.1f} kHz without an MP3 brickwall cliff. "
                        f"Confirmed authentic CD lossless by companion tracks in album '{folder.name}'."
                    )
