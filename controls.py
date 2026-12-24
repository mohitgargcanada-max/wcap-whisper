"""Persistent controls for the WCap Whisper panel."""
import ctypes as c
import tkinter as tk

u = c.windll.user32
shell = c.windll.shell32
com = c.windll.comctl32
P = c.c_void_p
CALLBACK = c.WINFUNCTYPE(c.c_ssize_t, P, c.c_uint, P, c.c_ssize_t, P, P)
com.DefSubclassProc.argtypes = [P, c.c_uint, P, c.c_ssize_t]
com.DefSubclassProc.restype = c.c_ssize_t
TRAY = 0x8000 + 78
BG = "#101b2b"


class Controls:
    def __init__(self, root, show_message, icon, start, pause, stop, folder, busy):
        self.root = root
        self.busy = busy
        bar = self.bar = tk.Toplevel(root)
        bar.title("WCap floating controls")
        bar.overrideredirect(True)
        bar.attributes("-topmost", True)
        bar.configure(bg=BG, padx=6, pady=5)
        self.timer = tk.Label(bar, bg=BG, fg="#88e4d3", text="⠿  READY",
                              font=("Segoe UI", 10, "bold"), cursor="fleur", padx=8)
        self.timer.pack(side="left")
        self.timer.bind("<Button-1>", self.grab)
        self.timer.bind("<B1-Motion>", self.drag)

        def button(text, fn, color="#273b54"):
            b = tk.Button(bar, text=text, command=fn, bg=color, fg="white",
                          font=("Segoe UI", 10, "bold"), activebackground="#395677",
                          activeforeground="white", disabledforeground="#8391a3",
                          bd=0, padx=9, pady=5, cursor="hand2")
            b.pack(side="left", padx=2)
            return b

        self.play = button("▶ Start", start, "#1366c5")
        self.pause = button("Ⅱ Pause", pause)
        self.stop = button("■ Stop", stop)
        button("Folder", folder)
        button("Controls", self.show)
        button("✕", bar.withdraw)  # hides the bar; the tray icon brings it back
        bar.update_idletasks()
        bar.geometry(f"+{max(0,(root.winfo_screenwidth()-bar.winfo_reqwidth())//2)}+18")
        self.menu = tk.Menu(bar, tearoff=False)
        self.menu.add_command(label="Show controls", command=self.show)
        self.menu.add_command(label="Open recordings folder", command=folder)
        self.menu.add_separator()
        self.menu.add_command(label="Exit controls", command=self.exit)
        self.pending = None
        self.hwnd = u.GetParent(root.winfo_id())
        self.show_message = show_message
        self.restarted = u.RegisterWindowMessageW("TaskbarCreated")
        self.callback = CALLBACK(self.message)
        if not com.SetWindowSubclass(self.hwnd, self.callback, 1, 0):
            raise c.WinError()
        self.notify = c.create_string_buffer(976)
        c.c_uint.from_buffer(self.notify).value = 976
        P.from_buffer(self.notify, 8).value = self.hwnd
        c.c_uint.from_buffer(self.notify, 16).value = 1
        c.c_uint.from_buffer(self.notify, 20).value = 7
        c.c_uint.from_buffer(self.notify, 24).value = TRAY
        P.from_buffer(self.notify, 32).value = icon
        (c.c_wchar * 128).from_buffer(self.notify, 40).value = "WCap Whisper • Show controls"
        self.registered = bool(shell.Shell_NotifyIconW(0, self.notify))
        self.dispatch()

    def message(self, hwnd, msg, wp, lp, ident, data):
        if msg == self.show_message:
            self.pending = "show"
        elif msg == TRAY:
            if lp == 0x202:
                self.pending = "show"
            elif lp == 0x205:
                self.pending = "menu"
        elif msg == self.restarted:
            self.pending = "register"
        else:
            return com.DefSubclassProc(hwnd, msg, wp, lp)
        return 0

    def dispatch(self):
        event, self.pending = self.pending, None
        self.root.after(100, self.dispatch)
        if event == "show":
            self.show()
        elif event == "menu":
            u.SetForegroundWindow(u.GetParent(self.bar.winfo_id()))
            self.menu.tk_popup(*self.bar.winfo_pointerxy())
        elif event == "register":
            self.registered = bool(shell.Shell_NotifyIconW(0, self.notify))

    def grab(self, e):
        self.offset = e.x_root - self.bar.winfo_x(), e.y_root - self.bar.winfo_y()

    def drag(self, e):
        x, y = self.offset
        u.SetWindowPos(u.GetParent(self.bar.winfo_id()), 0, e.x_root-x, e.y_root-y, 0, 0, 0x15)

    def show(self):
        r = self.root
        r.deiconify()
        r.update_idletasks()
        width, height = r.winfo_reqwidth(), r.winfo_reqheight()
        x = max(0, (r.winfo_screenwidth()-width)//2)
        y = max(0, (r.winfo_screenheight()-height)//2)
        r.geometry(f"{width}x{height}+{x}+{y}")
        r.lift()
        r.focus_force()
        self.bar.deiconify()
        self.bar.lift()

    def exit(self):
        if self.busy():
            self.show()
            return
        shell.Shell_NotifyIconW(2, self.notify)
        com.RemoveWindowSubclass(self.hwnd, self.callback, 1)
        self.root.destroy()

    def update(self, active, paused, waiting, job, elapsed):
        self.timer.config(text="⠿  " + ("Starting…" if waiting and not active else
                          "Pausing…" if waiting else elapsed if active else
                          "PAUSED" if paused else "READY"),
                          fg="#ff747d" if active else "#ffce72" if paused else "#88e4d3")
        self.play.config(text="▶ Resume" if paused else "▶ Start",
                         state="disabled" if active or waiting or job else "normal",
                         bg="#273b54" if active or waiting or job else "#1366c5")
        self.pause.config(state="normal" if active and not waiting else "disabled")
        self.stop.config(state="normal" if (active or paused) and not waiting else "disabled",
                         bg="#ba203b" if active or paused else "#273b54")
