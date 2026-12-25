<div align="center">

# WCap Whisper · Windows Recording & Local Whisper Transcription

### By [Mohit Garg](https://github.com/mohitgargcanada-max) · Original [Wcap](https://github.com/mmozeiko/wcap) by [Mārtiņš Možeiko](https://github.com/mmozeiko)

[Download ZIP](https://github.com/mohitgargcanada-max/wcap-whisper/archive/refs/heads/main.zip) · [Setup](#setup) · [Transcription](#local-whisper-transcription) · [Credits](#credits)

![Floating toolbar with Start, Pause, Stop, Folder, Controls and Hide](docs/toolbar.png)

</div>

Record a meeting, webinar or walkthrough on one display while you work on another. Pause for a break, resume on the same screen and press **Stop** to save one MP4. Turn on Whisper to get a searchable, timestamped text file alongside it.

## What you get

| Feature | How it works |
| --- | --- |
| Display selection | Start on the Windows main display or use **Identify** to choose another monitor. A window-only option is available for Zoom Webinar. |
| Floating controls | Drag the timer to move the toolbar. Start, pause, resume or stop without reopening the panel. |
| One recording | Paused time is omitted. FFmpeg joins compatible segments without re-encoding and the app checks packet counts and duration. |
| Local transcription | The multilingual Whisper medium model runs on your CPU. No transcription API key is needed. |
| Organized files | Add a meeting title and get a daily sequence number with matching video and transcript names. |

## Setup

Use **Windows 10 or 11 x64** and [64-bit Python 3.12](https://www.python.org/downloads/release/python-31210/) with the Python launcher and Tcl/Tk. This version includes the audioop module used for transcription.

1. [Download the repository](https://github.com/mohitgargcanada-max/wcap-whisper/archive/refs/heads/main.zip) and extract it to a writable folder. Keep the files together.
2. Install [FFmpeg](https://ffmpeg.org/download.html) with FFprobe for pause and resume. Check that both `ffmpeg -version` and `ffprobe -version` work in a new terminal.
3. Finish any active recording and exit other Wcap instances. Double-click **Setup.cmd**. Setup creates a private Python environment and verifies the upstream Wcap executable against the SHA-256 in `install.py`.
4. Choose **Y** for local transcription or **N** for video only. The first setup needs internet access. The [Whisper medium model](https://huggingface.co/Systran/faster-whisper-medium) requires about 1.5 GB plus dependencies. Run setup again to add Whisper later.
5. Double-click **Start.cmd** to open the controls. Recording starts only when you press **Start**.

## Record a meeting

1. Choose a screen and check the save folder. The default is your Windows Videos folder. Use **Change** while idle to choose a different location.
2. Enter an optional **Meeting title** and select **Whisper with recording** if you want a transcript.
3. Click **Start recording**. Wait for the red recording indicator and a growing file size before moving to another monitor.
4. Use **Pause** and **Resume** as needed. Wait for Whisper to finish processing before resuming. Keep the display resolution and audio settings consistent.
5. Click **Stop** and wait for **Saved**. Use **Folder** to open the result or **Open TXT** to read the transcript.

For a meeting titled *Team Review*, the first recording of the day produces these files.

```text
2026-12-24 - 001 - Team Review.mp4
2026-12-24 - 001 - Team Review.txt
```

Numbering follows the highest existing number for the recording's start date in that folder. A blank title becomes *Recording*. Temporary segments may be visible until saving finishes. Allow enough disk space for the segments and the final video.

> **Privacy** — Record with permission. Everything visible on the selected screen can appear in the video, including the controls. Move them to another monitor or hide the toolbar with **×**. System audio can include notifications and apps on other displays. The default setup excludes microphone input.

## Local Whisper transcription

[PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) captures the default Windows playback device. [faster-whisper](https://github.com/SYSTRAN/faster-whisper) processes speech in roughly ten-second chunks using [OpenAI Whisper](https://github.com/openai/whisper) locally. The app writes plain text with local clock times. After setup, the transcription process uses local model files.

For Zoom, set the speaker to **Same as System**. Speech heard through your speakers or headphones is available for transcription. Your own voice may be absent unless it also plays through that output. Startup can miss the first few seconds, and slower CPUs may take time to finish. Review names and numbers before relying on the transcript.

## Controls and troubleshooting

- **Restore controls** — Click **Controls** on the floating toolbar or the blue WCap Whisper tray icon. Right-click that icon for **Show controls**, **Open recordings folder** or **Exit controls**.
- **Zoom window unavailable** — Window capture expects the English title *Zoom Webinar*. Choose a display for regular meetings, other languages or a separate screen-share window.
- **No recording progress** — Check free space and folder access. Keep fragmented MP4 enabled. The panel detects time-stamped MP4 files by their open file handles. Another app locking a recent recording can affect detection.
- **Save failed** — Keep the original timestamped files. Check FFmpeg and FFprobe availability, disk space and whether video or audio settings changed between segments.
- **Whisper unavailable** — Rerun setup and choose **Y**. For missing runtime DLLs, install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **Checksum mismatch** — Stop and verify the upstream build. The panel targets Wcap build `aa25ccb` and uses its internal Windows messages.

The initial settings cap video at 1920 × 1080 and 15 fps, targeting 1,000 kbps H.264 video and 96 kbps AAC audio. At those rates, an hour uses about 493 MB. Adjust encoding settings in Wcap's own tray menu.

## Local checks

Run these commands in the extracted folder after setup. The last check requires Whisper and runs on silence.

```bat
.venv\Scripts\python.exe panel.py --test-ui
.venv\Scripts\python.exe -m unittest test_clips
.venv\Scripts\python.exe live.py --check
```

## Credits

**[Mohit Garg](https://github.com/mohitgargcanada-max)** created WCap Whisper, the Windows companion that brings together the recording panel, floating controls, monitor selection, pause and resume, meeting files and local transcription.

**[Mārtiņš Možeiko (@mmozeiko)](https://github.com/mmozeiko)** created the original [Wcap recording engine](https://github.com/mmozeiko/wcap). It handles screen capture, audio capture and MP4 encoding. Setup downloads the unmodified executable separately. Wcap's source is available under [the Unlicense](https://github.com/mmozeiko/wcap/blob/master/LICENSE).

This independent project also uses FFmpeg, faster-whisper, Whisper and PyAudioWPatch. Third-party software and models retain their respective licenses.
