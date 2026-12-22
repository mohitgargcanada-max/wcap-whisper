import ctypes as c
import os
import subprocess
import tempfile
import time
from ctypes import wintypes as w
from pathlib import Path

base = Path(__file__).resolve().parent
ini = base / "wcap-x64.ini"
engine = base / ".venv" / "Scripts" / "python.exe"
kernel = c.windll.kernel32
user = c.windll.user32


def getfolder():
    buf = c.create_unicode_buffer(1024)
    kernel.GetPrivateProfileStringW(
        "wcap", "OutputFolder", str(Path.home() / "Videos"), buf, len(buf), str(ini)
    )
    return Path(buf.value)


def writefolder(folder):
    if len(str(folder)) > 225:
        raise ValueError("Choose a shorter folder path.")
    with tempfile.NamedTemporaryFile(dir=folder):
        pass
    data = ini.read_bytes()
    enc = "utf-16" if data.startswith(b"\xff\xfe") else "mbcs"
    if enc != "utf-16":
        try:
            str(folder).encode("mbcs", errors="strict")
        except UnicodeEncodeError:
            ini.write_text(data.decode(enc), encoding="utf-16")
    if (
        not kernel.WritePrivateProfileStringW(
            "wcap", "OutputFolder", str(folder), str(ini)
        )
        or getfolder() != folder
    ):
        raise OSError("Wcap could not save this folder.")


def changefolder(folder, wcap, recording):
    if folder == getfolder():
        return
    if recording():
        raise ValueError("Stop the recording before changing folders.")
    old = getfolder()
    hwnd = wcap()
    pid = w.DWORD()
    if hwnd:
        thread = user.GetWindowThreadProcessId(hwnd, c.byref(pid))
        kernel.OpenProcess.restype = c.c_void_p
        proc = kernel.OpenProcess(0x1000, False, pid.value)
        if not proc:
            raise OSError("Cannot verify Wcap.")
        buf = c.create_unicode_buffer(1024)
        length = w.DWORD(len(buf))
        try:
            if (
                not kernel.QueryFullProcessImageNameW(
                    c.c_void_p(proc), 0, buf, c.byref(length)
                )
                or Path(buf.value) != base / "wcap-x64.exe"
            ):
                raise OSError("A different Wcap is open.")
        finally:
            kernel.CloseHandle(c.c_void_p(proc))
    try:
        writefolder(folder)
        if hwnd:
            if recording() or not user.IsWindowEnabled(hwnd):
                raise OSError("Close Wcap settings and stop recording first.")
            # Only the verified idle Wcap instance reloads settings.
            if not user.PostThreadMessageW(thread, 0x12, 0, 0):
                raise OSError("Could not reload Wcap.")
            for _ in range(60):
                if not wcap():
                    break
                time.sleep(0.05)
            if wcap():
                raise OSError("Wcap is busy.")
        subprocess.Popen([str(base / "wcap-x64.exe")], cwd=base)
    except Exception:
        if getfolder() != old:
            writefolder(old)
        raise


def transcript(video):
    return video.with_suffix(".txt")


class Session:
    def __init__(self):
        self.job = None
        self.file = None
        self.finishing = False

    def launch(self, video):
        self.file = transcript(video)
        if self.file.exists():
            raise FileExistsError(self.file)
        self.finishing = False
        self.job = subprocess.Popen(
            [str(engine), "-u", str(base / "live.py"), "--output", str(self.file)],
            cwd=base,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ, PYTHONUTF8="1"),
        )

    def finish(self):
        if self.job and not self.finishing:
            self.finishing = True
            try:
                self.job.stdin.write(b"\n")
                self.job.stdin.close()
            except OSError:
                pass
