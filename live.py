import audioop
import datetime
import queue
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pyaudiowpatch as pa
from faster_whisper import WhisperModel


def decode(model, raw, channels, rate):
    mono = (
        np.frombuffer(raw, dtype="<i2").reshape(-1, channels).mean(axis=1).astype("<i2")
    )
    data = audioop.ratecv(mono.tobytes(), 2, 1, rate, 16000, None)[0]
    audio = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    parts, _ = model.transcribe(
        audio, beam_size=1, vad_filter=True, condition_on_previous_text=False
    )
    return " ".join(s.text.strip() for s in parts)


def load_model():
    return WhisperModel(
        str(Path(__file__).resolve().parent / "models" / "medium"),
        device="cpu",
        compute_type="int8",
        cpu_threads=5,
        local_files_only=True,
    )


def main():
    with pa.PyAudio() as p:
        dev = p.get_default_wasapi_loopback()
        rate = int(dev["defaultSampleRate"])
        channels = dev["maxInputChannels"]
        print("Listening device selected:", dev["name"])
        if "--check" in sys.argv:
            assert not decode(load_model(), bytes(2 * channels * rate), channels, rate)
            sys.exit(0)
        path = (
            Path(sys.argv[sys.argv.index("--output") + 1])
            if "--output" in sys.argv
            else Path.home() / "Videos" / time.strftime("Zoom-%Y%m%d-%H%M%S.txt")
        )
        q = queue.Queue(maxsize=18000)
        stop = threading.Event()

        def capture(data, n, t, status):
            if stop.is_set():
                return (None, pa.paComplete)
            if status:
                print("Audio warning", status)
            try:
                q.put_nowait((time.time(), data))
            except queue.Full:
                print("Transcription fell behind. Stopping audio capture.")
                stop.set()
                return (None, pa.paAbort)
            return (None, pa.paContinue)

        stream = p.open(
            format=pa.paInt16,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=dev["index"],
            frames_per_buffer=rate // 10,
            stream_callback=capture,
        )
        print("Transcript started:", path)
        if "--video" in sys.argv:
            print(
                "Focus Zoom. Ctrl+Win+PrintScreen starts/stops Wcap video separately."
            )

        def finish():
            print("Press Enter here to stop transcription and drain queued audio.")
            sys.stdin.readline()
            stop.set()

        threading.Thread(target=finish, daemon=True).start()
        buf = bytearray()
        closed = False
        with path.open("x", encoding="utf-8", buffering=1) as out:
            model = load_model()
            while True:
                if not closed and (stop.is_set() or not stream.is_active()):
                    stream.close()
                    closed = True
                try:
                    t, data = q.get(timeout=0.2)
                    if not buf:
                        stamp = datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")
                    buf.extend(data)
                    if len(buf) < rate * channels * 2 * 10:
                        continue
                except queue.Empty:
                    if not closed:
                        continue
                    if not buf:
                        break
                print(
                    "Audio peak:",
                    audioop.max(buf, 2),
                    "Queue:",
                    round(q.qsize() / 10, 1),
                    "seconds",
                )
                text = decode(model, buf, channels, rate)
                if text:
                    print(stamp, text)
                    print(stamp, text, file=out)
                buf.clear()
        print("Saved", path)


if __name__ == "__main__":
    main()
