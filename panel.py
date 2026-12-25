import ctypes as c
import ctypes.wintypes as w
import os
import subprocess
import sys
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from clips import finalize
from pathlib import Path
from tkinter import ttk

u, k, s = c.windll.user32, c.windll.kernel32, c.windll.shell32
u.SetProcessDpiAwarenessContext(-4)
P = c.c_void_p
here = Path(__file__).resolve().parent
from sessions import getfolder

videos = getfolder()


def wcap():
    return u.FindWindowW("wcap_window_class", None)


def monitors():
    result = {}

    @c.WINFUNCTYPE(w.BOOL, P, P, c.POINTER(w.RECT), P)
    def each(h, dc, r, data):
        info = c.create_string_buffer(104)
        c.c_uint.from_buffer(info).value = 104
        if u.GetMonitorInfoW(P(h), info):
            name = c.wstring_at(c.addressof(info) + 40).split("DISPLAY")[-1]
            a, b, d, e = map(
                int,
                (r.contents.left, r.contents.top, r.contents.right, r.contents.bottom),
            )
            label = f"Screen {name}   {d - a} × {e - b}" + (
                "   (main)" if info[36] == b"\x01" else ""
            )
            result[label] = (a, b, d, e, name)
        return 1

    u.EnumDisplayMonitors(None, None, each, None)
    return dict(sorted(result.items()))


k.CreateFileW.restype = P


def busy(f):
    h = k.CreateFileW(str(f), 0x80000000, 1 | 4, None, 3, 0, None)
    if h == P(-1).value:
        return k.GetLastError() == 32
    k.CloseHandle(P(h))
    return False


def recording():
    if not wcap():
        return
    for f in sorted(videos.glob("20??????_??????.mp4"), reverse=True)[:5]:
        if busy(f):
            return f


def icon(red, color=None):
    pixels = (c.c_uint * 1024)()
    mask = (c.c_ubyte * 128)()
    for i in range(1024):
        x, y = i % 32 - 15.5, i // 32 - 15.5
        if x * x + y * y > 225:
            mask[i // 8] |= 128 >> (i % 8)
        else:
            pixels[i] = (
                0xFFFFFFFF
                if x * x + y * y > 182
                else (color or (0xFFEF233C if red else 0xFF64748B))
            )
    u.CreateIcon.restype = P
    return u.CreateIcon(None, 32, 32, 1, 32, mask, pixels)


icons = [icon(False), icon(True)]


def tray(red):
    # NOTIFYICONDATAW x64. Modify only Wcap's icon, preserving its menu and tooltip.
    data = c.create_string_buffer(976)
    c.c_uint.from_buffer(data).value = 976
    P.from_buffer(data, 8).value = wcap()
    c.c_uint.from_buffer(data, 20).value = 2
    P.from_buffer(data, 32).value = icons[int(red)]
    return bool(wcap() and s.Shell_NotifyIconW(1, data))


if "--check" in sys.argv:
    print(monitors(), recording(), icons)
    sys.exit()
title = "Wcap recording controls"
SHOW = u.RegisterWindowMessageW("WcapWhisper.ShowControls")
old = u.FindWindowW(None, title)
if old and "--test-ui" not in sys.argv:
    pid = w.DWORD()
    u.GetWindowThreadProcessId(old, c.byref(pid))
    u.AllowSetForegroundWindow(pid.value)
    u.PostMessageW(old, SHOW, 0, 0)
    sys.exit()
if "--test-ui" not in sys.argv and not wcap():
    subprocess.Popen([str(here / "wcap-x64.exe")], cwd=here)
    for _ in range(60):
        if wcap():
            break
        time.sleep(0.05)
root = tk.Tk()
root.title(title)
root.resizable(False, False)
root.attributes("-topmost", True)
bg = "#121b29"
root.configure(bg=bg, padx=15, pady=13)


def label(text, size, color="#f8fafc", bold=False):
    return tk.Label(
        root,
        text=text,
        bg=bg,
        fg=color,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        anchor="w",
    )


status = label("Checking recording…", 11, bold=True)
status.grid(row=0, column=0, sticky="w")
clock = label("00:00:00", 21, bold=True)
clock.grid(row=1, column=0, sticky="w")
size = label("0 MB", 12, "#b6c7dd")
size.grid(row=1, column=1, sticky="e")
detail = label(" ", 9, "#bfcede")
detail.grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 10))
source = ttk.Combobox(root, state="readonly", width=29, font=("Segoe UI", 10))
source.grid(row=3, column=0, sticky="ew")
zoom = "Zoom Webinar window"
screens = {}


def refresh():
    global screens
    screens = monitors()
    source["values"] = [*screens, zoom]
    if not source.get() and screens:
        main = next((name for name in screens if name.endswith("(main)")), None)
        source.set(main or next(iter(screens)))
    elif source.get() not in source["values"]:
        source.set("")


refresh()
source.configure(postcommand=refresh)


def identify():
    refresh()
    for a, b, d, e, n in screens.values():
        popup = tk.Toplevel(root)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        tk.Label(
            popup,
            text=" Screen " + n + " ",
            bg="#1264cf",
            fg="white",
            font=("Segoe UI", 40, "bold"),
        ).pack()
        popup.update_idletasks()
        u.SetWindowPos(u.GetParent(popup.winfo_id()), -1, a + 50, b + 50, 0, 0, 0x51)
        popup.after(1800, popup.destroy)


identifyBtn = ttk.Button(root, text="Identify", command=identify)
identifyBtn.grid(row=3, column=1, padx=(8, 0), sticky="e")
note = label(" ", 9, "#bed0e7")
note.grid(row=5, column=0, columnspan=2, sticky="w", pady=(7, 0))


paused = False
pausing = False
parts = []
texts = []
saving = None
worker = ThreadPoolExecutor(max_workers=1)
elapsed_before = 0
elapsed = 0
prior_size = 0
starting_until = 0
cursor_move = None


def restore_cursor(original, center):
    current = w.POINT()
    if u.GetCursorPos(c.byref(current)) and (current.x, current.y) == center:
        u.SetCursorPos(original.x, original.y)


def start():
    global starting_until, cursor_move
    if starting_until or pausing or session.job or saving or (parts and not paused):
        return
    if not videos.is_dir():
        return note.config(text="Choose an available save folder.")
    if not wcap():
        return note.config(text="Reopen Wcap to record.")
    if recording():
        return
    target = source.get()
    if target == zoom:
        z = u.FindWindowW("ConfMultiTabContentWndClass", "Zoom Webinar")
        if not z:
            return note.config(text="Open the Zoom Webinar window first.")
        if u.IsIconic(z):
            u.ShowWindow(z, 9)
        u.SetForegroundWindow(z)
        time.sleep(0.25)
        if u.GetForegroundWindow() != z:
            return note.config(text="Could not focus Zoom. Try again.")
        if not u.PostMessageW(wcap(), 0x312, 1, 0):
            return note.config(text="Wcap did not receive the start command.")
    else:
        displays = monitors()
        if target not in displays:
            refresh()
            return note.config(text="Select an available screen and try again.")
        a, b, d, e, _ = displays[target]
        pt = w.POINT()
        if not u.GetCursorPos(c.byref(pt)):
            return note.config(text="Could not locate the cursor.")
        # Wcap selects the monitor under the pointer when it handles WM_HOTKEY.
        if not (a <= pt.x < d and b <= pt.y < e):
            center = ((a + d) // 2, (b + e) // 2)
            if not u.SetCursorPos(*center):
                return note.config(text="Could not select this screen. Try again.")
            cursor_move = (pt, center)
        if not u.PostMessageW(wcap(), 0x312, 2, 0):
            if cursor_move:
                restore_cursor(*cursor_move)
                cursor_move = None
            return note.config(text="Wcap did not receive the start command.")
    starting_until = time.monotonic() + 8
    action.config(state="disabled")
    note.config(text="Starting…")


def stop(pause=False):
    global paused, pausing
    if starting_until:
        return
    if recording():
        if not u.PostMessageW(wcap(), 1026, 0, 0):
            return note.config(text="Stop failed. Try Wcap from the tray.")
        pausing = pause
        session.finish()
        note.config(text="Pausing…" if pause else "Stopping video…")
    elif paused and not pause:
        paused = False
        note.config(text="Finishing recording…")


action = tk.Button(
    root,
    font=("Segoe UI", 11, "bold"),
    fg="white",
    relief="flat",
    bd=0,
    pady=7,
    cursor="hand2",
)
action.grid(row=4, column=0, sticky="ew", pady=(13, 0))
pause_button = ttk.Button(root, text="Pause", command=lambda: stop(True))
pause_button.grid(row=4, column=1, sticky="nsew", padx=(8, 0), pady=(13, 0))
from tkinter import filedialog, messagebox

from sessions import Session, changefolder

session = Session()
previous = None
pref = here / "whisper-enabled.txt"
available = (here / "models" / "medium" / ".ready").exists() or "--test-ui" in sys.argv
enabled = tk.BooleanVar(
    value=available and pref.exists() and pref.read_text().strip() == "yes"
)


def choose():
    global videos
    path = filedialog.askdirectory(
        parent=root,
        title="Save recordings and transcripts together",
        initialdir=videos,
        mustexist=True,
    )
    if not path:
        return
    try:
        changefolder(Path(path), wcap, recording)
        videos = getfolder()
        location.config(text=str(videos))
    except (OSError, ValueError) as ex:
        messagebox.showerror("Recording folder", str(ex), parent=root)


def folder():
    try:
        os.startfile(str(videos))
    except OSError:
        messagebox.showerror("Folder unavailable", str(videos), parent=root)


def toggle():
    pref.write_text("yes" if enabled.get() else "no")
    if enabled.get() and recording():
        begin(recording())
    if not enabled.get():
        session.finish()


def begin(f):
    if not f or session.job:
        return
    try:
        session.launch(f)
        if f in parts:
            texts.append(session.file)
    except OSError:
        enabled.set(False)
        whisperStatus.config(text="Could not start Whisper. Check the folder.")


def update_session(f):
    global previous
    action.config(state="disabled" if not f and (session.job or starting_until) else "normal")
    if f != previous:
        if previous:
            session.finish()
        previous = f
        if f and enabled.get():
            begin(f)
    if session.job:
        code = session.job.poll()
        if code is not None:
            session.job = None
            whisperStatus.config(
                text="Transcript saved"
                if code == 0
                else "Whisper stopped unexpectedly. Check audio."
            )
            if code or f:
                enabled.set(False)
        elif session.finishing:
            whisperStatus.config(text="Finishing transcript…")
        elif session.file.exists():
            whisperStatus.config(text="Whisper active • " + session.file.name)
        else:
            whisperStatus.config(text="Starting Whisper…")
    check.config(
        state="disabled"
        if not available or (session.job and session.finishing)
        else "normal"
    )
    if not available:
        whisperStatus.config(text="Run Setup.cmd and choose Y to install Whisper.")
    change.config(state="disabled" if f or starting_until else "normal")
    current = session.file
    view.config(state="normal" if current and current.exists() else "disabled")


def open_txt():
    file = session.file
    if file and file.exists():
        os.startfile(str(file))


def close():
    if saving:
        note.config(text="Please wait while the recording is saved.")
    elif starting_until or recording() or paused:
        root.deiconify()
        root.lift()
        note.config(text="Stop recording before closing the controls.")
    elif session.job:
        note.config(text="Wait for the transcript before closing.")
    else:
        root.withdraw()


root.protocol("WM_DELETE_WINDOW", close)
ttk.Button(root, text="Open folder", command=folder).grid(row=0, column=1, sticky="e")
style = ttk.Style(root)
style.configure(
    "Speech.TCheckbutton", background=bg, foreground="white", font=("Segoe UI", 10)
)
style.map(
    "Speech.TCheckbutton",
    background=[("active", bg)],
    foreground=[("disabled", "#aab9d2"), ("active", "white")],
)
check = ttk.Checkbutton(
    root,
    text="Whisper with recording",
    variable=enabled,
    command=toggle,
    style="Speech.TCheckbutton",
)
check.grid(row=6, column=0, sticky="w", pady=(10, 0))
view = ttk.Button(root, text="Open TXT", command=open_txt)
view.grid(row=6, column=1, sticky="e", pady=(10, 0))
whisperStatus = label("Optional • Saves a matching TXT beside the MP4", 9, "#8edbd0")
whisperStatus.grid(row=7, column=0, columnspan=2, sticky="w", pady=(2, 10))
label("Save video and transcript in", 9, "#bfcede", True).grid(
    row=8, column=0, sticky="w"
)
change = ttk.Button(root, text="Change…", command=choose)
change.grid(row=8, column=1, sticky="e")
location = label(str(videos), 9)
location.config(wraplength=335, justify="left")
location.grid(row=9, column=0, columnspan=2, sticky="w", pady=(4, 0))
label("Meeting title (optional)", 9, "#bfcede", True).grid(row=10, column=0, sticky="w", pady=(8, 2))
meeting = ttk.Entry(root, width=38)
meeting.grid(row=11, column=0, columnspan=2, sticky="ew")

last = None
changed = 0
prev = -1


def poll():
    global last, changed, prev, videos, starting_until, cursor_move, paused, pausing
    global elapsed_before, elapsed, prior_size, saving
    root.after(750, poll)
    if getfolder() != videos:
        videos = getfolder()
        location.config(text=str(videos))
    f = recording()
    if saving and saving.done():
        meeting.config(state="normal")
        try:
            saved = saving.result()
            status.config(text="Saved", fg="#80dec4")
            detail.config(text=saved.name, wraplength=320)
            note.config(text="Open folder to view the recording.")
            if texts:
                session.file = saved.with_suffix(".txt")
            meeting.delete(0, tk.END)
            if session.file and session.file.exists():
                view.config(state="normal")
        except Exception as exc:
            status.config(text="Save failed", fg="#ff747d")
            messagebox.showerror("Recording", f"Check the original files in {videos}.\n{exc}", parent=root)
        saving = None
        parts.clear()
        texts.clear()
        elapsed_before = prior_size = 0
    if f:
        if starting_until and f not in parts:
            parts.append(f)
            prior_size = sum(p.stat().st_size for p in parts[:-1] if p.exists())
        paused = False
        starting_until = 0
    elif pausing:
        paused, pausing = True, False
        elapsed_before = elapsed
    elif starting_until and time.monotonic() >= starting_until:
        starting_until = 0
        note.config(text="No MP4 detected. Check Wcap and the save folder.")
    if cursor_move and not starting_until:
        restore_cursor(*cursor_move)
        cursor_move = None
    update_session(f)
    if f:
        stat = f.stat()
        if prev != stat.st_size:
            changed = time.monotonic()
        prev = stat.st_size
        elapsed = elapsed_before + max(0, int(time.time() - stat.st_ctime))
        clock.config(
            text="%02d:%02d:%02d" % (elapsed // 3600, elapsed // 60 % 60, elapsed % 60)
        )
        size.config(text=f"{(prior_size + prev) / 1e6:,.1f} MB")
        status.config(
            text="●  RECORDING"
            if time.monotonic() - changed < 12
            else "●  Check file growth",
            fg="#ff626b",
        )
        detail.config(text=f.name)
    if last != (f, wcap(), paused):
        ok = tray(bool(f))
        last = (f, wcap(), paused) if ok else None
        source.config(state="disabled" if f else "readonly")
        identifyBtn.config(state="disabled" if f else "normal")
        if f:
            action.config(text="■   Stop recording", bg="#cf233b", command=stop)
            note.config(text="Stop video before changing the save folder.")
        else:
            status.config(text="Ready" if wcap() else "Wcap closed", fg="#80dec4")
            detail.config(text="Choose the next recording source")
            action.config(text="Start recording", bg="#1467c4", command=start)
            note.config(text="Captures speaker audio. No microphone.")
        if not ok and wcap():
            note.config(text="Tray update unavailable.")
    if paused:
        status.config(text="Ⅱ  PAUSED", fg="#ffce72")
        detail.config(text="Resume continues this recording")
        action.config(text="▶   Resume", command=start)
        if not starting_until:
            note.config(text="Paused • Stop to save one MP4.")
    if parts and not (f or paused or starting_until or session.job or saving):
        saving = worker.submit(finalize, parts.copy(), texts.copy(), meeting.get())
    meeting.config(state="disabled" if parts or f or starting_until else "normal")
    if parts and not (f or paused or starting_until):
        action.config(state="disabled")
        change.config(state="disabled")
        status.config(text="Saving…", fg="#ffce72")
        detail.config(text="Finishing video and transcript")
        view.config(state="disabled")
    if paused or starting_until:
        source.config(state="disabled")
        change.config(state="disabled")
    pause_button.config(text="Stop" if paused else "Pause",
                        command=stop if paused else pause_recording,
                        state="normal" if (paused or f) and not starting_until and not pausing else "disabled")
    update_bar(f)
    if parts and not (f or paused or starting_until):
        controls.timer.config(text="Saving…")
        controls.play.config(state="disabled")


def pause_recording():
    stop(True)


root.update_idletasks()
root.geometry("+22+48")
if "--test-ui" in sys.argv:
    root.withdraw()
    import tempfile

    with tempfile.TemporaryDirectory(dir=here) as d:
        pref = Path(d) / "option"
        enabled.set(False)
        recording = lambda: None
        update_session(None)
        check.invoke()
        assert enabled.get() and pref.read_text() == "yes" and session.job is None
        check.invoke()
        assert not enabled.get() and pref.read_text() == "no"
        recording = lambda: Path(d) / "video.mp4"
        started = []
        session.launch = started.append
        check.invoke()
        assert started == [recording()]
        print("Checkbox on/off and managed launch passed")
        affinity = w.DWORD()
        assert u.GetWindowDisplayAffinity(u.GetParent(root.winfo_id()), c.byref(affinity))
        assert affinity.value == 0, "Controls hidden from remote and captured views"
        root.deiconify()
        root.update()
        close()
        root.update()
        assert root.state() == "normal", "Close hid the controls during capture"
        monitors = lambda: {
            "Screen 1": (-1920, 0, 0, 1080, "1"),
            "Screen 2   (main)": (0, 0, 1920, 1080, "2"),
        }
        source.set("")
        refresh()
        assert source.get() == "Screen 2   (main)"
        source.set("Screen 1")
        refresh()
        assert source.get() == "Screen 1"
        from unittest.mock import Mock

        u = Mock()
        u.FindWindowW.return_value = 42
        recording = lambda: None
        videos = Path(d)
        start()
        start()
        u.SetCursorPos.assert_called_once_with(-960, 540)
        u.PostMessageW.assert_called_once_with(42, 0x312, 2, 0)
        print("Main display, secondary selection and single queued start passed")
    root.destroy()
else:
    from controls import Controls
    controls = Controls(root, SHOW, icon(False, 0xFF1674EB), start, pause_recording, stop, folder,
                        lambda: bool(parts or starting_until or paused or recording() or session.job))
    update_bar = lambda f: controls.update(bool(f), paused, bool(starting_until or pausing),
                                           bool(session.job), clock["text"])
    poll()
    root.mainloop()
