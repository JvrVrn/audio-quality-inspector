"""Throwaway check for the wayfinder ticket "Prototype the AAC-grid variant": does noise-shaped
dither (as some rippers and converters apply when writing 16-bit) hide the AAC grid?

Decodes AAC .m4a files to float with the app's fast-mode stereo windows, then quantises them to
16 bits three ways: plain rounding, TPDF dither (what build_corpus.py does) and TPDF with
5-tap E-weighted error-feedback noise shaping (Lipshitz/Wannamaker), and runs the budget AAC
grid scan (budget4: mid-channel search 1 frame, confirm 2 frames) on each.

  .venv/Scripts/python.exe tests/proto_aac_grid_dither.py file1.m4a file2.m4a ...
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import proto_aac_grid as P  # noqa: E402
from core.decoder import StereoWindow, decode_audio  # noqa: E402

LSB = 1.0 / 32767.0
EW = np.array([2.033, -2.165, 1.959, -1.590, 0.6149])  # E-weighted noise-shaping filter


def quantise(x: np.ndarray, how: str, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if how == "round":
        return np.round(x / LSB) * LSB
    tpdf = (rng.random(x.shape) - rng.random(x.shape)) * LSB
    if how == "tpdf":
        return np.round((x + tpdf) / LSB) * LSB
    # error feedback: y = Q(x - sum h_i e[n-i] + d), e = y - (x - sum h_i e[n-i])
    out = np.empty_like(x)
    for c in range(x.shape[0]):
        e = np.zeros(len(EW))
        xc, dc, oc = x[c], tpdf[c], out[c]
        for n in range(len(xc)):
            v = xc[n] - EW @ e
            y = round((v + dc[n]) / LSB) * LSB
            oc[n] = y
            e[1:] = e[:-1]
            e[0] = y - v
    return out


def main() -> None:
    for f in sys.argv[1:]:
        st: list = []
        _, sr, _ = decode_audio(Path(f), mode="fast", stereo_out=st)
        row = [Path(f).name]
        for how in ("round", "tpdf", "shaped"):
            # only the part the scan looks at needs quantising: the picked stretch of each window
            q = []
            for w in st:
                x = np.asarray(w.samples, dtype=np.float64)
                need = 3 * P.N + P.FRAME
                s, _ = P.pick_stretch(x.astype(np.float32), need - P.FRAME)
                seg = x[:, s:s + need]
                q.append(StereoWindow(start=w.start + s, samples=quantise(seg, how).astype(np.float32)))
            r = P.budget4(q, sr, 1, 2, 3)
            row.append(f"{how}: z {r.get('c_z')} {r.get('c_shape')}@{r.get('c_off')}")
        print(" | ".join(row), flush=True)


if __name__ == "__main__":
    main()
