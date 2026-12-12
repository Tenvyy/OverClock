"""
OverClock launcher - this is what becomes OverClock.exe.

It runs app/overclock.py from disk, so the app can be updated with OverClock Updater.exe
without rebuilding the exe. Keep the 'app' folder next to OverClock.exe.
"""
import glob
import os
import shutil
import sys
import threading
import time
import traceback

# The imports below are only here so PyInstaller bundles these standard-library modules into the exe;
# overclock.py is loaded from disk at runtime, and future updates may need any of them.
import base64, collections, colorsys, copy, ctypes, ctypes.wintypes, dataclasses, datetime  # noqa: F401,E401
import decimal, enum, fractions, functools, hashlib, itertools, json, logging, math, queue  # noqa: F401,E401
import random, re, statistics, string, struct, subprocess, textwrap, typing, uuid, webbrowser, zlib  # noqa: F401,E401
import urllib.parse, urllib.request  # noqa: F401,E401
import tkinter, tkinter.filedialog, tkinter.font, tkinter.messagebox, tkinter.ttk  # noqa: F401,E401

try:
    import winreg  # noqa: F401
except ImportError:
    pass

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
APP_DIR = os.path.join(BASE, "app")
APP_FILE = os.path.join(APP_DIR, "overclock.py")
BACKUPS = os.path.join(APP_DIR, "backups")
LOG_DIR = os.path.join(os.environ.get("APPDATA", BASE), "OverClock")
LOG_FILE = os.path.join(LOG_DIR, "error.log")


def log(text):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}]\n{text}\n")
    except Exception:
        pass


def hook_errors():
    """Errors inside the app have no console (windowed exe), so write them to a log file."""
    tkinter.Tk.report_callback_exception = lambda self, exc, val, tb: log("".join(traceback.format_exception(exc, val, tb)))
    threading.excepthook = lambda a: log("".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))


def dialog(kind, text):
    """kind: 'error', 'info' or 'yesno'."""
    root = tkinter.Tk()
    root.withdraw()
    try:
        if kind == "yesno":
            return tkinter.messagebox.askyesno("OverClock", text)
        if kind == "info":
            return tkinter.messagebox.showinfo("OverClock", text)
        return tkinter.messagebox.showerror("OverClock", text)
    finally:
        root.destroy()


def latest_backup():
    files = sorted(glob.glob(os.path.join(BACKUPS, "overclock_*.py")))  # names start with a timestamp
    return files[-1] if files else None


def main():
    hook_errors()
    if not os.path.isfile(APP_FILE):
        dialog("error", f"Couldn't find the app file:\n{APP_FILE}\n\nKeep the 'app' folder next to OverClock.exe.")
        return
    try:
        with open(APP_FILE, encoding="utf-8") as fh:
            code = compile(fh.read(), APP_FILE, "exec")
        exec(code, {"__name__": "__main__", "__file__": APP_FILE})
    except SystemExit:
        raise
    except BaseException:
        err = traceback.format_exc()
        log(err)
        text = f"OverClock couldn't start.\n\n{err.strip().splitlines()[-1]}\n\nDetails were saved to:\n{LOG_FILE}"
        backup = latest_backup()
        if backup and dialog("yesno", text + "\n\nRestore the previous version now?"):
            shutil.copy2(backup, APP_FILE)
            dialog("info", "Previous version restored. Start OverClock again.")
        elif not backup:
            dialog("error", text)


if __name__ == "__main__":
    main()
