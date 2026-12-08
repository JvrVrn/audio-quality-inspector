import os
import sys
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.metadata import get_track_info
from core.analyzer import evaluate_track, apply_album_consistency
from core.models import VerdictCategory


def test_acoustic_album():
    test_dir = ROOT_DIR / "tests" / "test_samples" / "Violet_Simulated"
    test_dir.mkdir(exist_ok=True, parents=True)
    sr = 44100
    n = sr * 4
    t = np.linspace(0, 4, n, endpoint=False)

    # 1. Loud rock track (like "Lillian" / "Too Late") -> full harmonics up to 21kHz + noise
    rock_sig = np.zeros(n)
    for f in [440, 1000, 3000, 7000, 12000, 16000, 19000, 21000]:
        rock_sig += 0.1 * np.sin(2 * np.pi * f * t)
    rock_noise = np.random.normal(0, 0.05, n)
    rock_audio = (rock_sig + rock_noise).astype(np.float32)
    sf.write(str(test_dir / "02 Lillian.flac"), rock_audio, sr)

    # 2. Quiet acoustic / cello track (like "Look Away") -> gentle natural roll-off, no brickwall cliff, dither floor
    acoustic_sig = np.zeros(n)
    for f in [220, 440, 880, 1760, 3500, 7000]:
        acoustic_sig += 0.15 * np.sin(2 * np.pi * f * t)
    # Natural studio dither / microphone noise floor at -76 dB
    dither = np.random.normal(0, 0.00016, n)
    acoustic_audio = (acoustic_sig + dither).astype(np.float32)
    sf.write(str(test_dir / "04 Look Away.flac"), acoustic_audio, sr)

    # Analyze both
    info_rock = get_track_info(test_dir / "02 Lillian.flac")
    res_rock = evaluate_track(info_rock, mode="fast")

    info_acoustic = get_track_info(test_dir / "04 Look Away.flac")
    res_acoustic = evaluate_track(info_acoustic, mode="fast")

    results = [res_rock, res_acoustic]
    apply_album_consistency(results)

    print("\n--- Tested Simulated Album ---")
    print(f"Track 02 (Rock): {res_rock.verdict_text} ({res_rock.verdict_category.value})")
    print(f"Track 04 (Acoustic): {res_acoustic.verdict_text} ({res_acoustic.verdict_category.value})")
    print(f"Explanation: {res_acoustic.explanation}")

    assert res_rock.verdict_category == VerdictCategory.GENUINE, "Rock track must be Genuine"
    assert res_acoustic.verdict_category == VerdictCategory.GENUINE, "Acoustic track must be Genuine (NOT Fake)"
    print("\n[SUCCESS] Acoustic album test passed: no false positives on quiet tracks!")


if __name__ == "__main__":
    test_acoustic_album()
