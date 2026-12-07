"""Split a full-playlist mp3 into individual songs.

Spec:
    Example input: playlist_1.txt and song_1.mp3
    1. File name: Rock Xuyen Man Dem (normalized vietnamese for stability)
       Song name: Rock Xuyên Màn Đêm (uppercase the first letter, the name is
       the same in the input playlist)
       Same year: 2025
       Same album: Bức Tường 30 Năm

Playlist format (playlist_N.txt, paired with song_N.mp3):
    [album]: Bức Tường 30 Năm
    [year]: 2025
    [short_album]: 30 Năm        (optional, used in file name; default = album)
    [artist]: Bức Tường          (optional)

Output file name: <Title> - <Artist> - <Short Album>.mp3 (no accents),
e.g. "Rock Xuyen Man Dem - Buc Tuong - 30 Nam.mp3".

    [timestamp]:
    00:00 - Intro/Ad (skip)
    9:30 > 13:08 - Rock xuyên màn đêm     (start > end - title)
    13:10 - Tâm hồn của đá                (end optional)
    ...
    ~ - Outro/Ad (skip)

    - "start > end" cuts exactly that range. Without "> end", the song ends
      where the next entry starts ("~" = unknown / end of file).
    - Entries containing "(skip)" are not exported.

Pure Python (no ffmpeg / mutagen needed): the mp3 is cut on frame boundaries
without re-encoding, and ID3v2.3 tags are written to each output file.

Usage:
    python3 split_playlist.py                     # all playlist_*.txt next to this script
    python3 split_playlist.py playlist_1.txt      # one playlist (mp3 = song_1.mp3)
    python3 split_playlist.py playlist_1.txt -m other.mp3 -o out_dir
"""

import argparse
import re
import struct
import sys
import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple

# ---------------------------------------------------------------------------
# Playlist parsing
# ---------------------------------------------------------------------------

def parse_time(text: str) -> Optional[float]:
    """'9:30' -> 570, '1:04:30' -> 3870, '~' -> None."""
    text = text.strip()
    if text in ("~", ""):
        return None
    seconds = 0.0
    for part in text.split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def parse_playlist(path: Path):
    meta = {}
    entries = []  # (start_seconds or None, title, skip)
    in_timestamps = False
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^\[(\w+)\]\s*:\s*(.*)$", line)
        if m:
            key, value = m.group(1).lower(), m.group(2).strip()
            if key == "timestamp":
                in_timestamps = True
            else:
                meta[key] = value
            continue
        if not in_timestamps:
            continue
        if line == "~":  # bare end marker
            entries.append((None, None, "~", True))
            continue
        m = re.match(r"^([\d:.]+|~)\s*(?:>\s*([\d:.]+)\s*)?-\s*(.+)$", line)
        if not m:
            print(f"  ! ignoring unparsable line: {raw!r}", file=sys.stderr)
            continue
        title = m.group(3).strip()
        skip = "(skip)" in title.lower()
        end = parse_time(m.group(2)) if m.group(2) else None
        entries.append((parse_time(m.group(1)), end, title, skip))
    return meta, entries


def build_tracks(entries) -> List[Tuple[float, Optional[float], str]]:
    """Return [(start, end_or_None, title)] for non-skipped entries.

    End = explicit "start > end" time if given, else the next entry's start.
    """
    tracks = []
    for i, (start, end, title, skip) in enumerate(entries):
        if skip:
            continue
        if start is None:
            raise ValueError(f"Song {title!r} has no start time")
        if end is None and i + 1 < len(entries):
            end = entries[i + 1][0]
        if end is not None and end <= start:
            raise ValueError(f"Song {title!r}: end {end}s is not after start {start}s")
        tracks.append((start, end, title))
    return tracks


# ---------------------------------------------------------------------------
# Name helpers
# ---------------------------------------------------------------------------

def title_case(text: str) -> str:
    """'Rock xuyên màn đêm' -> 'Rock Xuyên Màn Đêm'."""
    return " ".join(w[:1].upper() + w[1:] for w in text.split())


def ascii_name(text: str) -> str:
    """'Rock Xuyên Màn Đêm' -> 'Rock Xuyen Man Dem' (safe file name)."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.encode("ascii", "ignore").decode()
    text = re.sub(r'[\\/:*?"<>|]', "", text)
    return re.sub(r"\s+", " ", text).strip() or "Untitled"


# ---------------------------------------------------------------------------
# MP3 frame parsing
# ---------------------------------------------------------------------------

BITRATES = {  # kbps, index 1..14
    (1, 1): [32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    (1, 2): [32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    (1, 3): [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    (2, 1): [32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
    (2, 2): [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
BITRATES[(2, 3)] = BITRATES[(2, 2)]
SAMPLE_RATES = {1: [44100, 48000, 32000], 2: [22050, 24000, 16000], 25: [11025, 12000, 8000]}


def parse_frame_header(h: bytes):
    """Return (frame_length, samples, sample_rate) or None if not a valid header."""
    if len(h) < 4 or h[0] != 0xFF or (h[1] & 0xE0) != 0xE0:
        return None
    version_bits = (h[1] >> 3) & 3
    layer_bits = (h[1] >> 1) & 3
    bitrate_idx = h[2] >> 4
    sr_idx = (h[2] >> 2) & 3
    padding = (h[2] >> 1) & 1
    if version_bits == 1 or layer_bits == 0 or bitrate_idx in (0, 15) or sr_idx == 3:
        return None
    version = {3: 1, 2: 2, 0: 25}[version_bits]
    layer = 4 - layer_bits
    bitrate = BITRATES[(1 if version == 1 else 2, layer)][bitrate_idx - 1] * 1000
    sample_rate = SAMPLE_RATES[version][sr_idx]
    if layer == 1:
        return (12 * bitrate // sample_rate + padding) * 4, 384, sample_rate
    if layer == 3 and version != 1:
        return 72 * bitrate // sample_rate + padding, 576, sample_rate
    return 144 * bitrate // sample_rate + padding, 1152, sample_rate


def id3v2_size(data: bytes) -> int:
    if data[:3] != b"ID3":
        return 0
    size = 0
    for b in data[6:10]:
        size = (size << 7) | (b & 0x7F)
    footer = 10 if data[5] & 0x10 else 0
    return 10 + size + footer


NOT_MP3_SIGNATURES = [
    (4, b"ftyp", "MP4/M4A (AAC audio)"),
    (0, b"OggS", "Ogg (Opus/Vorbis)"),
    (0, b"\x1a\x45\xdf\xa3", "WebM/Matroska (Opus)"),
    (0, b"RIFF", "WAV"),
    (0, b"fLaC", "FLAC"),
]


def check_mp3(data: bytes) -> None:
    """Raise ValueError if the file is another audio format renamed to .mp3."""
    head = data[id3v2_size(data):][:16]
    for offset, sig, name in NOT_MP3_SIGNATURES:
        if head[offset:offset + len(sig)] == sig:
            raise ValueError(
                f"this is a {name} file with a .mp3 name, not a real mp3. "
                "Convert it first, e.g.: ffmpeg -i in.mp3 -c:a libmp3lame -q:a 2 out.mp3")


def scan_frames(data: bytes) -> List[Tuple[int, float]]:
    """Return [(byte_offset, start_time_seconds)] for every audio frame."""
    check_mp3(data)
    pos = id3v2_size(data)
    end = len(data)
    if data[-128:-125] == b"TAG":  # ID3v1 at the end
        end -= 128
    frames = []
    t = 0.0
    first = True
    while pos + 4 <= end:
        hdr = parse_frame_header(data[pos:pos + 4])
        if hdr is None or hdr[0] <= 0:
            pos += 1  # resync
            continue
        length, samples, sr = hdr
        if pos + length > end:
            break
        # A real frame is followed by another frame (or the end of the audio);
        # otherwise these 4 bytes only look like a header by chance.
        nxt = pos + length
        if nxt + 4 <= end and parse_frame_header(data[nxt:nxt + 4]) is None:
            pos += 1
            continue
        # Skip the Xing/Info/VBRI header frame: it describes the whole file.
        if first:
            first = False
            chunk = data[pos:pos + min(length, 64)]
            if b"Xing" in chunk or b"Info" in chunk or b"VBRI" in chunk:
                pos += length
                continue
        frames.append((pos, t))
        t += samples / sr
        pos += length
    frames.append((pos, t))  # sentinel: end of audio
    return frames


def frame_index_at(frames, seconds: float) -> int:
    """Index of the first frame starting at or after `seconds` (binary search)."""
    lo, hi = 0, len(frames) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if frames[mid][1] < seconds:
            lo = mid + 1
        else:
            hi = mid
    return lo


# ---------------------------------------------------------------------------
# ID3v2.3 tag writer (UTF-16 text so Vietnamese shows correctly everywhere)
# ---------------------------------------------------------------------------

def _text_frame(frame_id: str, value: str) -> bytes:
    payload = b"\x01" + value.encode("utf-16")  # encoding 1 = UTF-16 with BOM
    return frame_id.encode() + struct.pack(">I", len(payload)) + b"\x00\x00" + payload


def build_id3(tags: dict) -> bytes:
    body = b"".join(_text_frame(k, v) for k, v in tags.items() if v)
    size = len(body)
    syncsafe = bytes([(size >> 21) & 0x7F, (size >> 14) & 0x7F, (size >> 7) & 0x7F, size & 0x7F])
    return b"ID3\x03\x00\x00" + syncsafe + body


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def fmt(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def split(playlist: Path, mp3: Path, out_dir: Optional[Path]) -> None:
    meta, entries = parse_playlist(playlist)
    tracks = build_tracks(entries)
    album = meta.get("album", "")
    year = meta.get("year", "")
    artist = meta.get("artist", "")

    out_dir = out_dir or playlist.parent / "output" / ascii_name(album or playlist.stem)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Reading {mp3} ...")
    data = mp3.read_bytes()
    frames = scan_frames(data)
    total = frames[-1][1]
    print(f"  {len(frames) - 1} frames, duration {fmt(total)}")
    print(f"Album: {album} | Year: {year} | {len(tracks)} songs -> {out_dir}")

    short_album = meta.get("short_album", "") or album
    suffix_parts = [ascii_name(p) for p in (artist, short_album) if p]

    used_names = {}
    for n, (start, end, raw_title) in enumerate(tracks, 1):
        if start >= total:
            print(f"  ! {raw_title!r} starts after end of audio, skipped", file=sys.stderr)
            continue
        end = total if end is None else min(end, total)
        a = frame_index_at(frames, start)
        b = frame_index_at(frames, end)
        audio = data[frames[a][0]:frames[b][0]]

        title = title_case(raw_title)
        base = " - ".join([ascii_name(title)] + suffix_parts)
        count = used_names.get(base.lower(), 0) + 1
        used_names[base.lower()] = count
        if count > 1:  # same song played twice in the playlist
            base = f"{base} ({count})"
        filename = f"{base}.mp3"

        tag = build_id3({
            "TIT2": title,
            "TALB": album,
            "TPE1": artist,
            "TYER": year,
            "TRCK": f"{n}/{len(tracks)}",
        })
        (out_dir / filename).write_bytes(tag + audio)
        print(f"  [{fmt(start)} - {fmt(end)}] {filename}  ({title})")
    print("Done.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Split a playlist mp3 into songs.")
    parser.add_argument("playlists", nargs="*", type=Path,
                        help="playlist_N.txt files (default: all playlist_*.txt next to this script)")
    parser.add_argument("-m", "--mp3", type=Path,
                        help="mp3 file (default: song_N.mp3 matching playlist_N.txt); only with one playlist")
    parser.add_argument("-o", "--out", type=Path, help="output directory (default: output/<Album>)")
    args = parser.parse_args()

    playlists = args.playlists or sorted(Path(__file__).resolve().parent.glob("playlist_*.txt"))
    if not playlists:
        sys.exit("No playlist_*.txt found.")
    if args.mp3 and len(playlists) > 1:
        sys.exit("--mp3 can only be used with a single playlist.")

    for playlist in playlists:
        mp3 = args.mp3
        if mp3 is None:
            suffix = playlist.stem[len("playlist"):] if playlist.stem.startswith("playlist") else ""
            mp3 = playlist.with_name(f"song{suffix}.mp3")
        if not mp3.exists():
            print(f"! {mp3} not found for {playlist}, skipped", file=sys.stderr)
            continue
        try:
            split(playlist, mp3, args.out)
        except ValueError as e:
            print(f"! {mp3.name}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
