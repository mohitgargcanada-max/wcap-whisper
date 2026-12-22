import ctypes as c
import ctypes.wintypes as w
import os
import subprocess
import sys
import time
import tkinter as tk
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


def icon(red):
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
                else (0xFFEF233C if red else 0xFF64748B)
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
old = u.FindWindowW(None, title)
if old and "--test-ui" not in sys.argv:
    u.ShowWindow(old, 9)
    u.SetForegroundWindow(old)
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
    source["values"] = [zoom, *screens]
    if source.get() not in source["values"]:
        source.set(zoom)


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


def start():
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
        u.PostMessageW(wcap(), 0x312, 1, 0)
    else:
        if target not in monitors():
            return refresh()
        a, b, d, e, _ = monitors()[target]
        pt = w.POINT()
        u.GetCursorPos(c.byref(pt))
        try:
            if not u.SetCursorPos((a + d) // 2, (b + e) // 2):
                return
            u.SendMessageW(wcap(), 0x312, 2, 0)
        finally:
            u.SetCursorPos(pt.x, pt.y)
    note.config(text="Starting…")
    root.after(
        3500,
        lambda: (
            None
            if recording()
            else note.config(text="No recording detected. Check Wcap.")
        ),
    )


def stop():
    if wcap():
        u.PostMessageW(wcap(), 1026, 0, 0)
    session.finish()
    note.config(text="Stopping video…")


action = tk.Button(
    root,
    font=("Segoe UI", 11, "bold"),
    fg="white",
    relief="flat",
    bd=0,
    pady=7,
    cursor="hand2",
)
action.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(13, 0))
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
    except OSError:
        enabled.set(False)
        whisperStatus.config(text="Could not start Whisper. Check the folder.")


def update_session(f):
    global previous
    action.config(state="disabled" if not f and session.job else "normal")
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
    change.config(state="disabled" if f else "normal")
    current = session.file
    view.config(state="normal" if current and current.exists() else "disabled")


def open_txt():
    file = session.file
    if file and file.exists():
        os.startfile(str(file))


def close():
    if session.job or recording():
        root.iconify()
    else:
        root.destroy()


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

last = None
changed = 0
prev = -1


def poll():
    global last, changed, prev, videos
    root.after(750, poll)
    if getfolder() != videos:
        videos = getfolder()
        location.config(text=str(videos))
    f = recording()
    update_session(f)
    if f:
        stat = f.stat()
        if prev != stat.st_size:
            changed = time.monotonic()
        prev = stat.st_size
        elapsed = max(0, int(time.time() - stat.st_ctime))
        clock.config(
            text="%02d:%02d:%02d" % (elapsed // 3600, elapsed // 60 % 60, elapsed % 60)
        )
        size.config(text=f"{prev / 1e6:,.1f} MB")
        status.config(
            text="●  RECORDING"
            if time.monotonic() - changed < 12
            else "●  Check file growth",
            fg="#ff626b",
        )
        detail.config(text=f.name)
    if last != (f, wcap()):
        ok = tray(bool(f))
        last = (f, wcap()) if ok else None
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


root.update_idletasks()
root.geometry("+22+48")
u.SetWindowDisplayAffinity(u.GetParent(root.winfo_id()), 0x11)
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
    root.destroy()
else:
    poll()
    root.mainloop()
