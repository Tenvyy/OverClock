"""
OverClock Updater - installs a new overclock.py into OverClock's app folder, with a backup and roll back.
Keep this next to OverClock.exe (inside the same folder as the 'app' folder).

It looks for a new overclock*.py in your Downloads folder (and in an 'updates' folder next to it),
or you can browse to one.
"""
import ctypes
import glob
import os
import re
import shutil
import sys
import time
import tkinter as tk
from tkinter import filedialog

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
APP_DIR = os.path.join(BASE, "app")
APP_FILE = os.path.join(APP_DIR, "overclock.py")
BACKUPS = os.path.join(APP_DIR, "backups")
UPDATES = os.path.join(BASE, "updates")
DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
VERSION_RE = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']', re.M)
KEEP = 10  # backups to keep


# ---------------------------------------------------------------- core logic (no UI)
def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def version_of(path):
    try:
        m = VERSION_RE.search(read_text(path))
        return m.group(1) if m else "?"
    except (OSError, UnicodeDecodeError):
        return "?"


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def validate(path):
    """Raise ValueError if the file isn't a usable OverClock build; otherwise return its version."""
    try:
        src = read_text(path)
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"Can't read the file: {e}")
    if 'APP_NAME = "OverClock"' not in src or "class App" not in src:
        raise ValueError("This doesn't look like an OverClock file.")
    try:
        compile(src, path, "exec")
    except SyntaxError as e:
        raise ValueError(f"The file has a syntax error (line {e.lineno}): {e.msg}")
    m = VERSION_RE.search(src)
    return m.group(1) if m else "?"


def find_candidates():
    """New overclock*.py files in 'updates' and Downloads, newest first."""
    found = []
    for folder in (UPDATES, DOWNLOADS):
        found += glob.glob(os.path.join(folder, "overclock*.py"))
    found = [p for p in found if os.path.abspath(p) != os.path.abspath(APP_FILE)]
    return sorted(found, key=os.path.getmtime, reverse=True)


def backups():
    """Backup files, oldest to newest (their names start with a timestamp)."""
    return sorted(glob.glob(os.path.join(BACKUPS, "overclock_*.py")))


def _replace_app(src):
    tmp = APP_FILE + ".new"
    shutil.copyfile(src, tmp)
    os.replace(tmp, APP_FILE)


def install(path):
    """Back up the current app, then install `path`. Returns (old_version, new_version)."""
    new_v = validate(path)
    old_v = version_of(APP_FILE) if os.path.isfile(APP_FILE) else None
    os.makedirs(APP_DIR, exist_ok=True)
    if old_v is not None:
        os.makedirs(BACKUPS, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        shutil.copy2(APP_FILE, os.path.join(BACKUPS, f"overclock_{stamp}_v{old_v}.py"))
        for old in backups()[:-KEEP]:
            os.remove(old)
    _replace_app(path)
    return old_v, new_v


def rollback():
    """Go back to the newest backup. Returns (version_replaced, version_restored)."""
    files = backups()
    if not files:
        raise ValueError("There's no earlier version to go back to.")
    chosen = files[-1]
    validate(chosen)
    cur_v = version_of(APP_FILE)
    if os.path.isfile(APP_FILE):
        discarded = os.path.join(BACKUPS, "discarded")
        os.makedirs(discarded, exist_ok=True)
        shutil.move(APP_FILE, os.path.join(discarded, f"overclock_{time.strftime('%Y%m%d-%H%M%S')}_v{cur_v}.py"))
    _replace_app(chosen)
    os.remove(chosen)
    return cur_v, version_of(APP_FILE)


# ---------------------------------------------------------------- UI
BG, FIELD, TEXT, MUTED, EDGE = "#07070c", "#12121b", "#f2f2fa", "#8a8aa3", "#1f1f2e"
ACCENT, OK, BAD = "#00e5d4", "#39ff14", "#ff2d95"
FONT = "Segoe UI"


class UpdaterApp:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.root = tk.Tk()
        self.root.title("OverClock Updater")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.manual = None  # file picked with BROWSE
        self.candidate = None

        pad = dict(padx=18)
        tk.Label(self.root, text="OverClock Updater", bg=BG, fg=ACCENT,
                 font=(FONT, 15, "bold", "italic")).pack(anchor="w", pady=(16, 2), **pad)
        tk.Label(self.root, text="Install a new overclock.py. Your old version is backed up first.",
                 bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", **pad)

        info = tk.Frame(self.root, bg=BG)
        info.pack(fill="x", pady=(14, 0), **pad)
        info.columnconfigure(1, weight=1)
        self.installed = self._row(info, 0, "INSTALLED")
        self.found = self._row(info, 1, "UPDATE FILE")
        self.state = self._row(info, 2, "STATUS")

        btns = tk.Frame(self.root, bg=BG)
        btns.pack(fill="x", pady=(16, 18), **pad)
        self._button(btns, "INSTALL UPDATE", self.do_install, filled=True).pack(side="left")
        self._button(btns, "BROWSE...", self.browse).pack(side="left", padx=8)
        self._button(btns, "ROLL BACK", self.do_rollback).pack(side="left")

        self.root.bind("<FocusIn>", lambda e: self.scan())
        self.scan()

    def _row(self, parent, r, name):
        tk.Label(parent, text=name, bg=BG, fg="#6c6c88", font=(FONT, 8, "bold")).grid(
            row=r, column=0, sticky="nw", pady=3, padx=(0, 14))
        lbl = tk.Label(parent, text="", bg=BG, fg=TEXT, font=(FONT, 9), justify="left", anchor="w", wraplength=320)
        lbl.grid(row=r, column=1, sticky="w", pady=3)
        return lbl

    def _button(self, parent, text, cmd, filled=False):
        b = tk.Label(parent, text=text, cursor="hand2", padx=14, pady=7, font=(FONT, 9, "bold"),
                     bg=ACCENT if filled else FIELD, fg="#000000" if filled else ACCENT,
                     highlightthickness=1, highlightbackground=ACCENT if filled else EDGE)
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def say(self, text, color=TEXT):
        self.state.configure(text=text, fg=color)

    def scan(self):
        installed = version_of(APP_FILE) if os.path.isfile(APP_FILE) else None
        if installed is None:
            self.installed.configure(text="Not found - keep this next to the 'app' folder", fg=BAD)
        else:
            self.installed.configure(text=f"v{installed}", fg=TEXT)
        if self.manual and os.path.isfile(self.manual):
            self.candidate = self.manual
        else:
            found = find_candidates()
            self.candidate = found[0] if found else None
        if not self.candidate:
            self.found.configure(text="None found - download the new overclock.py, then click here", fg=MUTED)
            return
        v = version_of(self.candidate)
        name = os.path.basename(self.candidate)
        where = os.path.basename(os.path.dirname(self.candidate)) or "folder"
        self.found.configure(text=f"{name}  (v{v}, in {where})", fg=TEXT)
        if installed and v != "?" and installed != "?":
            if vkey(v) > vkey(installed):
                self.say("Newer version ready to install.", OK)
            elif vkey(v) == vkey(installed):
                self.say("Same version as the one installed.", MUTED)
            else:
                self.say("This file is older than the installed version.", BAD)

    def browse(self):
        path = filedialog.askopenfilename(title="Choose the new overclock.py", initialdir=DOWNLOADS,
                                          filetypes=[("Python file", "*.py"), ("All files", "*.*")])
        if path:
            self.manual = path
            self.scan()

    def do_install(self):
        if not self.candidate:
            self.say("Pick or download an update file first.", BAD)
            return
        try:
            old_v, new_v = install(self.candidate)
        except (ValueError, OSError) as e:
            self.say(str(e), BAD)
            return
        self.manual = None
        self.scan()
        change = f"v{old_v} -> v{new_v}" if old_v else f"v{new_v}"
        self.say(f"Updated {change}. Restart OverClock to use it.", OK)

    def do_rollback(self):
        try:
            cur_v, back_v = rollback()
        except (ValueError, OSError) as e:
            self.say(str(e), BAD)
            return
        self.scan()
        self.say(f"Rolled back v{cur_v} -> v{back_v}. Restart OverClock to use it.", OK)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    UpdaterApp().run()
