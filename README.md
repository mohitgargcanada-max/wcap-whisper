# Wcap Whisper

Record a Windows display or a Zoom Webinar window to MP4 and optionally save a timestamped transcript alongside it. Start and stop from a small desktop panel without using Print Screen.

**Recording engine by [mmozeiko](https://github.com/mmozeiko).** This independent companion uses [Wcap](https://github.com/mmozeiko/wcap) unchanged. Wcap handles screen capture, audio capture and MP4 encoding. Its original source is available under [the Unlicense](https://github.com/mmozeiko/wcap/blob/master/LICENSE). The installer downloads the original executable separately.

## What this project adds

- An always-on-top panel with elapsed time, file size, a red recording indicator and a Stop button.
- A monitor picker with display numbers, resolutions and an Identify button.
- A shortcut for the Zoom Webinar window and a red Wcap tray icon during recording.
- An output folder picker, Open folder and Open TXT.
- Optional local speech recognition using [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Whisper](https://github.com/openai/whisper) and [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch). The checkbox remembers your choice.

## Set up another PC

1. Use Windows 10 or 11 x64. Install [64-bit Python 3.12](https://www.python.org/downloads/release/python-31210/) with the Python launcher and Tcl/Tk. This version provides the audioop module used here.
2. [Download the ZIP](https://github.com/mohitgargcanada-max/wcap-whisper/archive/refs/heads/main.zip) and **extract all files** to a writable local folder. Keep the files together.
3. Exit any other Wcap instance after finishing existing recordings. Double-click **Setup.cmd**. Setup creates a private Python environment and checks the upstream Wcap executable against the SHA-256 in install.py.
4. Choose **Y** for transcription or **N** for video only. The multilingual [medium model](https://huggingface.co/Systran/faster-whisper-medium) needs roughly 1.5 GB plus the Python packages. Setup needs internet access. Run setup again to add Whisper later.
5. Double-click **Start.cmd**. Launching the panel alone does not start a recording.

## Make a test recording

Only record and transcribe with permission. **All audio playing through the Windows default output can be captured**, including notifications and other apps. The default setup excludes your microphone. In Zoom, select **Same as System** for the speaker. Choose a local folder outside cloud sync if you want files to stay on the PC.

1. The panel starts on the Windows main display. Use **Identify** to choose a different screen. Wait for **RECORDING** before moving the mouse to another display. Everything visible on the selected display can appear in the video. Speaker audio includes other displays. For window-only capture, choose **Zoom Webinar window** with the English title “Zoom Webinar”.
2. Use **Change** while idle to choose a folder. The default is your Windows Videos folder. Changing folders reloads the idle Wcap process.
3. Check **Whisper with recording** before starting. Click **Start recording** and confirm the timer and file size advance. Play 30 seconds of speech and keep the target visible.
4. Click **Stop recording**. Wait for **Transcript saved** if enabled. Use **Open folder** to check playback and **Open TXT** to review the transcript.

A recording named `20260115_143000.mp4` produces `20260115_143000.txt` in the same folder. The TXT contains local clock times. Whisper processes speaker audio in approximately ten-second chunks. Startup may miss the first few seconds. Slow CPUs can lag behind. Review names and numbers before relying on the text.

## Recording size and troubleshooting

The initial settings cap video at 1920 × 1080 and 15 fps, targeting 1,000 kbps H.264 video and 96 kbps AAC audio. That works out to about 493 MB per hour at the target rates. Actual size varies. Use Wcap’s tray settings for bitrate changes. Keep fragmented MP4 enabled for progress updates.

- **Whisper unavailable** — rerun Setup.cmd, choose Y and check for a successful model load. For missing runtime DLLs, install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **No speech** — check the default playback device before starting. Transcription uses speaker loopback independently of the video.
- **No progress** — check free space and folder access. The panel detects Wcap’s timestamped MP4 by its open file handle. Another program locking a recent recording can affect detection.
- **Checksum mismatch** — stop and verify the upstream build. The launcher targets Wcap build aa25ccb and uses its internal Windows messages. Newer builds may require changes.
- **Floating controls.** Drag the timer to move the toolbar. Minimize the panel and use Controls or the blue WCap Whisper tray icon to restore it. Right-click the blue icon for Show controls, Open recordings folder and Exit controls. Move both windows to another display to keep them out of the recording.
- **Pause** saves the current clip and ends its transcription. Resume starts a separate timestamped MP4 on the same source, with its own TXT if Whisper is enabled. Wait for Whisper to finish before resuming.

## Local checks

After setup, run these commands in the extracted folder. The last check requires Whisper and uses generated silence.

```bat
.venv\Scripts\python.exe panel.py --test-ui
.venv\Scripts\python.exe live.py --check
```

This project is independent of Wcap, Zoom and OpenAI. Third-party software and model files retain their respective licenses.
