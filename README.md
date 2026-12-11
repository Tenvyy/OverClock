# OverClock V2

A Windows auto-clicker with an updater and version rollback support.

> **Use with caution:** OverClock can be configured for click rates from 0.1 up to 100,000 clicks per second. Start with a low rate. Very high rates may cause unexpected behavior or violate the rules of the app or game you use it with. Use it at your own risk.

## Download and run on Windows

1. Download the [latest release](https://github.com/Tenvyy/OverClock-V2/releases/latest) ZIP.
2. Extract the ZIP using **Extract All**. Do not run the program from inside the ZIP.
3. Open the extracted **dist** folder.
4. Double-click **OverClock.exe**.

**Python is not required to run the packaged Windows download.** The executable bundles the Python runtime it needs. Keep **OverClock.exe**, **OverClock Updater.exe**, and the **app** folder together inside **dist**; the launcher reads the app code from that folder.

## Updating OverClock

The updater saves a backup before replacing the app code and supports rolling back to an earlier version.

1. Download and extract the newest release ZIP.
2. Close OverClock if it is running.
3. Run **OverClock Updater.exe** from your installed **dist** folder.
4. Select the **overclock.py** file from the extracted release (in **dist/app**) if the updater does not find it automatically.
5. Choose **Install Update**. Reopen OverClock when it finishes.

Keep the updater and app folder beside **OverClock.exe**. Do not move the executable out of **dist**.

## Building from source

Python 3 is needed only if you want to build the Windows executables yourself. Install Python from the [official Python downloads page](https://www.python.org/downloads/). Then run **build_exe.bat** from the project folder. The script installs PyInstaller and builds the executables into **dist**.

## Included files

- **dist/OverClock.exe** — application launcher
- **dist/OverClock Updater.exe** — updater and rollback tool
- **dist/app/overclock.py** — application code used by the launcher
- **launcher.py**, **updater.py**, and **overclock.py** — source files
- **build/** — PyInstaller build output
