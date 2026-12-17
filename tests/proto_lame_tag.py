"""Throwaway prototype for the wayfinder ticket "What the LAME tag's lowpass tells us about library MP3s".

Reads the Xing/Info + LAME extension tag (and VBRI) of MP3 files straight from the bytes, so it also sees
tags that mutagen skips (mutagen only parses the extension when the encoder string starts "LAME"/"L3.99").

    python tests/proto_lame_tag.py FILE_OR_DIR ...           # print one row per file
    python tests/proto_lame_tag.py --csv out.csv FILE_OR_DIR  # also write a CSV

Never in core/.
"""
from __future__ import annotations

import argparse
import csv
import os
import struct
import sys
from pathlib import Path

BITRATES = {  # (mpeg1?, layer3) kbps by index
    True: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    False: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}
VBR_METHODS = {0: "unknown", 1: "cbr", 2: "abr", 3: "vbr-rh", 4: "vbr-mtrh", 5: "vbr-rh", 6: "vbr", 8: "cbr-2pass", 9: "abr-2pass"}


def _crc16_arc(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def _parse_header(h: bytes):
    if len(h) < 4 or h[0] != 0xFF or (h[1] & 0xE0) != 0xE0:
        return None
    ver = (h[1] >> 3) & 3
    layer = (h[1] >> 1) & 3
    br_i = h[2] >> 4
    sr_i = (h[2] >> 2) & 3
    if ver == 1 or layer != 1 or br_i in (0, 15) or sr_i == 3:  # layer III only, no free format
        return None
    mpeg1 = ver == 3
    sr = RATES[ver][sr_i]
    br = BITRATES[mpeg1][br_i]
    pad = (h[2] >> 1) & 1
    size = (144 if mpeg1 else 72) * br * 1000 // sr + pad
    mono = (h[3] >> 6) == 3
    side = (17 if mono else 32) if mpeg1 else (9 if mono else 17)
    return dict(mpeg1=mpeg1, sr=sr, br=br, size=size, mono=mono, side=side)


def _first_frame(buf: bytes, start: int):
    i = start
    while True:
        i = buf.find(b"\xff", i)
        if i < 0 or i + 4 > len(buf):
            return None, None
        hd = _parse_header(buf[i:i + 4])
        if hd:
            nxt = i + hd["size"]
            if nxt + 4 > len(buf) or _parse_header(buf[nxt:nxt + 4]):
                return i, hd
        i += 1


def read_tag(path: str | os.PathLike) -> dict:
    """Return the first frame's Xing/Info/LAME or VBRI fields. Missing fields are ''."""
    with open(path, "rb") as f:
        head = f.read(10)
        start = 0
        if head[:3] == b"ID3":
            start = 10 + ((head[6] << 21) | (head[7] << 14) | (head[8] << 7) | head[9])
            if head[5] & 0x10:
                start += 10
        f.seek(start)
        buf = f.read(64 * 1024)
    out = dict(header="none", encoder="", lame_ext=False, vbr_method="", lowpass_hz="", preset="",
               abr_kbps="", delay="", padding="", tag_crc_ok="", frame_kbps="", sr="", channels="")
    pos, hd = _first_frame(buf, 0)
    if pos is None:
        out["header"] = "no-frame"
        return out
    out.update(frame_kbps=hd["br"], sr=hd["sr"], channels=1 if hd["mono"] else 2)
    frame = buf[pos:pos + max(hd["size"], 200)]
    x = 4 + hd["side"]
    if frame[x:x + 4] in (b"Xing", b"Info"):
        out["header"] = frame[x:x + 4].decode()
        flags = struct.unpack(">I", frame[x + 4:x + 8])[0]
        p = x + 8 + 4 * bool(flags & 1) + 4 * bool(flags & 2) + 100 * bool(flags & 4) + 4 * bool(flags & 8)
        tag = frame[p:p + 36]
        if len(tag) == 36:
            enc = tag[:9]
            raw = enc.split(b"\x00")[0]
            out["encoder"] = "".join(chr(c) if 32 <= c < 127 else f"\\x{c:02x}" for c in raw).strip()
            # The LAME extension is valid when its CRC (CRC-16/ARC over the frame up to the CRC field) matches.
            crc_ok = struct.unpack(">H", tag[34:36])[0] == _crc16_arc(frame[:p + 34])
            out["tag_crc_ok"] = crc_ok
            if crc_ok:
                out["lame_ext"] = True
                out["vbr_method"] = VBR_METHODS.get(tag[9] & 0x0F, str(tag[9] & 0x0F))
                out["lowpass_hz"] = tag[10] * 100
                out["abr_kbps"] = tag[20]
                d = tag[21:24]
                out["delay"] = (d[0] << 4) | (d[1] >> 4)
                out["padding"] = ((d[1] & 0x0F) << 8) | d[2]
                out["preset"] = struct.unpack(">H", tag[26:28])[0] & 0x7FF
    elif frame[36:40] == b"VBRI":
        out["header"] = "VBRI"
    return out


def iter_mp3(paths):
    for p in paths:
        p = Path(p)
        if p.is_dir():
            yield from sorted(q for q in p.rglob("*.mp3"))
        else:
            yield p


def _measure_one(path: str) -> dict:
    """Tag fields plus the current fast-mode verdict and Cutoff (needs the repo's core/)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from core.analyzer import evaluate_track
    from core.metadata import get_track_info
    out = {"file": path}
    try:
        out.update(read_tag(path))
    except OSError as e:
        out["header"] = f"error {e}"
    r = evaluate_track(get_track_info(path), mode="fast")
    out.update(cutoff_khz=round(r.detected_cutoff_hz / 1000, 2), brickwall=r.has_brickwall,
               slope=round(r.cliff_slope_db_per_khz, 1), category=r.verdict_category.value,
               verdict=r.verdict_text, nominal_kbps=r.track_info.nominal_bitrate_kbps,
               duration_s=round(r.track_info.duration_seconds, 1))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--csv")
    ap.add_argument("--measure", help="text file with one MP3 path per line: add the fast-mode verdict and Cutoff")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    if a.measure:
        from concurrent.futures import ProcessPoolExecutor
        paths = [ln.strip() for ln in open(a.measure, encoding="utf-8") if ln.strip()]
        with ProcessPoolExecutor(a.workers) as ex:
            rows = []
            for i, r in enumerate(ex.map(_measure_one, paths, chunksize=2), 1):
                rows.append(r)
                print(f"{i}/{len(paths)}", r.get("encoder"), r.get("lowpass_hz"), r.get("cutoff_khz"), r.get("verdict"),
                      flush=True)
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(rows)
        return 0
    rows = []
    for p in iter_mp3(a.paths):
        try:
            r = read_tag(p)
        except OSError as e:
            r = dict(header=f"error {e}")
        r = {"file": str(p), **r}
        rows.append(r)
        print(r["file"], r.get("header"), r.get("encoder"), r.get("vbr_method"), r.get("lowpass_hz"),
              r.get("tag_crc_ok"), sep=" | ")
    if a.csv and rows:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
