import sys
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

# Add parent directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.metadata import get_track_info
from core.analyzer import evaluate_track
from core.models import VerdictCategory


def generate_synthetic_audio(sample_rate=44100, duration=3.0, cutoff_hz=None):
    """Generates synthetic audio with rich harmonic content, optionally low-passed."""
    n_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    
    # Fundamental + rich harmonics
    sig = np.zeros(n_samples)
    for freq in [220, 440, 880, 1760, 3520, 7040, 10000, 14000, 18000, 21000]:
        if freq < sample_rate / 2:
            sig += 0.1 * np.sin(2 * np.pi * freq * t)
            
    # Add colored noise
    noise = np.random.normal(0, 0.05, n_samples)
    audio = sig + noise
    
    # Apply brickwall low-pass filter if cutoff specified
    if cutoff_hz and cutoff_hz < sample_rate / 2:
        sos = signal.butter(12, cutoff_hz, btype='lowpass', fs=sample_rate, output='sos')
        audio = signal.sosfilt(sos, audio)
        
    # Normalize
    audio = audio / np.max(np.abs(audio)) * 0.9
    return audio.astype(np.float32)


def run_tests():
    test_dir = Path(__file__).resolve().parent / "test_samples"
    test_dir.mkdir(exist_ok=True)
    
    sr = 44100
    
    # 1. Genuine Lossless (full spectrum up to 22.05 kHz)
    gen_audio = generate_synthetic_audio(sample_rate=sr, duration=4.0, cutoff_hz=None)
    gen_file = test_dir / "genuine_lossless.wav"
    sf.write(str(gen_file), gen_audio, sr)
    
    # 2. Fake Lossless (brickwall filtered at 15.5 kHz like 128k MP3 transcode)
    fake_audio = generate_synthetic_audio(sample_rate=sr, duration=4.0, cutoff_hz=15500)
    fake_file = test_dir / "fake_flac_from_128k.wav"
    sf.write(str(fake_file), fake_audio, sr)
    
    print("\n--- Testing Genuine Lossless File ---")
    info1 = get_track_info(gen_file)
    res1 = evaluate_track(info1, mode="deep")
    print(f"File: {gen_file.name}")
    print(f"Detected Cutoff: {res1.detected_cutoff_hz:.1f} Hz")
    print(f"Verdict: {res1.verdict_text} ({res1.verdict_category})")
    print(f"Explanation: {res1.explanation}")
    assert res1.verdict_category == VerdictCategory.GENUINE, f"Expected genuine, got {res1.verdict_category}"

    print("\n--- Testing Fake Lossless File (15.5 kHz cutoff) ---")
    info2 = get_track_info(fake_file)
    res2 = evaluate_track(info2, mode="deep")
    print(f"File: {fake_file.name}")
    print(f"Detected Cutoff: {res2.detected_cutoff_hz:.1f} Hz")
    print(f"Verdict: {res2.verdict_text} ({res2.verdict_category})")
    print(f"Explanation: {res2.explanation}")
    assert res2.verdict_category == VerdictCategory.FAKE, f"Expected fake, got {res2.verdict_category}"

    print("\n[SUCCESS] DSP Cutoff and Verdict logic verified successfully!")


if __name__ == "__main__":
    run_tests()
