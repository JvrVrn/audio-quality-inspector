"""Throwaway: full-track spectrogram sheets (10-22 kHz + loudness) of the p50-branch library Fakes
and four known references. Reads the share, never writes to it.   python tests/proto_p50_spectrograms.py OUT_DIR"""
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core.decoder import decode_audio  # noqa: E402
from proto_p50_branch import HERE, MUSIC, TABLE  # noqa: E402

out = Path(sys.argv[1])
H = HERE / "test_samples/corpus_holdout"
files = [(f"REF {p}", H / p) for p in (
    "genuine_mp3/ambient_garbarek_hilliard_cbr320.mp3", "fake_mp3/realmp3_blade192_gabriel_to320.mp3",
    "fake_mp3/electronic_skrillex_160to320.mp3", "_sources/mp3_320nohdr_live_ironmaiden.mp3")]
files += [(r["file"], MUSIC / r["file"]) for r in csv.DictReader(open(TABLE, encoding="utf-8"))
          if r["set"] == "share" and "170-220k" in r["verdict"]]
PER = 9
for s in range(0, len(files), PER):
    fig, axes = plt.subplots(6, 3, figsize=(21, 17), height_ratios=[4, 1] * 3)
    for k, (name, path) in enumerate(files[s:s + PER]):
        ax, al = axes[2 * (k // 3), k % 3], axes[2 * (k // 3) + 1, k % 3]
        x, sr, _ = decode_audio(path, mode="deep")
        hop = max(1024, len(x) // 1500)
        idx = np.arange(0, len(x) - 2048, hop)
        w = np.hanning(2048)
        p = np.abs(np.fft.rfft(np.stack([x[i:i + 2048] * w for i in idx]), axis=1)) ** 2 / (w.sum() / 2) ** 2
        f = np.fft.rfftfreq(2048, 1 / sr) / 1000
        t = idx / sr
        ax.pcolormesh(t, f[f >= 10], 10 * np.log10(p[:, f >= 10].T + 1e-16), vmin=-125, vmax=-60, cmap="magma", rasterized=True)
        ax.axhline(16.0, color="cyan", lw=.4), ax.axhline(18.8, color="lime", lw=.4)
        ax.set_title(name[-70:].replace("$", ""), fontsize=8)
        al.plot(t, 10 * np.log10(p[:, (f > .2) & (f < 10)].sum(axis=1) + 1e-12), lw=.5), al.set_xlim(0, t[-1]), al.set_ylim(-80, 0)
        print(name, flush=True)
    for a in axes.flat[2 * 0:]:
        if not a.has_data():
            a.axis("off")
    fig.tight_layout()
    fig.savefig(out / f"p50_sheet_{s // PER}.png", dpi=75)
    plt.close(fig)
