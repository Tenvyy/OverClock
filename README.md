# OverClock V3

A Windows auto clicker and macro recorder with an updater and version rollback support. Current version: **3.5.1**.

> **Use with caution:** OverClock can be configured for click rates from 0.1 up to 100,000 clicks per second. Start with a low rate. Very high rates may cause unexpected behavior or violate the rules of the app or game you use it with. Use it at your own risk.

## What's inside

OverClock has three tabs.

**AUTO** is the auto clicker.
- Click speed, optional jitter, MAX speed, button, single or double click, repeat count, and a fixed or cursor target.
- **Toggle or hold mode.** Toggle starts and stops with your hotkey. Hold clicks only while you hold the hotkey or a mouse button.
- **Start later.** Start after a countdown (IN) or at a clock time (AT).
- **INTERVAL** to click once per time gap instead of at a speed. Type any number and pick MS, SEC, MIN, HR or DAY: every 250 milliseconds, every 30 seconds, every 2 hours, every day.
- **Profiles** to save and switch between sets of click settings.
- **Fail-safes:** CORNER (shove the cursor into the top-right corner to stop everything), APP LOCK, and AUTO-CLOSE.

**MACRO** is a TinyTask-style recorder.
- Record with **F7**, play with **F8**. Choose a speed and a repeat count.
- A step editor and a macro library (`.ocm` files).
- Start later works for macros too.

**TOOLS** holds the extras.
- **CPS tester** with a clickable RGB button, live time, CPS, average, peak, FPS, steadiness and best, plus 5, 10, 30 and 60 second tests.
- **Snippet library** to copy or type saved text.
- **Stats** for today, all time and your tester bests.
- **Profiles** manager.

Press **?** in the app for the built-in help.

## Download and run on Windows

1. Download the [latest release](https://github.com/Tenvyy/OverClock/releases/latest) ZIP.
2. Extract the ZIP using **Extract All**. Do not run the program from inside the ZIP.
3. Open the extracted **dist** folder.
4. Double-click **OverClock.exe**.

**Python is not required to run the packaged Windows download.** The executable bundles the Python runtime it needs. Keep **OverClock.exe**, **OverClock Updater.exe**, and the **app** folder together inside **dist**; the launcher reads the app code from that folder.

## Updating OverClock

The updater saves a backup before replacing the app code and supports rolling back to an earlier version. Your settings, profiles, snippets and stats are kept.

1. Download the new **overclock.py**, either from the newest release ZIP (in **dist/app**) or straight from this repository.
2. Close OverClock if it is running.
3. Run **OverClock Updater.exe** from your installed **dist** folder.
4. Select the new **overclock.py** if the updater does not find it automatically. It checks your Downloads folder.
5. Choose **Install Update**. Reopen OverClock when it finishes.

Keep the updater and app folder beside **OverClock.exe**. Do not move the executable out of **dist**.

## Building from source

Python 3 is needed only if you want to build the Windows executables yourself. Install Python from the [official Python downloads page](https://www.python.org/downloads/). Then run **build_exe.bat** from the project folder. The script installs PyInstaller and builds the executables into **dist**.

## Included files

- **overclock.py** — the application code (v3.2)
- **launcher.py** — the launcher that becomes **OverClock.exe**
- **updater.py** — the updater and rollback tool that becomes **OverClock Updater.exe**
- **build_exe.bat** — builds both executables into **dist**
- **dist/OverClock.exe**, **dist/OverClock Updater.exe**, **dist/app/overclock.py** — created by the build and included in the release ZIP
