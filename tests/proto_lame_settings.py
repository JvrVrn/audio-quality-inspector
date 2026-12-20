"""Throwaway: which LAME settings made the library's 320k MP3s? Reads the LAME tag's quality, ATH, stereo and
preset fields of every file in 22-p50-branch-library.csv. The share is only read.
    python tests/proto_lame_settings.py OUT.csv"""
import csv
import struct
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from proto_lame_tag import _first_frame, read_tag  # noqa: E402

MUSIC = Path(r"\\100.118.202.2\home-server\media\music")
PREV = HERE.parent / ".scratch/analyzer-precision/assets/22-p50-branch-library.csv"


def settings(p: Path) -> dict:
    t = read_tag(p)
    out = dict(encoder=t["encoder"], header=t["header"], lame_ext=t["lame_ext"], lowpass=t["lowpass_hz"], preset=t["preset"])
    if not t["lame_ext"]:
        return out
    with open(p, "rb") as f:
        h = f.read(10)
        start = 10 + ((h[6] << 21) | (h[7] << 14) | (h[8] << 7) | h[9]) if h[:3] == b"ID3" else 0
        f.seek(start)
        buf = f.read(65536)
    pos, hd = _first_frame(buf, 0)
    fr = buf[pos:pos + 400]
    x = 4 + hd["side"]
    fl = struct.unpack(">I", fr[x + 4:x + 8])[0]
    q = x + 8 + 4 * bool(fl & 1) + 4 * bool(fl & 2) + 100 * bool(fl & 4)
    tag = fr[q + 4 * bool(fl & 8):][:36]
    out.update(quality=struct.unpack(">I", fr[q:q + 4])[0] if fl & 8 else "", ath=tag[19] & 15, flags=tag[19] >> 4,
               shaping=tag[24] & 3, stereo=(tag[24] >> 2) & 7, unwise=(tag[24] >> 5) & 1, srcrate=tag[24] >> 6)
    return out


if __name__ == "__main__":
    prev = list(csv.DictReader(open(PREV, encoding="utf-8")))

    def one(r):
        g = "fired" if "170-220k" in r["verdict"] else r["cat"]
        try:
            return dict(file=r["file"], group=g, **settings(MUSIC / r["file"]))
        except Exception as e:  # noqa: BLE001
            return dict(file=r["file"], group=g, error=repr(e)[:120])
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, prev))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(sys.argv[1], "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader(), w.writerows(rows)
    print("errors", sum("error" in r for r in rows))
    for g in ("fired", "genuine", "fake"):
        c = Counter(tuple(r.get(k) for k in ("encoder", "lowpass", "preset", "quality", "ath", "shaping", "stereo", "srcrate")) for r in rows if r["group"] == g)
        print("\n", g, sum(c.values()), "encoder lowpass preset quality ath shaping stereo srcrate")
        for k, n in c.most_common(25):
            print(n, *k)
