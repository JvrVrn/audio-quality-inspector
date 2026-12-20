from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, Any
import numpy as np


class VerdictCategory(str, Enum):
    GENUINE = "genuine"
    FAKE = "fake"
    SUSPICIOUS = "suspicious"
    ERROR = "error"


@dataclass
class TrackInfo:
    file_path: Path
    file_name: str
    container: str
    file_size_bytes: int
    duration_seconds: float
    sample_rate: int
    channels: int
    bit_depth: Optional[int] = None
    nominal_bitrate_kbps: Optional[float] = None
    is_lossless: bool = False
    # MP3 only: "CBR", "VBR" or "ABR" from the Xing/LAME header; None when unknown or not MP3
    bitrate_mode: Optional[str] = None

    @property
    def file_size_mb(self) -> float:
        return self.file_size_bytes / (1024 * 1024)

    @property
    def duration_formatted(self) -> str:
        minutes = int(self.duration_seconds // 60)
        seconds = int(self.duration_seconds % 60)
        return f"{minutes:02d}:{seconds:02d}"


@dataclass
class SpectrogramData:
    frequencies: np.ndarray  # 1D array of freq bins (Hz)
    times: np.ndarray        # 1D array of time points (seconds)
    spec_db: np.ndarray      # 2D array of magnitudes in dB
    sample_rate: int
    cutoff_hz: float


@dataclass
class AnalysisResult:
    track_info: TrackInfo
    detected_cutoff_hz: float
    nyquist_hz: float
    estimated_bitrate_kbps: int
    confidence: float
    verdict_text: str
    verdict_category: VerdictCategory
    explanation: str
    scan_mode: str  # "fast" or "deep"
    spectrogram: Optional[SpectrogramData] = None
    error_message: Optional[str] = None
    has_brickwall: bool = False
    cliff_slope_db_per_khz: float = 0.0
    # MP3 Grid Contrast (lossless containers only): robust z of the best granule offset, and that
    # offset (0..575). None when not measured or inconclusive.
    mp3_grid_z: Optional[float] = None
    mp3_grid_offset: Optional[int] = None
    # AAC Grid Contrast (lossless containers only): robust z of the best frame offset, that offset
    # (0..1023) and its window shape ("sine" or "kbd"). None when not measured or inconclusive; not
    # measured when the MP3 grid already proved a transcode.
    aac_grid_z: Optional[float] = None
    aac_grid_offset: Optional[int] = None
    aac_grid_shape: Optional[str] = None
    # Requantisation lattice (MP3 containers only): share of eligible bands whose values also sit
    # on an earlier, coarser MP3 lattice, and how many bands were eligible. None when not measured
    # (the verdict was already Fake through a cutoff LAME doesn't leave itself, or the sample rate
    # isn't 32/44.1/48 kHz).
    lattice_hit: Optional[float] = None
    lattice_eligible: Optional[int] = None
    # True for a 320k MP3 that is Fake only through its median-spectrum cliff, without the lattice's
    # support. apply_album_consistency may turn such a verdict Suspicious.
    median_cliff_only: bool = False
    # The same for a 44.1 kHz CBR 320 MP3 that is Fake only through a cliff at 19.4-19.8 kHz.
    high_cliff_only: bool = False
