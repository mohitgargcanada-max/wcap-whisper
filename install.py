"""Prepare a local Windows installation without modifying other Wcap copies."""

import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = "https://raw.githubusercontent.com/wiki/mmozeiko/wcap/wcap-x64.exe"
SHA = "4bd124febf537f0f569bd5cb7486ddbb9e664b509f39e421e6949767829b6be6"
REVISION = "08e178d48790749d25932bbc082711ddcfdfbc4f"


def install():
    exe = ROOT / "wcap-x64.exe"
    data = (
        exe.read_bytes()
        if exe.exists()
        else urllib.request.urlopen(URL, timeout=60).read()
    )
    if hashlib.sha256(data).hexdigest() != SHA:
        raise RuntimeError(
            "Unexpected Wcap build. Check for an updated installer before proceeding."
        )
    if not exe.exists():
        with exe.open("xb") as output:
            output.write(data)
    folder = Path.home() / "Videos"
    folder.mkdir(exist_ok=True)
    ini = ROOT / "wcap-x64.ini"
    if not ini.exists():
        ini.write_text(
            f"""[wcap]
VideoMaxWidth=1920
VideoMaxHeight=1080
VideoMaxFramerate=15
VideoBitrate=1000
CaptureAudio=1
ApplicationLocalAudio=0
AudioBitrate=96
FragmentedOutput=1
OutputFolder={folder}
""",
            encoding="utf-16",
        )
    print("Verified Wcap x64.")


def model():
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download

    target = ROOT / "models" / "medium"
    snapshot_download(
        "Systran/faster-whisper-medium",
        revision=REVISION,
        local_dir=target,
        allow_patterns=["*.json", "model.bin", "vocabulary.txt"],
    )
    WhisperModel(str(target), device="cpu", compute_type="int8", local_files_only=True)
    (target / ".ready").touch()
    print("Verified local Whisper model.")


if __name__ == "__main__":
    install()
    if "--model" in sys.argv:
        model()
