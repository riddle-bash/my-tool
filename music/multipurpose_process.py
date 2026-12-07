"""Multipurpose tool for the mp3 files in one folder.

Menu:
    1. Remove index from file name      "01 - Moi.mp3" -> "Moi.mp3"
    2. Change album / artist / year tags (blank = keep current value)
    3. Normalize file name (Vietnamese)  "Mỏi.mp3" -> "Moi.mp3"
    4. Rename to "Title - Artist - Short Album.mp3" (asks for short album name)
    5. Trim N seconds from the start and/or end of every song
    6. Detect where the volume drops (song ends in a continuous playlist mp3)
       and save them to a .txt as "1. 00:30" lines. Needs ffmpeg, or the
       built-in macOS afconvert, to decode the audio.

Every action shows a preview and asks for confirmation before changing files.
Pure Python, no ffmpeg / mutagen needed (helpers shared with split_playlist.py).
Existing ID3 tags (incl. cover art) are preserved; only edited fields change.

Usage:
    python3 multipurpose_process.py [folder]     # default: folder of this script
"""

import os
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from split_playlist import ascii_name, fmt, frame_index_at, id3v2_size, scan_frames

# ---------------------------------------------------------------------------
# ID3v2 read / write (keeps all frames, only replaces the ones we edit)
# ---------------------------------------------------------------------------

Frame = Tuple[str, bytes, bytes]  # (frame id, 2 flag bytes, payload)


def _syncsafe_to_int(b: bytes) -> int:
    n = 0
    for x in b:
        n = (n << 7) | (x & 0x7F)
    return n


def _int_to_syncsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


class Tag:
    def __init__(self, data: bytes):
        self.version = 3
        self.frames: List[Frame] = []
        self.size = id3v2_size(data)  # bytes of the original tag (0 if none)
        if self.size:
            self._parse(data)

    def _parse(self, data: bytes) -> None:
        version, flags = data[3], data[5]
        if version not in (3, 4):  # ID3v2.2 is very rare; start a fresh v2.3 tag
            print("  ! ID3v2.%d tag not supported, it will be replaced" % version)
            return
        self.version = version
        body = data[10:10 + _syncsafe_to_int(data[6:10])]
        if flags & 0x80:  # unsynchronisation
            body = body.replace(b"\xff\x00", b"\xff")
        pos = 0
        if flags & 0x40:  # extended header
            if version == 3:
                pos = 4 + struct.unpack(">I", body[:4])[0]
            else:
                pos = _syncsafe_to_int(body[:4])
        while pos + 10 <= len(body) and body[pos] != 0:
            fid = body[pos:pos + 4].decode("latin-1")
            raw = body[pos + 4:pos + 8]
            size = _syncsafe_to_int(raw) if version == 4 else struct.unpack(">I", raw)[0]
            fflags = body[pos + 8:pos + 10]
            self.frames.append((fid, fflags, body[pos + 10:pos + 10 + size]))
            pos += 10 + size

    def get(self, fid: str) -> str:
        for f, _, payload in self.frames:
            if f == fid and payload:
                enc, text = payload[0], payload[1:]
                codec = {0: "latin-1", 1: "utf-16", 2: "utf-16-be", 3: "utf-8"}.get(enc, "latin-1")
                try:
                    value = text.decode(codec)
                except UnicodeDecodeError:
                    return ""
                return value.split("\x00")[0].strip()
        return ""

    def set(self, fid: str, value: str) -> None:
        payload = b"\x01" + value.encode("utf-16")  # UTF-16 works in v2.3 and v2.4
        new = (fid, b"\x00\x00", payload)
        for i, (f, _, _) in enumerate(self.frames):
            if f == fid:
                self.frames[i] = new
                return
        self.frames.append(new)

    def remove(self, fid: str) -> None:
        self.frames = [f for f in self.frames if f[0] != fid]

    @property
    def year(self) -> str:
        return self.get("TDRC" if self.version == 4 else "TYER") or self.get("TYER") or self.get("TDRC")

    def set_year(self, value: str) -> None:
        self.remove("TYER")
        self.remove("TDRC")
        self.set("TDRC" if self.version == 4 else "TYER", value)

    def to_bytes(self) -> bytes:
        body = b""
        for fid, fflags, payload in self.frames:
            size = _int_to_syncsafe(len(payload)) if self.version == 4 else struct.pack(">I", len(payload))
            body += fid.encode("latin-1") + size + fflags + payload
        return b"ID3" + bytes([self.version, 0, 0]) + _int_to_syncsafe(len(body)) + body


def write_atomic(path: Path, content: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def scan(folder: Path) -> List[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".mp3")


def ask(prompt: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    value = input(f"{prompt}{hint}: ").strip()
    return value or default


def confirm(prompt: str = "Apply these changes?") -> bool:
    return input(f"{prompt} (y/N): ").strip().lower() in ("y", "yes")


def apply_renames(plan: Dict[Path, str]) -> None:
    """plan: {old_path: new_file_name}. Shows preview, confirms, renames."""
    plan = {p: n for p, n in plan.items() if n != p.name}
    if not plan:
        print("Nothing to change.")
        return
    targets: Dict[str, int] = {}
    for name in plan.values():
        targets[name.lower()] = targets.get(name.lower(), 0) + 1
    for old, new in plan.items():
        print(f"  {old.name}\n    -> {new}")
    if not confirm():
        print("Cancelled.")
        return
    done = 0
    for old, new in plan.items():
        target = old.with_name(new)
        if targets[new.lower()] > 1:
            print(f"  ! skip {old.name}: several files would be named {new!r}")
        elif target.exists() and target.resolve() != old.resolve() and target.name.lower() != old.name.lower():
            print(f"  ! skip {old.name}: {new!r} already exists")
        else:
            old.rename(target)
            done += 1
    print(f"Renamed {done}/{len(plan)} files.")


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

INDEX_RE = re.compile(r"^\s*\d{1,3}\s*[-._)]\s*")  # "01 - ", "1. ", "03_", "12) "


def remove_index(files: List[Path]) -> None:
    plan = {}
    for p in files:
        stem = INDEX_RE.sub("", p.stem, count=1).strip()
        if stem:
            plan[p] = stem + p.suffix
    apply_renames(plan)


def edit_tags(files: List[Path]) -> None:
    first = Tag(files[0].read_bytes())
    print("Leave blank to keep the current value of each file.")
    album = ask("Album", "")
    artist = ask("Artist", "")
    year = ask("Year", "")
    if not (album or artist or year):
        print("Nothing to change.")
        return
    print(f"Current (first file): album={first.get('TALB')!r} artist={first.get('TPE1')!r} year={first.year!r}")
    print(f"New for {len(files)} files: "
          + ", ".join(f"{k}={v!r}" for k, v in (("album", album), ("artist", artist), ("year", year)) if v))
    if not confirm():
        print("Cancelled.")
        return
    for p in files:
        data = p.read_bytes()
        tag = Tag(data)
        if album:
            tag.set("TALB", album)
        if artist:
            tag.set("TPE1", artist)
        if year:
            tag.set_year(year)
        write_atomic(p, tag.to_bytes() + data[tag.size:])
    print(f"Updated tags of {len(files)} files.")


def normalize_names(files: List[Path]) -> None:
    apply_renames({p: ascii_name(p.stem) + p.suffix.lower() for p in files})


def rename_title_artist_album(files: List[Path]) -> None:
    first = Tag(files[0].read_bytes())
    short_album = ask("Short album name", first.get("TALB"))
    plan = {}
    used: Dict[str, int] = {}
    for p in files:
        tag = Tag(p.read_bytes())
        title = tag.get("TIT2") or INDEX_RE.sub("", p.stem, count=1)
        parts = [ascii_name(x) for x in (title, tag.get("TPE1"), short_album) if x]
        base = " - ".join(parts)
        used[base.lower()] = used.get(base.lower(), 0) + 1
        if used[base.lower()] > 1:  # same song twice
            base = f"{base} ({used[base.lower()]})"
        plan[p] = base + ".mp3"
    apply_renames(plan)


def trim(files: List[Path]) -> None:
    try:
        head = float(ask("Seconds to cut from START", "0"))
        tail = float(ask("Seconds to cut from END", "0"))
    except ValueError:
        print("Please enter a number.")
        return
    if head <= 0 and tail <= 0:
        print("Nothing to change.")
        return
    print(f"Cut {head:g}s from the start and {tail:g}s from the end of {len(files)} files.")
    print("Warning: this changes the files permanently (running it twice trims twice).")
    if not confirm():
        print("Cancelled.")
        return
    for p in files:
        data = p.read_bytes()
        frames = scan_frames(data)
        total = frames[-1][1]
        a = frame_index_at(frames, head)
        b = frame_index_at(frames, max(0.0, total - tail))
        if b <= a:
            print(f"  ! skip {p.name}: only {fmt(total)} long")
            continue
        id3v1 = data[-128:] if data[-128:-125] == b"TAG" else b""
        tag_bytes = data[:id3v2_size(data)]
        write_atomic(p, tag_bytes + data[frames[a][0]:frames[b][0]] + id3v1)
        print(f"  {p.name}: {fmt(total)} -> {fmt(frames[b][1] - frames[a][1])}")
    print("Done.")


# ---------------------------------------------------------------------------
# 6. Detect song ends (quiet parts) in a continuous playlist mp3
# ---------------------------------------------------------------------------

WINDOW = 0.5  # seconds per loudness measurement
DECODE_RATE = 8000  # Hz, mono - plenty for loudness


def loudness_db(mp3: Path) -> List[float]:
    """Decode mp3 (ffmpeg, or macOS afconvert) and return dB per WINDOW."""
    import array
    import math
    import shutil
    import subprocess
    import tempfile
    import wave

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "decoded.wav"
        if shutil.which("ffmpeg"):
            cmd = ["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(DECODE_RATE), "-y", str(wav)]
        elif shutil.which("afconvert"):
            cmd = ["afconvert", "-f", "WAVE", "-d", f"LEI16@{DECODE_RATE}", "-c", "1", str(mp3), str(wav)]
        else:
            raise RuntimeError("Need ffmpeg (or macOS afconvert) to analyse audio: brew install ffmpeg")
        subprocess.run(cmd, check=True)
        with wave.open(str(wav)) as w:
            rate, raw = w.getframerate(), w.readframes(w.getnframes())

    step = int(rate * WINDOW)
    try:
        import audioop  # fast C implementation (Python <= 3.12)

        def rms(i: int) -> float:
            return audioop.rms(raw[i * 2:(i + step) * 2], 2)
    except ImportError:
        samples = array.array("h", raw)

        def rms(i: int) -> float:
            chunk = samples[i:i + step]
            return math.sqrt(sum(x * x for x in chunk) / max(1, len(chunk)))

    n = len(raw) // 2
    return [20 * math.log10(rms(i) / 32768 + 1e-9) for i in range(0, n - step + 1, step)]


def find_song_ends(db: List[float], drop: float, min_quiet: float, min_song: float,
                   expected: int = 0) -> List[float]:
    """Return start times (s) of quiet regions = likely ends of songs.

    A window is quiet when it is `drop` dB below the median loudness.
    Regions shorter than `min_quiet` s are ignored; ends closer than
    `min_song` s keep only the strongest. `expected` > 0 keeps the best N.
    """
    if not db:
        return []
    # Smooth over ~2 s so claps / single beats don't split a quiet region.
    half = max(1, int(1.0 / WINDOW))
    db = [sum(db[max(0, k - half):k + half + 1]) / len(db[max(0, k - half):k + half + 1])
          for k in range(len(db))]
    ref = sorted(db)[len(db) // 2]
    limit = ref - drop
    gap = int(2.0 / WINDOW)  # merge quiet regions separated by < 2 s of sound
    regions = []  # (start_s, score)
    i = 0
    while i < len(db):
        if db[i] >= limit:
            i += 1
            continue
        j = i
        while j < len(db):
            if db[j] < limit:
                j += 1
            elif any(x < limit for x in db[j:j + gap]):
                j += 1
            else:
                break
        if (j - i) * WINDOW >= min_quiet:
            score = sum(max(0.0, limit - x) for x in db[i:j])  # deeper + longer = stronger
            regions.append((i * WINDOW, score))
        i = j
    # Drop quiet parts at the very start/end of the file (intro/outro).
    total = len(db) * WINDOW
    regions = [r for r in regions if 0 < r[0] < total - min_quiet]

    chosen: List[float] = []
    for start, _ in sorted(regions, key=lambda r: -r[1]):
        if all(abs(start - c) >= min_song for c in chosen):
            chosen.append(start)
        if expected and len(chosen) >= expected:
            break
    return sorted(chosen)


def mmss(seconds: float) -> str:
    s = int(seconds)
    if s >= 3600:
        return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"
    return f"{s // 60:02d}:{s % 60:02d}"


def detect_song_ends(files: List[Path]) -> None:
    if len(files) == 1:
        mp3 = files[0]
    else:
        for i, p in enumerate(files, 1):
            print(f"  {i}. {p.name}")
        try:
            mp3 = files[int(ask("Which file", "1")) - 1]
        except (ValueError, IndexError):
            print("Invalid choice.")
            return
    try:
        expected = int(ask("Expected number of song ends (blank = auto)", "0"))
        drop = float(ask("Quiet = how many dB below normal loudness", "4"))
        min_quiet = float(ask("Minimum quiet duration (seconds)", "2"))
        min_song = float(ask("Minimum song length (seconds)", "90"))
    except ValueError:
        print("Please enter a number.")
        return
    out_name = ask("Output file name (.txt)", f"{mp3.stem}_timestamps.txt")
    if not out_name.lower().endswith(".txt"):
        out_name += ".txt"
    out = Path(out_name) if os.path.isabs(out_name) else mp3.parent / out_name

    print(f"Analysing {mp3.name} ...")
    try:
        db = loudness_db(mp3)
    except Exception as e:  # missing decoder / decode error
        print(f"  ! {e}")
        return
    ends = find_song_ends(db, drop, min_quiet, min_song, expected)
    lines = [f"{i}. {mmss(t)}" for i, t in enumerate(ends, 1)]
    print("\n".join(lines) if lines else "No quiet parts found (try a smaller dB value).")
    if lines:
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Saved {len(lines)} timestamps to {out}")


ACTIONS = [
    ("Remove index from file name", remove_index),
    ("Change album / artist / year", edit_tags),
    ("Normalize file name (Vietnamese)", normalize_names),
    ("Rename to Title - Artist - Short Album", rename_title_artist_album),
    ("Trim N seconds of every song", trim),
    ("Detect song ends (quiet parts) -> timestamps .txt", detect_song_ends),
]


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    if not folder.is_dir():
        sys.exit(f"{folder} is not a folder.")
    while True:
        files = scan(folder)
        print(f"\nFolder: {folder}  ({len(files)} mp3 files)")
        for i, (label, _) in enumerate(ACTIONS, 1):
            print(f"  {i}. {label}")
        print("  0. Quit")
        choice = input("Choose: ").strip().lower()
        if choice in ("0", "q", "quit", ""):
            break
        if not choice.isdigit() or not 1 <= int(choice) <= len(ACTIONS):
            print("Invalid choice.")
            continue
        if not files:
            print("No mp3 files in this folder.")
            continue
        try:
            ACTIONS[int(choice) - 1][1](files)
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
