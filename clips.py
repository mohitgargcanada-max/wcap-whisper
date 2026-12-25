"""Finalize only the WCap files tracked during this recording."""
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory


def destination(first, title):
    day = datetime.strptime(first.stem, "%Y%m%d_%H%M%S").date().isoformat()
    numbers = []
    for f in first.parent.glob(f"{day} - *"):
        match = re.match(r"^\d{4}-\d\d-\d\d - (\d+) - ", f.name)
        if match:
            numbers.append(int(match[1]))
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', title)
    clean = ' '.join(clean.split())[:80].strip(' .') or "Recording"
    return first.with_name(f"{day} - {max(numbers, default=0)+1:03d} - {clean}.mp4")


def probe(path):
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_packets", "-show_entries",
        "stream=codec_type,codec_name,width,height,sample_rate,channels,time_base,nb_read_packets:format=duration",
        "-of", "json", str(path)
    ], creationflags=subprocess.CREATE_NO_WINDOW)
    info = json.loads(raw)
    streams = info["streams"]
    packets = [int(s.pop("nb_read_packets")) for s in streams]
    if not any(s["codec_type"] == "video" for s in streams) or min(packets) < 1:
        raise ValueError("Missing recording data")
    return streams, packets, float(info["format"]["duration"])


def join(parts, temp):
    specs, counts, durations = zip(*(probe(f) for f in parts))
    if any(s != specs[0] for s in specs):
        raise ValueError("Capture settings changed. Original files kept.")
    listing = temp / "clips.txt"
    listing.write_text("".join(f"file '../{f.name}'\n" for f in parts), encoding="utf8")
    result = temp / "joined.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "concat",
        "-safe", "0", "-i", listing.name, "-map", "0", "-c", "copy", result.name
    ], cwd=temp, check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    streams, packets, duration = probe(result)
    if (streams != specs[0] or packets != list(map(sum, zip(*counts)))
            or abs(duration - sum(durations)) > 0.15 * len(parts)):
        raise ValueError("Joined video failed validation. Original files kept.")
    return result


def fingerprint(f):
    st = f.stat()
    return st.st_ino, st.st_size, st.st_mtime_ns


def finalize(parts, texts, title):
    first = parts[0]
    if any(f.parent != first.parent or not re.fullmatch(r"\d{8}_\d{6}\.mp4", f.name)
           for f in parts):
        raise ValueError("Unexpected recording path")
    if not set(texts).issubset({f.with_suffix(".txt") for f in parts}):
        raise ValueError("Unexpected transcript path")
    paths = parts + texts
    before = [fingerprint(f) for f in paths]
    dest = destination(first, title)
    with TemporaryDirectory(dir=first.parent) as folder:
        temp = Path(folder)
        video = join(parts, temp) if len(parts) > 1 else first
        if texts:
            transcript = temp / "joined.txt"
            with transcript.open("wb") as out:
                for f in texts:
                    data = f.read_bytes()
                    out.write(data)
                    if data and not data.endswith(b"\n"):
                        out.write(b"\n")
        if any(fingerprint(f) != old for f, old in zip(paths, before)):
            raise ValueError("Files still changing. Original files kept.")
        # Windows rename fails if a destination already exists.
        video.rename(dest)
        if texts:
            transcript.rename(dest.with_suffix(".txt"))
        for f, old in zip(paths, before):
            if f != video and fingerprint(f) == old:
                f.unlink()
    return dest
