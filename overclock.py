"""
OverClock - hyper-speed auto clicker for Windows (tkinter, no extra dependencies).
Runs inside OverClock.exe (via launcher.py) or directly:  py overclock.py
Update it with OverClock Updater.exe
"""
import ctypes
import json
import math
import os
import random
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes
from tkinter import font as tkfont
from tkinter import messagebox

if sys.platform != "win32":
    sys.exit("OverClock only runs on Windows.")

# Match real screen pixels on scaled displays and get ~1 ms timer resolution.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
ctypes.windll.winmm.timeBeginPeriod(1)

user32 = ctypes.windll.user32
__version__ = "3.4"
APP_NAME = "OverClock"
GITHUB_URL = "https://github.com/Tenvyy/OverClock"   # shown in Help > Links (change it here if the repository is renamed)
YOUTUBE_URL = ""   # paste the video link between the quotes when it is ready; Help > Links shows it as soon as it is not empty
SETTINGS_FILE = os.path.join(os.environ.get("APPDATA", "."), APP_NAME, "settings.json")
NOTE_FILE = os.path.join(os.environ.get("APPDATA", "."), APP_NAME, "failsafe.txt")  # left behind by the corner kill
ZOOM_MIN, ZOOM_MAX = 0.7, 2.0  # how far the window can be scaled by dragging its corner (70% - 200%)
UNIT_ORDER = ("SEC", "MIN", "HR", "DAY")  # units for the TIMER limit
UNIT_SECONDS = {"SEC": 1, "MIN": 60, "HR": 3600, "DAY": 86400}
MAX_LIMIT_S = 3650 * 86400  # the TIMER tops out at ten years

# ---------------------------------------------------------------- theme
# Black is the base; the neon palette flows around the window border, text and controls.
BG, FIELD, FIELD_HI, EDGE = "#07070c", "#12121b", "#1d1d2b", "#1f1f2e"
TEXT, MUTED, DIM = "#f2f2fa", "#8a8aa3", "#6c6c88"
# teal, bright green, red, purple, hot pink
PALETTE = [(0, 229, 212), (57, 255, 20), (255, 23, 68), (150, 50, 255), (255, 45, 149)]

# name: (font family kind, size in points at 100%, weight, slant)
FONT_SPECS = {
    "title": ("title", 17, "bold", "italic"), "big": ("title", 20, "bold", "roman"),
    "btn": ("ui", 11, "bold", "roman"), "small": ("ui", 8, "bold", "roman"),
    "body": ("ui", 9, "normal", "roman"),
    "help": ("ui", 10, "normal", "roman"), "helph": ("ui", 9, "bold", "roman"),
    "helpt": ("title", 16, "bold", "roman"), "code": ("mono", 9, "normal", "roman"),
}


def color_at(p, crisp=False):
    """Colour at position p along the looping palette. crisp=True holds each colour, then fades quickly."""
    n = len(PALETTE)
    i = int(p // 1) % n
    f = p % 1
    if crisp:
        f = min(max((f - 0.3) / 0.4, 0.0), 1.0)
    f = f * f * (3 - 2 * f)
    a, b = PALETTE[i], PALETTE[(i + 1) % n]
    return "#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3))


# friendly names for the hotkey button (Tk calls the "-" key "minus", and so on)
KEY_NAMES = {
    "minus": "-", "equal": "=", "plus": "+", "bracketleft": "[", "bracketright": "]", "semicolon": ";",
    "apostrophe": "'", "quoteright": "'", "comma": ",", "period": ".", "slash": "/", "backslash": "\\",
    "grave": "`", "quoteleft": "`", "asterisk": "*", "space": "SPACE", "Prior": "PAGE UP", "Next": "PAGE DOWN",
    "Return": "ENTER", "BackSpace": "BACKSPACE", "Escape": "ESC", "Delete": "DEL", "Insert": "INS",
    "Caps_Lock": "CAPS", "Tab": "TAB", "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT",
    "Control_L": "CTRL", "Control_R": "CTRL", "Shift_L": "SHIFT", "Shift_R": "SHIFT",
    "Alt_L": "ALT", "Alt_R": "ALT", "KP_Add": "NUM +", "KP_Subtract": "NUM -", "KP_Multiply": "NUM *",
    "KP_Divide": "NUM /", "KP_Enter": "NUM ENTER", "KP_Decimal": "NUM .",
}


def key_label(keysym):
    if keysym in KEY_NAMES:
        return KEY_NAMES[keysym]
    if keysym.startswith("KP_") and len(keysym) == 4 and keysym[3].isdigit():
        return "NUM " + keysym[3]
    return keysym.upper()


def fmt_dur(sec):
    """Seconds -> 00:09:58, or 1d 02:03:04 once it passes a day (rounds up so a live countdown never shows 0)."""
    sec = int(math.ceil(sec))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"{d}d {h:02}:{m:02}:{s:02}" if d else f"{h:02}:{m:02}:{s:02}"


def log_error(msg):
    try:
        folder = os.path.dirname(SETTINGS_FILE)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "error.log"), "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}\n")
    except Exception:
        pass


def lighten(h, k):
    r, g, b = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
    return "#%02x%02x%02x" % (int(r + (255 - r) * k), int(g + (255 - g) * k), int(b + (255 - b) * k))


# ---------------------------------------------------------------- help text
# Each topic is (key, title, blocks). Blocks: p = paragraph, h = small heading, steps = numbered list,
# li = bullet list, tip = highlighted note. Text between `backticks` is shown as code.
HELP_TOPICS = [
    ("BASICS", [
        ("quick", "Quick start", [
            ("p", "OverClock clicks for you at whatever speed you set, until you stop it."),
            ("steps", [
                "Set your speed in CPS (clicks per second) with the number box or the slider.",
                "Choose the mouse button and where to click. CURSOR clicks wherever your mouse is.",
                "Point your mouse at the game, then press START or your hotkey (F6 unless you changed it).",
                "Press the hotkey again, or the red STOP button, to stop.",
            ]),
            ("tip", "Start around 20-30 CPS. Many games limit how fast you can act, so extra clicks may do "
                    "nothing, and some games don't allow auto clickers. Use it at your own risk."),
            ("tip", "Emergency exit: push the mouse into the top-right corner of the screen and hold it there. "
                    "OverClock closes (instantly while it is clicking). More under Fail-safes."),
            ("tip", "The three tabs at the top switch menus: AUTO (this one), MACRO (record and replay what you do) "
                    "and TOOLS (CPS tester, snippets, stats and profiles). The little dot beside the ? is green when "
                    "OverClock is ready and pink while it is busy."),
            ("tip", "Only want it to click while you hold something down? Set MODE to HOLD. Want it to start by "
                    "itself in a while? Turn on LATER. Both are in the CLICKING topics."),
        ]),
        ("hotkey", "Hotkey", [
            ("p", "OverClock has three hotkeys. They work from anywhere, even while a game is in front."),
            ("li", [
                "F6 starts and stops clicking (AUTO and TOOLS menus).",
                "F7 starts and stops recording a macro (MACRO view).",
                "F8 starts and stops playing it back (MACRO view).",
            ]),
            ("h", "Change one"),
            ("steps", [
                "In the AUTO menu click HOTKEY (next to START). In the MACRO menu click REC KEY or PLAY KEY.",
                "Press the key you want. Esc cancels.",
                "The new key shows on the big button and is saved automatically.",
            ]),
            ("li", [
                "Any of the three keys stops whatever is running, or cancels a start that is waiting (LATER), so "
                "one press always stops it.",
                "In HOLD mode the clicker key works differently: it clicks only while you hold it. See Hold mode.",
                "To start something, a key only works in its own view. That way a stray press can't start the "
                "wrong thing.",
                "Two hotkeys can't share a key, and the Windows key can't be used.",
                "Pick keys your game doesn't use. Your hotkeys are never recorded into a macro.",
                "If a hotkey is a key you can type (like - or a letter), OverClock ignores it while you're "
                "typing in one of its own boxes.",
                "If it does nothing, another program may be using that key. Choose a different one.",
            ]),
        ]),
    ]),
    ("CLICKING", [
        ("speed", "Speed and MAX", [
            ("h", "CPS box and slider"),
            ("p", "CPS means clicks per second. Type any number from 0.1 to 100,000, or drag the slider "
                  "(1 to 1,000). The slider is logarithmic, so low speeds are easy to set precisely."),
            ("p", "For clicking much slower than that (once a minute, once an hour), turn on EVERY instead. "
                  "It sets the time between clicks."),
            ("p", "While clicking, the bottom-left shows your actual CPS, and the time left if STOP AFTER is on. "
                  "If the CPS is lower than what you typed, your PC or the game can't keep up."),
            ("h", "MAX"),
            ("p", "MAX removes the speed limit and sends clicks in rapid bursts as fast as Windows allows. "
                  "It can lag your PC or the game, so use short bursts. The CPS box and Jitter are ignored "
                  "while MAX is on. Press your hotkey to stop, or set a short STOP AFTER so it stops itself."),
        ]),
        ("jitter", "Jitter", [
            ("h", "What it does"),
            ("p", "Jitter randomizes the gap between clicks. With jitter off, 20 CPS is a click exactly every "
                  "50 ms. With 20% jitter, each gap is a random length between 40 and 60 ms. Your average "
                  "speed stays the same."),
            ("h", "What it's for"),
            ("p", "It makes your clicking look less machine-perfect, since a perfectly even rhythm is the "
                  "clearest sign of an auto clicker. It does not make you faster, and it can't guarantee a "
                  "game won't notice."),
            ("h", "How to use it"),
            ("steps", [
                "Click JITTER so it lights up.",
                "Type a percentage in the box next to it (0 to 90). 10-20% is typical; bigger means more "
                "variation.",
                "Click JITTER again to turn it off for perfectly even clicks.",
            ]),
            ("tip", "Jitter does nothing in MAX mode, and has little visible effect at very high speeds, "
                    "where clicks are sent in batches."),
        ]),
        ("button", "Button and click type", [
            ("h", "Button"),
            ("p", "LEFT, MID or RIGHT chooses which mouse button gets clicked."),
            ("h", "1X and 2X"),
            ("p", "1X is a normal click. 2X makes every click a double-click, so the real number of presses "
                  "is double your CPS."),
        ]),
        ("repeat", "Repeat", [
            ("p", "Controls when clicking ends by itself. (STOP AFTER can end it too, whichever comes first.)"),
            ("li", [
                "FOREVER keeps going until you press STOP or your hotkey.",
                "COUNT stops after the number of clicks you type in the box. With 2X, each double-click "
                "counts once.",
            ]),
            ("p", "When a run ends, the bottom-left shows LAST RUN and how many clicks were sent. It says "
                  "TIME UP if the timer ended it, or STOPPED and the reason if a fail-safe did."),
        ]),
        ("every", "Every (interval)", [
            ("p", "EVERY clicks once per interval instead of at a speed. Use it for slow, patient clicking: one click every 10 seconds, every 30 minutes, every few hours or days."),
            ("steps", [
                "Click EVERY, beside MAX, so it lights up.",
                "Type a number in the big box. It is now a time, not a CPS.",
                "Click the unit under the box (SEC, MIN, HR or DAY) to switch between them.",
                "Press START. The first click goes out right away, then one every interval.",
            ]),
            ("li", [
                "While it waits, the bottom-left shows how many clicks were sent and when the next one is due.",
                "EVERY and MAX can't both be on: turning one on turns the other off. The speed slider is ignored "
                "while EVERY is on.",
                "Jitter still works. With 20% jitter, each wait varies by up to 20% either way.",
                "STOP AFTER, COUNT and every fail-safe work as usual. EVERY 10 SEC with STOP AFTER 5 MIN sends "
                "30 clicks.",
                "Decimals work: 0.5 with MIN is every 30 seconds. The longest wait is 10 years.",
                "OverClock must stay open, and the PC awake, while it waits.",
            ]),
            ("tip", "EVERY is not STOP AFTER. EVERY sets the gap between clicks. STOP AFTER sets how long the whole "
                    "run lasts."),
        ]),
        ("timer", "Stop after", [
            ("p", "STOP AFTER stops clicking by itself after a set time. It sits on the right, beside the CPS box."),
            ("steps", [
                "Click STOP AFTER so it lights up.",
                "Type a number in the box beside it. (To click once per interval instead, use EVERY.)",
                "Click the unit (SEC, MIN, HR or DAY) to switch between them.",
                "Press START. The bottom-left counts down the time left.",
            ]),
            ("li", [
                "The run ends at whichever comes first: the timer, or your COUNT if you picked COUNT.",
                "When time runs out it shows TIME UP and how many clicks were sent.",
                "Decimals work: 1.5 with MIN is 90 seconds. The longest it allows is 10 years.",
                "Turn STOP AFTER off for no time limit.",
            ]),
        ]),
        ("target", "Target and PICK", [
            ("li", [
                "CURSOR clicks wherever your mouse currently is, so you can move it around freely. With APP "
                "LOCK on, clicking stops if you switch to a different app.",
                "FIXED clicks one spot on the screen, set with X and Y.",
            ]),
            ("h", "How FIXED behaves"),
            ("p", "OverClock moves the mouse to your spot and clicks there. While CORNER is on (it is by "
                  "default), it lets go of the mouse whenever you move it: clicking pauses while you move, and "
                  "carries on at the spot about a fifth of a second after you stop. So you can still use the "
                  "mouse, and reach the kill corner, while it runs."),
            ("p", "With CORNER off, OverClock puts the mouse back on the spot before every click, so you can't "
                  "use the mouse for anything else until you stop it."),
            ("h", "PICK"),
            ("p", "Click PICK and your screen dims. Click the spot you want (Esc cancels). It fills in X and Y "
                  "and switches to FIXED for you. You can also type X and Y yourself."),
            ("li", [
                "OverClock won't start if the FIXED spot is inside the top-right kill corner.",
                "If the game keeps moving your mouse by itself, FIXED keeps pausing and never clicks. Use CURSOR "
                "instead.",
            ]),
            ("tip", "X and Y are screen pixels. 0, 0 is the top-left of your main screen; other monitors "
                    "can be negative."),
        ]),
        ("hold", "Hold mode", [
            ("p", "Normally one press of your hotkey starts clicking and the next press stops it. HOLD mode clicks "
                  "only while you hold something down, and stops the moment you let go."),
            ("steps", [
                "In the MODE row click HOLD. A chip that says BY F6 (or your hotkey) appears.",
                "Click that chip to choose what you hold: your hotkey, or a mouse button (RIGHT, MIDDLE, SIDE 1 or "
                "SIDE 2). Each click goes to the next one.",
                "Hold it. OverClock clicks until you let go.",
            ]),
            ("li", [
                "With BY F6 it works from anywhere, even with a game in front.",
                "With a mouse button it listens everywhere except on OverClock's own window, so you can still use "
                "its buttons.",
                "The button you hold can't also be the one being clicked: RIGHT while clicking the RIGHT button "
                "would let go of itself. The chip turns red and OverClock tells you.",
                "REPEAT, STOP AFTER, TARGET, jitter and every fail-safe still work, and the run still ends by itself "
                "when they say so.",
                "The big button still starts and stops normally. LATER isn't used in HOLD mode.",
                "Switching back to TOGGLE gives you the normal press-to-start behaviour.",
            ]),
            ("tip", "OverClock can't hide a mouse button from your game. Pick one your game doesn't use. SIDE 1 "
                    "and SIDE 2 are the thumb buttons some mice have, and they are usually free."),
        ]),
        ("later", "Start later", [
            ("p", "LATER makes START wait before it begins, so you can press it now and walk away, or get into "
                  "position first."),
            ("steps", [
                "In the LATER row click OFF so it says ON.",
                "Pick IN (wait this long) or AT (start at a clock time).",
                "For IN, type a number and click the unit (SEC, MIN, HR, DAY) to change it. For AT, type a time "
                "like 21:30 or 9:05 pm.",
                "Press START or your hotkey. The button turns into CANCEL and the bottom-left counts down.",
                "Press it again, or any hotkey, to cancel.",
            ]),
            ("li", [
                "OverClock checks your settings the moment you press START, so a problem (like a STOP AFTER of 0 or a "
                "FIXED spot in the kill corner) is reported at once instead of when the wait is over.",
                "With AT, a time that has already passed today means tomorrow.",
                "The wait uses the clock. If the PC was asleep and the time passed more than 30 seconds ago, "
                "OverClock does not start. It tells you it was too late.",
                "OverClock has to stay open and your safety switches still apply when it starts.",
                "The longest wait is 30 days.",
                "In the MACRO menu the same LATER row delays PLAY.",
                "LATER is never carried over: it is OFF every time you open OverClock.",
            ]),
            ("tip", "Use the CURSOR target and leave the mouse where you want it to click. Clicking starts exactly "
                    "where the mouse is at that moment."),
        ]),
        ("profiles", "Profiles", [
            ("p", "A profile saves your AUTO settings under a name, so you can switch setups in one click: a fast "
                  "one for one job, a slow careful one for another."),
            ("h", "What's in a profile"),
            ("p", "Speed (CPS and MAX), jitter, button and click type, REPEAT, TARGET, STOP AFTER and the MODE row "
                  "(TOGGLE or HOLD and what you hold)."),
            ("p", "Your safety switches and hotkeys are never part of a profile, on purpose. That way a profile "
                  "someone sends you can never turn your fail-safes off or change your keys. LATER and macros "
                  "aren't included either: a macro already keeps its own speed, repeat and pause."),
            ("h", "Using them"),
            ("steps", [
                "Set up AUTO the way you want it.",
                "Click the profile chip on the SPEED line (it says PROFILES until you pick one). The window opens.",
                "Click SAVE NEW and give it a name.",
                "Later, double-click a profile or select it and click LOAD. The < and > chips on the main window "
                "step through your profiles without opening anything.",
            ]),
            ("li", [
                "A star after the name (like Farm*) means you changed something since loading it. UPDATE saves "
                "the current settings into the selected profile.",
                "RENAME, DUPLICATE and DELETE work on the selected profile. DELETE asks first.",
                "EXPORT makes a small .ocp file you can send, and IMPORT adds one. Imported names that already "
                "exist get a number added, so nothing is overwritten.",
                "They are kept in `%APPDATA%\\OverClock\\profiles.json`. You can have up to 200.",
            ]),
        ]),
    ]),
    ("MACRO", [
        ("macro", "Macro basics", [
            ("p", "A macro is a recording of what you do with the mouse and keyboard: where you moved, what "
                  "you clicked, which keys you pressed and how long you waited. OverClock plays it back for you, "
                  "as many times as you want."),
            ("steps", [
                "Click the MACRO tab at the top of the window to open the macro menu. Click AUTO to go back.",
                "Press RECORD (or F7), do what you want repeated, then press F7 again.",
                "Press PLAY (or F8) to replay it. Press F8 again to stop.",
                "Click SAVE to keep it in your library.",
            ]),
            ("h", "The macro menu"),
            ("li", [
                "RECORD and PLAY are the big buttons. They show their hotkeys.",
                "The card under them shows the macro's name, how many steps it has and how long it is. Click it to "
                "rename. UNSAVED means it has changes you haven't saved.",
                "EDIT opens the step editor, SAVE puts it in your library, LIBRARY opens your saved macros.",
                "SPEED, REPEAT and PAUSE decide how it plays. CAPTURE decides what gets recorded.",
                "The CORNER switch is the same one as in the AUTO view.",
            ]),
            ("tip", "The macro you're working on is remembered when you close OverClock, even if you didn't save it."),
        ]),
        ("m_record", "Recording", [
            ("p", "While recording, OverClock fades and lets clicks pass through it, so everything you do goes "
                  "to the game or app underneath."),
            ("steps", [
                "Choose what to capture: MOVES (mouse movement), KEYS (keyboard) and SCROLL (mouse wheel). Turn "
                "off what you don't need for a smaller, cleaner macro.",
                "Press RECORD or F7.",
                "Do what you want repeated. The bottom-left counts the steps and time.",
                "Press F7 again to stop. The recording becomes your current macro.",
            ]),
            ("li", [
                "Your hotkeys and the Windows key are never recorded.",
                "Every recording starts a fresh macro. If the old one had unsaved changes, it is saved to your "
                "library first (named Recording ... or ... (old ...)), so nothing is ever lost.",
                "Even with MOVES off, each click remembers where it was.",
                "Recording stops by itself at 400,000 steps.",
                "If Windows won't allow the normal way of recording, OverClock switches to a simpler one that can't "
                "see the scroll wheel.",
            ]),
            ("tip", "Start recording with the mouse and windows set up the way you'll want them when you play it back."),
        ]),
        ("m_play", "Playback", [
            ("p", "Playback repeats what you recorded with the same positions and the same timing."),
            ("h", "SPEED"),
            ("p", "1x plays it as recorded, 2x twice as fast, 0.5x half speed. Type any number from 0.05 to 1000, "
                  "or drag the slider (0.1x to 100x)."),
            ("h", "REPEAT and PAUSE"),
            ("li", [
                "ONCE plays it one time. COUNT repeats it that many times. FOREVER keeps going until you stop it.",
                "PAUSE is the number of seconds to wait between runs.",
                "Speed, repeat and pause are saved with each macro.",
                "LATER (in the same list) starts playback after a wait. See Start later.",
            ]),
            ("h", "Stopping"),
            ("li", [
                "Press F8, F7 or F6, or the STOP button. Anything the macro was holding down is let go.",
                "Push the mouse into the top-right corner to close OverClock at once (the CORNER switch).",
            ]),
            ("h", "Good to know"),
            ("li", [
                "Playback uses exact screen positions. If the game window moves or changes size, clicks land in "
                "the wrong place.",
                "Games that lock the mouse to the middle of the screen (first-person view, for example) may "
                "ignore recorded mouse movement. Clicks and keys still work.",
                "If the game runs as administrator, run OverClock as administrator too, or Windows won't let it "
                "record or play into that window.",
                "The Windows key is skipped, in recording and playback.",
            ]),
            ("tip", "Only play macros you trust. A macro can do anything you could do with the mouse and keyboard."),
        ]),
        ("m_edit", "Step editor", [
            ("p", "A recording is a list of steps. The editor lets you fix one without recording it again. Click "
                  "EDIT in the macro menu to open it."),
            ("p", "Each row shows the step number, how long it waits before it happens (in milliseconds, 1000 = "
                  "one second) and what it does: MOVE, LEFT DOWN, KEY UP, SCROLL and so on."),
            ("h", "The buttons"),
            ("li", [
                "EDIT (or double-click a row): change the wait and the details of a step. With several rows "
                "selected it sets all their waits.",
                "INSERT: add a click, key press, mouse move, scroll or wait after the selected step.",
                "DELETE: remove the selected steps. A deleted step hands its wait to the next one, so everything "
                "after it keeps its timing. Deleting a WAIT removes the pause.",
                "UP and DOWN: move the selected steps.",
                "UNDO (or Ctrl+Z): takes back the last change. It remembers 50.",
            ]),
            ("h", "Tools"),
            ("li", [
                "REMOVE MOVES: delete all mouse movement. Clicks still happen at their own positions.",
                "THIN MOVES: keep every 2nd, 3rd... move of each path. Same shape, far fewer steps.",
                "CAP DELAYS: shorten every wait that is longer than a limit you choose.",
                "SET DELAYS: give the selected steps (or all of them) the same wait.",
            ]),
            ("tip", "Editing marks the macro UNSAVED until you click SAVE."),
        ]),
        ("m_lib", "Library and sharing", [
            ("p", "SAVE keeps a macro in your library, which is a folder of .ocm files. LIBRARY lists them."),
            ("li", [
                "OPEN (or double-click) loads one. NEW starts an empty one.",
                "SAVE AS saves under a new name. RENAME and DUPLICATE work on the selected macro.",
                "DELETE asks first, and can't be undone.",
                "OPEN FOLDER shows the folder: `%APPDATA%\\OverClock\\macros`.",
                "Opening or starting another macro never throws away unsaved work. It is saved to your library "
                "first.",
            ]),
            ("h", "Sharing a macro"),
            ("steps", [
                "Select it in the library and click EXPORT. That makes a single .ocm file.",
                "Send the file to your friend.",
                "They click IMPORT in their library and pick it.",
            ]),
            ("h", "Be careful with other people's macros"),
            ("p", "A macro can click and type anything. Look through a macro you were given in the step editor "
                  "before you play it. OverClock refuses files that aren't valid macros and never plays the "
                  "Windows key, but it can't tell whether a macro is harmful."),
        ]),
    ]),
    ("TOOLS", [
        ("tools", "The tools menu", [
            ("p", "Click the TOOLS tab at the top. It holds four extra tools and a summary of your clicking."),
            ("li", [
                "CPS TESTER: a big RGB button that measures how fast you, or OverClock, can click.",
                "STATS: totals, records and your tester results.",
                "SNIPPETS: saved pieces of text to copy or type for you.",
                "PROFILES: your saved AUTO setups (the same window as the chip on the AUTO menu).",
            ]),
            ("p", "Under the tiles, TODAY, ALL TIME and CPS TESTER BESTS show your numbers. They count along "
                  "while the clicker runs."),
            ("tip", "Your clicker hotkey (F6) works in the TOOLS menu too, so you can test OverClock's own clicker "
                    "in the CPS tester. Set the speed in AUTO first."),
        ]),
        ("tester", "CPS tester", [
            ("p", "The CPS tester counts clicks on its big RGB button and shows the numbers live. Open it from the "
                  "TOOLS menu (or from the STATS window)."),
            ("steps", [
                "Pick a test length: FREE (ends 2 seconds after your last click), or 5, 10, 30 or 60 seconds.",
                "Click the button. The test starts on your first click.",
                "Keep clicking. The progress bar along the bottom of the button shows the time left.",
                "When time is up a result card shows your CPS. Click again (after a moment) or press R to go again.",
            ]),
            ("h", "The numbers"),
            ("li", [
                "TIME and CLICKS: how long you have been going and how many clicks were counted.",
                "CPS: your speed right now (clicks in the last second). AVERAGE: all clicks divided by the time.",
                "PEAK: your best single second.",
                "FPS: how many times a second the tester window redraws. It stays near 60 when your PC is coping "
                "and drops when the clicking is overloading it. It is the tester's FPS, not your game's.",
                "STEADY: how even your rhythm is. 100% is perfectly even; lower means uneven gaps between clicks.",
                "BEST: your best average for the selected test length.",
                "The line under the tiles shows the time left, how many LEFT, MIDDLE and RIGHT clicks you made, "
                "and your longest pause.",
                "The graph shows your CPS over the last 30 seconds.",
            ]),
            ("h", "Testing OverClock's own clicker"),
            ("steps", [
                "Set the speed you want in the AUTO menu, then switch to TOOLS and open the tester.",
                "Click MOVE MOUSE HERE (it puts the mouse on the button) and press your hotkey.",
                "OverClock clicks the button for you. When a timed test ends, the clicker stops by itself.",
            ]),
            ("li", [
                "It counts only the clicks the tester button actually receives. At very high speeds Windows can "
                "drop clicks it can't deliver in time, so the tester may show less than OverClock sent. The "
                "bottom-left of the main window shows what OverClock sent.",
                "Each finished test is saved: see STATS. You get a NEW BEST! when you beat your best for that "
                "length.",
                "R or RESET starts over. Esc closes the window.",
            ]),
            ("tip", "A test only counts clicks that land on the big button. Clicks anywhere else in the window are "
                    "ignored."),
        ]),
        ("snippets", "Snippets", [
            ("p", "Snippets are pieces of text you use often (a chat message, a line you paste a lot). Open them "
                  "from the TOOLS menu."),
            ("steps", [
                "Click NEW, give it a name and type the text.",
                "Select it in the list. The text shows on the right.",
                "Click COPY (or double-click it) to put the text on your clipboard, ready to paste.",
            ]),
            ("h", "TYPE"),
            ("p", "TYPE types the snippet for you. Click TYPE, then click where it should go (a chat box, say). "
                  "OverClock hides and waits 3 seconds, then types it into whatever window is in front. "
                  "Press any OverClock hotkey to cancel."),
            ("li", [
                "A new line in a snippet presses Enter, so in a chat each line would send.",
                "It types exactly what the snippet says, so look through a snippet file someone sent you before "
                "using TYPE.",
                "Snippets are plain text. OverClock never runs them as anything else.",
            ]),
            ("li", [
                "EDIT, DUPLICATE and DELETE work on the selected snippet. DELETE asks first.",
                "The search box filters by name or text.",
                "EXPORT ALL makes a .ocs file with every snippet. IMPORT adds the ones in a file. Names that "
                "already exist get a number added.",
                "Up to 500 snippets of 5,000 characters. They are kept in `%APPDATA%\\OverClock\\snippets.json`.",
                "A few examples come with OverClock. Delete or change them.",
            ]),
        ]),
        ("stats", "Stats", [
            ("p", "OverClock keeps a few numbers about your clicking on this PC. Nothing is sent anywhere. Open "
                  "the window from the STATS tile in the TOOLS menu."),
            ("li", [
                "TODAY and ALL TIME: clicks sent, runs, and the time spent clicking.",
                "BEST AVG CPS: your best average over a run that lasted at least 2 seconds. PEAK CPS: your best "
                "single burst. LONGEST RUN: your longest single run.",
                "MACRO PLAYS: how many macro playbacks finished at least one run.",
                "CPS TESTER BESTS and RECENT TESTS: your best average per test length and your last 40 tests.",
            ]),
            ("li", [
                "RESET STATS wipes everything after asking first.",
                "Daily numbers are kept for 90 days. The totals are kept forever.",
                "They are saved in `%APPDATA%\\OverClock\\stats.json`. Delete that file to start over.",
            ]),
        ]),
    ]),
    ("SAFETY", [
        ("failsafes", "Fail-safes", [
            ("p", "Clicking hundreds or thousands of times a second can wreck things quickly if it lands on the "
                  "wrong thing. The SAFETY row has three switches, and they all start on. CORNER watches all "
                  "the time. APP LOCK and AUTO-CLOSE only watch while OverClock is clicking."),
            ("li", [
                "CORNER: hold the mouse in the top-right corner of the screen and OverClock closes. It works over "
                "any window.",
                "APP LOCK: clicking stops the moment a different app comes to the front.",
                "AUTO-CLOSE: any new app that opens while you're clicking is closed, and clicking stops.",
                "Playing a macro uses CORNER only, because a macro may switch between apps on purpose.",
            ]),
            ("h", "What they can't do"),
            ("li", [
                "Nothing can truly block an app from opening. Windows doesn't allow that. OverClock reacts "
                "within about a tenth of a second instead: it stops clicking and closes the new app.",
                "They can't help if your whole PC is frozen. A frozen game or a frozen OverClock window is "
                "fine. A frozen Windows is not.",
                "They are a safety net, not a guarantee. Keep your speed sensible and your hotkey handy.",
            ]),
            ("tip", "Click a switch to turn it off (it's saved). Turning them off removes that protection. "
                    "Each one has its own topic below with the details."),
        ]),
        ("corner", "Corner kill", [
            ("p", "Push the mouse into the very top-right corner of the screen (a tiny 6 pixel square) and "
                  "leave it there. OverClock shuts itself down, even if its window or your game is frozen, "
                  "because the corner watcher runs separately from the window. It doesn't matter what is "
                  "under the mouse: a game, the desktop, a browser, anything."),
            ("h", "Good to know"),
            ("li", [
                "While it is clicking or playing a macro, a split second in the corner is enough. When "
                "nothing is running, you have to hold the mouse there for about a second, so clicking the X of "
                "a maximized window works as normal.",
                "It doesn't watch while you are recording a macro.",
                "OverClock closing when you park the mouse in that corner? Turn the CORNER switch off.",
                "While the mouse is in the corner, no clicks are sent, so it can't press the close button of a "
                "window sitting there.",
                "With more than one screen, it's the top-right corner of whichever screen the mouse is on.",
                "With a FIXED target, clicking pauses while you move the mouse and carries on about a fifth of "
                "a second after you stop. That is how you get to the corner. If clicking never carries on, "
                "the game keeps moving your mouse. Use CURSOR instead.",
                "OverClock won't start if the FIXED spot is inside the corner.",
                "A macro that goes into the corner won't play. OverClock tells you. Turn CORNER off if you really "
                "need it.",
                "Next time you open OverClock, the bottom-left says it was closed by the corner.",
            ]),
        ]),
        ("lock", "App lock", [
            ("p", "When clicking starts, OverClock notes which app is in front (normally your game). If a "
                  "different app comes to the front, clicking stops within a few thousandths of a second."),
            ("li", [
                "If you start with OverClock's own START button, no game is in front yet, so it locks onto the "
                "first app you click into.",
                "Switching back to OverClock itself is fine.",
                "Another window of the same app is fine, so a second Roblox window won't stop it.",
                "It can't tell browser tabs apart. They are all one app.",
                "It isn't used for macro playback, since a macro may switch apps on purpose.",
                "When it stops you, the bottom-left names the app that came to the front.",
            ]),
        ]),
        ("close", "Auto-close", [
            ("p", "While clicking, OverClock watches for new apps. If one opens (say a click launched "
                  "something), it stops clicking, closes the new app, and shows what it closed in the "
                  "bottom-left."),
            ("h", "What it closes"),
            ("li", [
                "New apps with a visible window that opened after you pressed START, plus anything they started.",
            ]),
            ("h", "What it never touches"),
            ("li", [
                "Anything that was already running when you pressed START.",
                "Windows itself, File Explorer, Task Manager, command prompts, Python, Roblox and OverClock.",
            ]),
            ("h", "Limits"),
            ("li", [
                "Windows can't stop a program from opening, so the app is closed a moment after it appears "
                "(about 0.1 to 0.2 seconds). A few clicks can land first.",
                "A new tab or window in a browser that was already open isn't a new app, so neither this nor "
                "APP LOCK can see it. If you close your browser first, a browser that opens while clicking "
                "is caught like any other app.",
                "Apps running as administrator can't be closed unless OverClock is run as administrator too. "
                "It will still stop clicking and tell you it couldn't close it.",
                "Unsaved work in a closed app is lost, so save things before using high speeds.",
            ]),
        ]),
    ]),
    ("WINDOW", [
        ("resize", "Window and size", [
            ("p", "OverClock always stays on top of other windows, so it is never hidden behind your game. "
                  "You can still minimize it from the title bar if you want it out of the way."),
            ("p", "Make it bigger or smaller by dragging the small grip in the bottom-right corner of "
                  "the window. Everything scales together, text included."),
            ("li", [
                "You can also drag any edge or corner of the window.",
                "Double-click the grip to reset to 100%.",
                "It scales from about 70% to 200%.",
                "When you let go, the window snaps to its proportions. If you make it wider than it needs "
                "to be, the controls just stretch.",
                "Your size is remembered.",
            ]),
        ]),
        ("saved", "Saved settings", [
            ("p", "OverClock saves automatically a moment after you change anything, and again when you "
                  "close it. There is nothing to click."),
            ("h", "What's saved"),
            ("p", "Speed, MAX, timer, jitter, button, click type, repeat, target, MODE (toggle or hold), the "
                  "safety switches, the three hotkeys, which menu (AUTO, MACRO or TOOLS) you were in, the macro "
                  "playback and capture settings, the CPS tester's test length, window size and position."),
            ("h", "Profiles, snippets and stats"),
            ("p", "These are saved on their own, the moment you change them: `profiles.json`, `snippets.json` "
                  "and `stats.json` in the same folder."),
            ("h", "Macros"),
            ("p", "The macro you're working on is kept too, even if it's unsaved. Saved macros live in your library."),
            ("h", "Where"),
            ("p", "`%APPDATA%\\OverClock\\settings.json` and the `macros` folder next to it (paste that into the "
                  "File Explorer address bar to open the folder)."),
            ("tip", "To reset everything: close OverClock, delete settings.json, then open it again."),
        ]),
    ]),
    ("UPDATES", [
        ("update", "Updating OverClock", [
            ("p", "New versions install with OverClock Updater.exe, which lives next to OverClock.exe. "
                  "You never rebuild or reinstall anything."),
            ("steps", [
                "Download the new overclock.py. Your Downloads folder is best.",
                "Open OverClock Updater.exe.",
                "INSTALLED shows your current version. UPDATE FILE shows the newest overclock file it found "
                "in Downloads. If it found none, click the Updater window to refresh it, or use BROWSE... "
                "to pick the file yourself.",
                "Click INSTALL UPDATE. STATUS tells you the old and new version.",
                "Close and reopen OverClock. Its version number is in the bottom-right corner.",
            ]),
            ("li", [
                "Your old version is backed up first, so ROLL BACK can undo the update.",
                "The Updater refuses files that are broken or aren't OverClock.",
                "The downloaded file stays in Downloads. Delete it whenever.",
            ]),
            ("tip", "The Updater also checks an 'updates' folder next to it, if you'd rather keep files there."),
        ]),
        ("rollback", "Rolling back", [
            ("p", "If an update causes trouble, the Updater can put the previous version back."),
            ("steps", [
                "Open OverClock Updater.exe.",
                "Click ROLL BACK.",
                "STATUS shows the version you went back to. Close and reopen OverClock.",
            ]),
            ("li", [
                "Each click goes one version further back. The last 10 are kept.",
                "The version you rolled back from is saved in `app\\backups\\discarded`, so nothing is lost.",
                "Your settings aren't touched.",
                "If OverClock can't start after an update, it offers to restore the previous version "
                "for you.",
            ]),
        ]),
    ]),
    ("SUPPORT", [
        ("links", "Links", [
            ("p", "New versions, downloads and the source code are on GitHub. Click a link to open it in your browser."),
            ("h", "GitHub"),
            ("link", (GITHUB_URL.split("://", 1)[-1], GITHUB_URL)),
            ("link", ("Releases: download the newest version", GITHUB_URL + "/releases")),
        ] + ([
            ("h", "Video guide"),
            ("p", "A walkthrough of everything OverClock can do."),
            ("link", ("Watch on YouTube", YOUTUBE_URL)),
        ] if YOUTUBE_URL else []) + [
            ("h", "Updating"),
            ("p", "Download the new `overclock.py` from the releases page, then run OverClock Updater.exe. "
                  "The steps are under Updating OverClock."),
        ]),
        ("trouble", "Troubleshooting", [
            ("h", "Clicks don't register"),
            ("li", [
                "Make sure the game window is in front when you press START.",
                "If the game runs as administrator, run OverClock as administrator too (right-click "
                "OverClock.exe, then Run as administrator).",
                "With a FIXED target, check that X and Y are on the game.",
            ]),
            ("h", "Clicking stopped by itself"),
            ("li", [
                "The STOP AFTER ran out. It says TIME UP.",
                "Your COUNT was reached.",
                "APP LOCK or AUTO-CLOSE stopped it. The bottom-left says which app.",
                "OverClock vanished completely? The corner fail-safe closed it (the mouse was held in the "
                "top-right corner). The bottom-left says so next time you open it.",
            ]),
            ("h", "FIXED never clicks"),
            ("li", [
                "The game may be moving your mouse by itself, so OverClock keeps waiting for it to be still. "
                "Use CURSOR, or turn CORNER off so OverClock puts the mouse back before every click.",
                "Check that X and Y aren't in the top-right kill corner.",
            ]),
            ("h", "Slower than expected"),
            ("li", [
                "Check the actual CPS at the bottom-left.",
                "Lower the speed or close heavy programs. 2X doubles the number of presses.",
            ]),
            ("h", "A macro plays in the wrong place"),
            ("li", [
                "Playback uses screen positions. Put the game window where it was when you recorded: same spot, "
                "size and screen.",
            ]),
            ("h", "A macro doesn't work in a game"),
            ("li", [
                "Run OverClock as administrator if the game does.",
                "Some games take over the mouse, so recorded mouse movement is ignored. Clicks and keys still work.",
                "Press F7 or PLAY and watch the bottom-left. If it says it couldn't start recording, details are "
                "in `%APPDATA%\\OverClock\\error.log`.",
            ]),
            ("h", "HOLD mode doesn't start"),
            ("li", [
                "Check what BY says. With a mouse button, the press has to happen outside OverClock's own window.",
                "If the BY chip is red, the button you hold is also the one being clicked. Change one of them.",
                "Another program may use the same key or button. Pick a different one.",
            ]),
            ("h", "START LATER didn't start"),
            ("li", [
                "Keep OverClock open. Closing it cancels the wait.",
                "If the PC was asleep when the time came, OverClock skips the start (it says LATER missed).",
                "Check the time. AT uses your PC's clock, and a time that already passed today means tomorrow.",
            ]),
            ("h", "TYPE types the wrong thing or nothing"),
            ("li", [
                "Click where the text should go during the 3 second countdown. It types into whatever is in front.",
                "Some games ignore typed characters from other programs. Use COPY and paste instead.",
                "If the game runs as administrator, run OverClock as administrator too.",
            ]),
            ("h", "The CPS tester shows fewer clicks than OverClock sent"),
            ("li", [
                "At very high speeds Windows drops clicks it can't deliver in time. The tester counts what it "
                "received. The bottom-left of the main window shows what OverClock sent.",
                "Test at a speed your PC can keep up with. Watch FPS: if it falls well below 60, your PC is "
                "overloaded.",
            ]),
            ("h", "Windows warns on first launch"),
            ("p", "SmartScreen warns about unsigned programs you built yourself. Click More info, then "
                  "Run anyway."),
            ("h", "OverClock won't start"),
            ("p", "It shows the error and offers to restore the last version. Details are saved in "
                  "`%APPDATA%\\OverClock\\error.log`."),
            ("h", "Window too big or small"),
            ("p", "Drag the corner grip, or double-click it to reset to 100%."),
        ]),
    ]),
]
TOPIC_INDEX = {key: (title, blocks) for _group, topics in HELP_TOPICS for key, title, blocks in topics}


# ---------------------------------------------------------------- input helpers
# button name -> (down flag, up flag, virtual-key code)
BUTTONS = {
    "Left": (0x0002, 0x0004, 0x01),
    "Right": (0x0008, 0x0010, 0x02),
    "Middle": (0x0020, 0x0040, 0x04),
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


_batches = {}


def send_clicks(down, up, pairs):
    """Send `pairs` press+release pairs in ONE SendInput call (this is what makes huge speeds possible)."""
    key = (down, up, pairs)
    arr = _batches.get(key)
    if arr is None:
        arr = (INPUT * (pairs * 2))()
        for i, item in enumerate(arr):
            item.type = 0  # INPUT_MOUSE
            item.mi.dwFlags = down if i % 2 == 0 else up
        _batches[key] = arr
    user32.SendInput(pairs * 2, arr, ctypes.sizeof(INPUT))


def sleep_until(deadline, stop):
    """Sleep until perf_counter() reaches deadline (or stop is set), accurate to well under 1 ms."""
    while not stop.is_set():
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            return
        time.sleep(min(remaining - 0.0015, 0.1) if remaining > 0.003 else 0)  # never one long nap, so STOP is heard


# ---------------------------------------------------------------- macros
# A macro is a list of steps. Each step is [delay, kind, ...]: wait `delay` seconds after the previous step,
# then do `kind`:
#   move  x y                  put the mouse here
#   mdown / mup  button x y    press / release a mouse button (L R M X1 X2) at this spot
#   wheel  amount sideways x y scroll (120 = one notch; sideways is 1 for the horizontal wheel)
#   kdown / kup  vk scan ext   press / release a key
#   wait                       just pause
MACRO_FOLDER = os.path.join(os.environ.get("APPDATA", "."), APP_NAME)
MACRO_DIR = os.path.join(MACRO_FOLDER, "macros")      # the library: one .ocm file per macro
LAST_MACRO = os.path.join(MACRO_FOLDER, "last_macro.ocm")  # the macro you were working on, kept between launches
MACRO_EXT = ".ocm"
MACRO_FORMAT = "OverClock macro"
MAX_MACRO_BYTES = 40 * 1024 * 1024
MAX_STEPS = 400000
MOUSE_BTNS = ("L", "R", "M", "X1", "X2")
STEP_ARGS = {"move": 2, "mdown": 3, "mup": 3, "wheel": 4, "kdown": 3, "kup": 3, "wait": 0}
WIN_VKS = (0x5B, 0x5C)  # the Windows keys are never recorded or played back (a shared macro must not open things)
DEFAULT_MACRO_SETTINGS = {"speed": 1.0, "repeat": "once", "count": 1, "gap": 0.0}

VK_NAMES = {
    0x08: "BACKSPACE", 0x09: "TAB", 0x0D: "ENTER", 0x10: "SHIFT", 0x11: "CTRL", 0x12: "ALT", 0x13: "PAUSE",
    0x14: "CAPS", 0x1B: "ESC", 0x20: "SPACE", 0x21: "PAGE UP", 0x22: "PAGE DOWN", 0x23: "END", 0x24: "HOME",
    0x25: "LEFT", 0x26: "UP", 0x27: "RIGHT", 0x28: "DOWN", 0x2C: "PRINT SCREEN", 0x2D: "INSERT", 0x2E: "DELETE",
    0x5B: "LEFT WIN", 0x5C: "RIGHT WIN", 0x5D: "MENU", 0x6A: "NUM *", 0x6B: "NUM +", 0x6D: "NUM -", 0x6E: "NUM .",
    0x6F: "NUM /", 0x90: "NUM LOCK", 0x91: "SCROLL LOCK", 0xA0: "LEFT SHIFT", 0xA1: "RIGHT SHIFT",
    0xA2: "LEFT CTRL", 0xA3: "RIGHT CTRL", 0xA4: "LEFT ALT", 0xA5: "RIGHT ALT", 0xBA: ";", 0xBB: "=", 0xBC: ",",
    0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`", 0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'",
}
VK_NAMES.update({0x60 + i: f"NUM {i}" for i in range(10)})
VK_NAMES.update({0x70 + i: f"F{i + 1}" for i in range(24)})
EXT_VKS = frozenset({0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2C, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F,
                     0x90, 0xA3, 0xA5})  # keys Windows sends with the "extended" flag


def vk_name(vk):
    if vk in VK_NAMES:
        return VK_NAMES[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    return f"KEY {vk:#04x}"


def clean_step(raw):
    """A step from a file, checked and tidied. None if it isn't a valid step."""
    try:
        if isinstance(raw, (str, bytes)) or len(raw) < 2:
            return None
        delay, kind = float(raw[0]), raw[1]
        if kind not in STEP_ARGS or len(raw) != 2 + STEP_ARGS[kind] or delay != delay:
            return None
        delay = round(min(max(delay, 0.0), 86400.0), 4)
        a = list(raw[2:])
        clamp = lambda v, lo, hi: min(max(int(float(v)), lo), hi)
        if kind == "move":
            a = [clamp(a[0], -100000, 100000), clamp(a[1], -100000, 100000)]
        elif kind in ("mdown", "mup"):
            if a[0] not in MOUSE_BTNS:
                return None
            a = [a[0], clamp(a[1], -100000, 100000), clamp(a[2], -100000, 100000)]
        elif kind == "wheel":
            a = [clamp(a[0], -120000, 120000), 1 if a[1] else 0, clamp(a[2], -100000, 100000),
                 clamp(a[3], -100000, 100000)]
        elif kind in ("kdown", "kup"):
            vk = clamp(a[0], 1, 254)
            if vk in WIN_VKS:
                return None
            a = [vk, clamp(a[1], 0, 65535), 1 if a[2] else 0]
        return [delay, kind] + a
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def describe_step(st):
    kind = st[1]
    if kind == "move":
        return f"MOVE         ({st[2]}, {st[3]})"
    if kind in ("mdown", "mup"):
        word = {"L": "LEFT", "R": "RIGHT", "M": "MIDDLE", "X1": "SIDE 1", "X2": "SIDE 2"}[st[2]]
        return f"{word} {'DOWN' if kind == 'mdown' else 'UP'}".ljust(13) + f"({st[3]}, {st[4]})"
    if kind == "wheel":
        notches = st[2] / 120.0
        what = ("SCROLL SIDEWAYS " if st[3] else "SCROLL ") + (f"{notches:+g}" if notches == int(notches) else f"{notches:+.2f}")
        return what.ljust(13) + f"({st[4]}, {st[5]})"
    if kind in ("kdown", "kup"):
        return f"KEY {'DOWN' if kind == 'kdown' else 'UP'}".ljust(13) + vk_name(st[2])
    return "WAIT"


def fmt_len(sec):
    """0:03.2, or 12:05 / 1:02:05 for longer ones."""
    if sec < 60:
        return f"0:{sec:04.1f}"
    s = int(round(sec))
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


class Macro:
    def __init__(self, name="Untitled", steps=None, settings=None, linked=None):
        self.name = name
        self.steps = steps if steps is not None else []
        self.settings = dict(DEFAULT_MACRO_SETTINGS)
        if settings:
            self.settings.update(settings)
        self.linked = linked   # file name in the library this came from / was saved as (None = not saved yet)
        self.dirty = False     # changed since it was last saved
        self.undo = []         # earlier versions of the steps, for the editor's UNDO

    def duration(self):
        return sum(s[0] for s in self.steps)

    def to_dict(self):
        return {"format": MACRO_FORMAT, "version": 1, "name": self.name, "settings": self.settings,
                "steps": self.steps}

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict) or d.get("format") != MACRO_FORMAT:
            raise ValueError("This isn't an OverClock macro file.")
        raw = d.get("steps")
        if not isinstance(raw, list):
            raise ValueError("The macro has no steps.")
        steps = []
        for r in raw[:MAX_STEPS]:
            st = clean_step(r)
            if st:
                steps.append(st)
        name = d.get("name")
        name = name.strip()[:80] if isinstance(name, str) and name.strip() else "Untitled"
        s = d.get("settings") if isinstance(d.get("settings"), dict) else {}
        out = dict(DEFAULT_MACRO_SETTINGS)
        try:
            out["speed"] = min(max(float(s.get("speed", 1.0)), 0.05), 1000.0)
            out["count"] = min(max(int(s.get("count", 1)), 1), 1000000)
            out["gap"] = min(max(float(s.get("gap", 0.0)), 0.0), 86400.0)
        except (TypeError, ValueError, OverflowError):
            pass
        if s.get("repeat") in ("once", "count", "forever"):
            out["repeat"] = s["repeat"]
        return cls(name, steps, out)


def safe_name(name):
    """A name that is safe to use as a Windows file name."""
    name = "".join(c for c in str(name) if c not in '<>:"/\\|?*' and ord(c) >= 32).strip(" .")[:60].strip(" .")
    if name.upper() in {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}:
        name += "_"
    return name or "Macro"


def unique_filename(name, folder=None):
    folder = folder or MACRO_DIR
    base = safe_name(name)
    fn, n = base + MACRO_EXT, 1
    while os.path.exists(os.path.join(folder, fn)):
        n += 1
        fn = f"{base} ({n}){MACRO_EXT}"
    return fn


def read_macro_file(path):
    if os.path.getsize(path) > MAX_MACRO_BYTES:
        raise ValueError("That file is too big to be a macro.")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("This isn't an OverClock macro file.")
    m = Macro.from_dict(data)
    return m, data


def write_macro_file(macro, path, extra=None):
    """Save atomically, so a crash halfway can't leave a broken file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = macro.to_dict()
    if extra:
        data.update(extra)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))
    os.replace(tmp, path)


_info_cache = {}


def macro_info(path):
    """(name, step count, length in seconds) of a library file, or None if it can't be read."""
    try:
        st = os.stat(path)
        key = (path, st.st_mtime, st.st_size)
        if key not in _info_cache:
            m, _ = read_macro_file(path)
            _info_cache[key] = (m.name, len(m.steps), m.duration())
        return _info_cache[key]
    except Exception:
        return None


def list_macros():
    """[(file name, modified time)] for the library, newest first."""
    out = []
    try:
        for fn in os.listdir(MACRO_DIR):
            if fn.lower().endswith(MACRO_EXT) and not fn.startswith("_"):
                try:
                    out.append((fn, os.stat(os.path.join(MACRO_DIR, fn)).st_mtime))
                except OSError:
                    pass
    except OSError:
        pass
    return sorted(out, key=lambda t: -t[1])


# ---- editing steps (pure functions, so they are easy to test)
def carry_delays(steps, keep):
    """Keep only steps where keep[i] is True. A removed step's delay moves to the next step that stays, so
    everything after it still happens at the same time. (A trailing removed step's delay just disappears.)"""
    out, carry = [], 0.0
    for st, k in zip(steps, keep):
        if k:
            st = list(st)
            st[0] = round(st[0] + carry, 4)
            out.append(st)
            carry = 0.0
        else:
            carry += st[0]
    return out


def delete_steps(steps, indexes):
    """Delete steps. A WAIT step takes its pause with it; any other step leaves its delay behind."""
    idx = set(indexes)
    waits = {i for i in idx if 0 <= i < len(steps) and steps[i][1] == "wait"}
    out, carry = [], 0.0
    for i, st in enumerate(steps):
        if i in idx:
            if i not in waits:
                carry += st[0]
            continue
        st = list(st)
        st[0] = round(st[0] + carry, 4)
        carry = 0.0
        out.append(st)
    return out


def remove_moves(steps):
    return carry_delays(steps, [st[1] != "move" for st in steps])


def thin_moves(steps, every):
    """Inside each run of mouse moves keep every Nth one, plus the last (so the path still ends where it did)."""
    every = max(int(every), 1)
    keep, run = [], 0
    for i, st in enumerate(steps):
        if st[1] != "move":
            keep.append(True)
            run = 0
            continue
        run += 1
        last_of_run = i + 1 >= len(steps) or steps[i + 1][1] != "move"
        keep.append(run % every == 0 or last_of_run)
    return carry_delays(steps, keep)


def cap_delays(steps, longest):
    return [[min(st[0], longest)] + list(st[1:]) for st in steps]


def shift_steps(steps, indexes, direction):
    """Move the selected steps up (-1) or down (+1) one place. Returns (new steps, new indexes)."""
    steps, idx = [list(s) for s in steps], sorted(set(indexes))
    if not idx:
        return steps, idx
    if direction < 0:
        if idx[0] == 0:
            return steps, idx
        for i in idx:
            steps[i - 1], steps[i] = steps[i], steps[i - 1]
        return steps, [i - 1 for i in idx]
    if idx[-1] >= len(steps) - 1:
        return steps, idx
    for i in reversed(idx):
        steps[i + 1], steps[i] = steps[i], steps[i + 1]
    return steps, [i + 1 for i in idx]


# ---- sending input (playback)
_MB = {"L": (0x0002, 0x0004, 0), "R": (0x0008, 0x0010, 0), "M": (0x0020, 0x0040, 0),
       "X1": (0x0080, 0x0100, 1), "X2": (0x0080, 0x0100, 2)}


def send_mouse(flags, data=0):
    inp = INPUT()
    inp.type = 0
    inp.mi.dwFlags = flags
    inp.mi.mouseData = data & 0xFFFFFFFF
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_key(vk, scan, ext, up):
    inp = INPUT()
    inp.type = 1  # INPUT_KEYBOARD
    inp.ki.wVk = vk
    inp.ki.wScan = scan
    inp.ki.dwFlags = (0x0001 if ext else 0) | (0x0002 if up else 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


# ---- recording
class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


# mouse message -> (button, pressed)
_MOUSE_MSGS = {0x0201: ("L", True), 0x0202: ("L", False), 0x0204: ("R", True), 0x0205: ("R", False),
               0x0207: ("M", True), 0x0208: ("M", False), 0x020B: ("X", True), 0x020C: ("X", False)}


class MacroRecorder(threading.Thread):
    """Records the mouse, keyboard and scroll wheel. It listens through Windows' low-level input hooks (it sees
    everything, whichever program is in front). If hooks aren't available it falls back to polling, which
    can't see the scroll wheel."""
    MOVE_GAP = 0.004  # mouse moves closer together than this (seconds) are merged

    def __init__(self, moves=True, keys=True, wheel=True, skip=()):
        super().__init__(daemon=True)
        self.moves, self.keys, self.wheel = moves, keys, wheel
        self.skip = set(skip) | set(WIN_VKS)   # keys never recorded: your hotkeys and the Windows keys
        self.events = []                       # (time, kind, args...) in the order they happened
        self.stop_event = threading.Event()
        self.ready = threading.Event()         # set once recording is really under way (or has failed)
        self.mode = None                       # "hook" or "poll"
        self.error = None
        self.tid = 0
        self.full = False
        self._held_btn, self._held_key = {}, {}
        self._pend = None                      # a mouse move waiting to be written
        self._last_move = (-1.0, None)

    # ---- the places events come in (the hook and the polling fallback both end up here)
    def _put(self, ev):
        if len(self.events) >= MAX_STEPS:
            self.full = True
            return
        self.events.append(ev)

    def _flush(self):
        if self._pend:
            t, x, y = self._pend
            self._pend = None
            self._put((t, "move", x, y))
            self._last_move = (t, (x, y))

    def add_move(self, t, x, y):
        if not self.moves or self._last_move[1] == (x, y):
            return
        if t - self._last_move[0] >= self.MOVE_GAP:
            self._pend = None
            self._put((t, "move", x, y))
            self._last_move = (t, (x, y))
        else:
            self._pend = (t, x, y)

    def add_button(self, t, btn, down, x, y):
        if down:
            if btn in self._held_btn:
                return
            self._flush()
            self._held_btn[btn] = (x, y)
            self._put((t, "mdown", btn, x, y))
        elif btn in self._held_btn:  # (a release for a button pressed before recording began is ignored)
            self._flush()
            del self._held_btn[btn]
            self._put((t, "mup", btn, x, y))

    def add_wheel(self, t, delta, sideways, x, y):
        if self.wheel and delta:
            self._flush()
            self._put((t, "wheel", delta, 1 if sideways else 0, x, y))

    def add_key(self, t, vk, scan, ext, down):
        if not self.keys or vk in self.skip:
            return
        if down:
            if vk in self._held_key:  # the keyboard repeating a held key: one press is enough
                return
            self._flush()
            self._held_key[vk] = (scan, ext)
            self._put((t, "kdown", vk, scan, ext))
        elif vk in self._held_key:
            self._flush()
            del self._held_key[vk]
            self._put((t, "kup", vk, scan, ext))

    # ---- Windows hooks
    def on_mouse(self, n_code, w_param, l_param):
        if n_code == 0 and not self.stop_event.is_set():
            try:
                t = time.perf_counter()
                h = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if not h.flags & 0x01:  # skip input that programs (including us) injected
                    x, y = h.pt.x, h.pt.y
                    if w_param == 0x0200:
                        self.add_move(t, x, y)
                    elif w_param in _MOUSE_MSGS:
                        btn, down = _MOUSE_MSGS[w_param]
                        if btn == "X":
                            btn = "X2" if (h.mouseData >> 16) & 0xFFFF == 2 else "X1"
                        self.add_button(t, btn, down, x, y)
                    elif w_param in (0x020A, 0x020E):
                        self.add_wheel(t, ctypes.c_short((h.mouseData >> 16) & 0xFFFF).value, w_param == 0x020E, x, y)
            except Exception:
                pass
        return self._next_hook(n_code, w_param, l_param)

    def on_key(self, n_code, w_param, l_param):
        if n_code == 0 and not self.stop_event.is_set():
            try:
                t = time.perf_counter()
                h = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not h.flags & 0x10 and w_param in (0x100, 0x101, 0x104, 0x105):
                    self.add_key(t, h.vkCode, h.scanCode, 1 if h.flags & 0x01 else 0, w_param in (0x100, 0x104))
            except Exception:
                pass
        return self._next_hook(n_code, w_param, l_param)

    def _next_hook(self, n_code, w_param, l_param):
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    def _run_hooks(self):
        u, k = user32, ctypes.windll.kernel32
        proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        vp = ctypes.c_void_p
        u.SetWindowsHookExW.restype, u.SetWindowsHookExW.argtypes = vp, [ctypes.c_int, proc, vp, wintypes.DWORD]
        u.CallNextHookEx.restype, u.CallNextHookEx.argtypes = ctypes.c_ssize_t, [vp, ctypes.c_int, wintypes.WPARAM,
                                                                                wintypes.LPARAM]
        u.UnhookWindowsHookEx.argtypes = [vp]
        u.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), vp, wintypes.UINT, wintypes.UINT]
        u.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), vp, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        u.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = vp, [wintypes.LPCWSTR]
        msg = wintypes.MSG()
        u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # makes this thread's message queue, so stop() can reach it
        self.tid = k.GetCurrentThreadId()
        mproc, kproc = proc(self.on_mouse), proc(self.on_key)  # (kept in variables so they aren't freed)
        hmod = k.GetModuleHandleW(None)
        hm = u.SetWindowsHookExW(14, mproc, hmod, 0)   # WH_MOUSE_LL
        hk = u.SetWindowsHookExW(13, kproc, hmod, 0)   # WH_KEYBOARD_LL
        if not hm or not hk:
            self.error = f"hooks unavailable (Windows error {k.GetLastError()})"
            for h in (hm, hk):
                if h:
                    u.UnhookWindowsHookEx(h)
            return False
        self.mode = "hook"
        self.ready.set()
        try:
            while not self.stop_event.is_set() and u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))
        finally:
            u.UnhookWindowsHookEx(hm)
            u.UnhookWindowsHookEx(hk)
        return True

    # ---- fallback: look at the keyboard and mouse many times a second
    def _run_polling(self):
        self.mode = "poll"
        self.ready.set()
        buttons = {0x01: "L", 0x02: "R", 0x04: "M", 0x05: "X1", 0x06: "X2"}
        keys = [vk for vk in range(8, 255) if vk not in buttons and vk not in (0x10, 0x11, 0x12)]
        down = set()
        pt = wintypes.POINT()
        while not self.stop_event.is_set():
            t = time.perf_counter()
            user32.GetCursorPos(ctypes.byref(pt))
            x, y = pt.x, pt.y
            self.add_move(t, x, y)
            for vk, btn in buttons.items():
                pressed = bool(user32.GetAsyncKeyState(vk) & 0x8000)
                if pressed != (vk in down):
                    (down.add if pressed else down.discard)(vk)
                    self.add_button(t, btn, pressed, x, y)
            for vk in keys:
                pressed = bool(user32.GetAsyncKeyState(vk) & 0x8000)
                if pressed != (vk in down):
                    (down.add if pressed else down.discard)(vk)
                    self.add_key(t, vk, user32.MapVirtualKeyW(vk, 0) & 0xFF, 1 if vk in EXT_VKS else 0, pressed)
            time.sleep(0.002)

    def run(self):
        ok = False
        try:
            ok = self._run_hooks()
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        if not ok and not self.stop_event.is_set():
            try:
                self._run_polling()
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"
        self.ready.set()

    def stop(self):
        self.stop_event.set()
        if self.mode == "hook" and self.tid:
            try:
                user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)  # WM_QUIT: ends the hook's message loop
            except Exception:
                pass

    def steps(self):
        """The finished recording as steps. Anything still held down is released at the end."""
        self._flush()
        ev = list(self.events)
        if not ev:
            return []
        end = ev[-1][0]
        for btn, (x, y) in self._held_btn.items():
            ev.append((end, "mup", btn, x, y))
        for vk, (scan, ext) in self._held_key.items():
            ev.append((end, "kup", vk, scan, ext))
        out, prev = [], ev[0][0]
        for e in ev:
            out.append([round(max(e[0] - prev, 0.0), 4), e[1]] + list(e[2:]))
            prev = e[0]
        out[0][0] = 0.0
        return out


# ---- playback
class MacroPlayer(threading.Thread):
    def __init__(self, steps, speed=1.0, repeat="once", count=1, gap=0.0, skip=()):
        super().__init__(daemon=True)
        self.steps = [list(s) for s in steps]
        self.speed = min(max(float(speed), 0.05), 1000.0)
        self.repeat, self.count, self.gap = repeat, max(int(count), 1), max(float(gap), 0.0)
        self.skip = set(skip) | set(WIN_VKS)
        self.stop_event = threading.Event()
        self.index = 0          # the step it is on
        self.loops = 0          # complete runs so far
        self.lock = threading.Lock()
        self.held_btn, self.held_key = {}, {}
        self.at = None          # where it last put the mouse

    def place(self, x, y):
        if self.at != (x, y):
            user32.SetCursorPos(x, y)
            self.at = (x, y)

    def do(self, st):
        kind = st[1]
        if kind == "move":
            user32.SetCursorPos(st[2], st[3])
            self.at = (st[2], st[3])
        elif kind in ("mdown", "mup"):
            btn = st[2]
            self.place(st[3], st[4])
            down_f, up_f, data = _MB[btn]
            with self.lock:
                if kind == "mdown":
                    self.held_btn[btn] = True
                else:
                    self.held_btn.pop(btn, None)
            send_mouse(down_f if kind == "mdown" else up_f, data)
        elif kind == "wheel":
            self.place(st[4], st[5])
            send_mouse(0x1000 if st[3] else 0x0800, st[2])
        elif kind in ("kdown", "kup"):
            vk, scan, ext = st[2], st[3], st[4]
            if vk in self.skip:
                return
            with self.lock:
                if kind == "kdown":
                    self.held_key[vk] = (scan or user32.MapVirtualKeyW(vk, 0) & 0xFF, ext)
                else:
                    self.held_key.pop(vk, None)
            send_key(vk, scan or user32.MapVirtualKeyW(vk, 0) & 0xFF, ext, kind == "kup")

    def release_all(self):
        """Let go of every button and key this playback is holding (so nothing stays stuck down)."""
        with self.lock:
            btns, keys = list(self.held_btn), dict(self.held_key)
            self.held_btn.clear()
            self.held_key.clear()
        for btn in btns:
            send_mouse(_MB[btn][1], _MB[btn][2])
        for vk, (scan, ext) in keys.items():
            send_key(vk, scan, ext, True)

    def run(self):
        stop, steps = self.stop_event, self.steps
        try:
            while not stop.is_set() and steps:
                t0 = time.perf_counter()
                due = 0.0
                for i, st in enumerate(steps):
                    self.index = i
                    due += st[0] / self.speed
                    sleep_until(t0 + due, stop)
                    if stop.is_set():
                        return
                    late = time.perf_counter() - (t0 + due)
                    if late > 0.25:       # fell far behind (PC busy): carry on from now, don't rush to catch up
                        t0 += late
                    self.do(st)
                self.loops += 1
                if self.repeat == "once" or (self.repeat == "count" and self.loops >= self.count):
                    return
                sleep_until(time.perf_counter() + max(self.gap, 0.0), stop)
                if self.gap <= 0:
                    time.sleep(0)         # let the window (and your hotkey) breathe between runs
        finally:
            self.release_all()


# ---------------------------------------------------------------- profiles, snippets, stats, tester maths
# Everything here is plain logic and files (no windows), so it can be tested without Windows.
PROFILE_EXT, SNIPPET_EXT = ".ocp", ".ocs"
RUN_MODES = ("toggle", "hold")                       # press to start / press to stop, or click only while held
HOLD_SRCS = ("KEY", "RIGHT", "MIDDLE", "SIDE 1", "SIDE 2")
HOLD_VKS = {"RIGHT": 0x02, "MIDDLE": 0x04, "SIDE 1": 0x05, "SIDE 2": 0x06}   # (KEY = the hotkey itself)
MAX_LATER_S = 30 * 86400
MAX_PROFILES, MAX_SNIPPETS, MAX_SNIPPET_CHARS, MAX_FILE_BYTES = 200, 500, 5000, 4_000_000
TESTER_MODES = ("free", "5", "10", "30", "60")       # CPS tester: until you stop clicking, or a fixed number of seconds


def data_path(name):
    """A file in the OverClock data folder (next to settings.json)."""
    return os.path.join(os.path.dirname(SETTINGS_FILE), name)


def read_json(path):
    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise ValueError("file is too big")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, data):
    """Write a JSON file in one go, so a crash can't leave half a file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, path)


def tidy_name(name, limit=40):
    """A display name: printable characters only, no line breaks, trimmed, and not too long."""
    s = "".join(c if c.isprintable() else " " for c in str(name or ""))
    return " ".join(s.split())[:limit].strip()


def unique_name(name, taken, limit=40):
    """name, or 'name 2', 'name 3'... when it is already in use (case doesn't matter)."""
    base = tidy_name(name, limit) or "Untitled"
    low = {t.lower() for t in taken}
    if base.lower() not in low:
        return base
    n = 2
    while True:
        tail = f" {n}"
        cand = base[:limit - len(tail)].rstrip() + tail
        if cand.lower() not in low:
            return cand
        n += 1


# ---- profiles: the AUTO settings, saved under a name.
# The safety switches and the hotkeys are NOT part of a profile on purpose: a profile you got from someone else
# must never be able to switch your safety off or change your keys.
PROFILE_FIELDS = {   # key: (kind, limits, default)
    "cps": ("num", (0.1, 100000.0), 25), "max": ("bool", None, False),
    "jit": ("bool", None, False), "jit_pct": ("int", (0, 90), 20),
    "button": ("choice", ("Left", "Middle", "Right"), "Left"), "ctype": ("choice", ("Single", "Double"), "Single"),
    "repeat_mode": ("choice", ("until", "times"), "until"), "repeat_n": ("int", (1, 10 ** 9), 100),
    "pos_mode": ("choice", ("current", "pick"), "current"),
    "x": ("int", (-100000, 100000), 0), "y": ("int", (-100000, 100000), 0),
    "limit_on": ("bool", None, False), "limit_val": ("num", (0.0, 10.0 ** 7), 10),
    "limit_unit": ("choice", UNIT_ORDER, "SEC"),
    "every_on": ("bool", None, False), "every_val": ("num", (0.0, 10.0 ** 7), 10),
    "every_unit": ("choice", UNIT_ORDER, "SEC"),
    "run_mode": ("choice", RUN_MODES, "toggle"), "hold_src": ("choice", HOLD_SRCS, "KEY"),
}


def clean_profile(raw):
    """A complete, valid settings dict from whatever was read. Unknown keys are dropped; bad or missing values fall
    back to the default; numbers are kept inside sensible limits."""
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for key, (kind, lim, default) in PROFILE_FIELDS.items():
        v = default
        if key in raw:
            try:
                r = raw[key]
                if kind == "bool":
                    if isinstance(r, bool):
                        v = r
                    elif isinstance(r, (int, float)):
                        v = bool(r)
                    elif isinstance(r, str) and r.strip().lower() in ("true", "false", "1", "0"):
                        v = r.strip().lower() in ("true", "1")
                    else:
                        raise ValueError(r)
                elif kind in ("num", "int"):
                    if isinstance(r, bool):
                        raise ValueError(r)
                    x = float(r)
                    if not math.isfinite(x):
                        raise ValueError(r)
                    x = min(max(x, lim[0]), lim[1])
                    v = int(round(x)) if kind == "int" else (int(x) if x == int(x) else round(x, 4))
                else:  # choice
                    for c in lim:
                        if str(r).strip().lower() == c.lower():
                            v = c
                            break
            except (ValueError, TypeError, OverflowError):
                v = default
        out[key] = v
    return out


def profile_to_var(key, value):
    """What to put in the Tk variable for a (clean) profile value."""
    kind = PROFILE_FIELDS[key][0]
    return bool(value) if kind == "bool" else value if kind == "choice" else str(value)


def profile_summary(s):
    """One short line describing a profile's settings."""
    speed = "MAX" if s["max"] else f"every {s['every_val']:g} {s['every_unit'].lower()}" if s["every_on"] \
        else f"{s['cps']:g} CPS"
    btn = {"Left": "L", "Middle": "M", "Right": "R"}[s["button"]] + ("x2" if s["ctype"] == "Double" else "")
    bits = [speed, btn]
    if s["pos_mode"] == "pick":
        bits.append(f"at {s['x']},{s['y']}")
    if s["jit"]:
        bits.append(f"jitter {s['jit_pct']}%")
    if s["repeat_mode"] == "times":
        bits.append(f"x{s['repeat_n']:,}")
    if s["limit_on"]:
        bits.append(f"stop after {s['limit_val']:g} {s['limit_unit'].lower()}")
    if s["run_mode"] == "hold":
        bits.append("hold")
    return "  ·  ".join(bits)


def clean_profile_list(items):
    out, seen = [], set()
    if not isinstance(items, list):
        return out
    for it in items[:MAX_PROFILES * 2]:
        if not isinstance(it, dict):
            continue
        name = tidy_name(it.get("name"))
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "settings": clean_profile(it.get("settings"))})
        if len(out) >= MAX_PROFILES:
            break
    return out


def load_profiles():
    try:
        data = read_json(data_path("profiles.json"))
    except Exception:
        return []
    return clean_profile_list(data.get("items") if isinstance(data, dict) else data)


def save_profiles(items):
    write_json(data_path("profiles.json"), {"format": "OverClock profiles", "version": 1, "items": items})


def read_profile_file(path):
    """Profiles from an exported file (.ocp). A single profile, or a list. Raises ValueError for anything else."""
    data = read_json(path)
    if isinstance(data, dict) and "items" not in data and "settings" in data:
        data = {"items": [data]}
    items = clean_profile_list(data.get("items") if isinstance(data, dict) else data)
    if not items:
        raise ValueError("no profiles in that file")
    return items


def write_profile_file(path, items):
    write_json(path, {"format": "OverClock profiles", "version": 1, "items": items})


def merge_named(current, new, limit):
    """Add the items in `new` to `current`, renaming any whose name is already taken. Returns (list, added)."""
    out = list(current)
    taken = [i["name"] for i in out]
    added = 0
    for it in new:
        if len(out) >= limit:
            break
        name = unique_name(it["name"], taken)
        taken.append(name)
        out.append(dict(it, name=name))
        added += 1
    return out, added


# ---- snippets: saved pieces of text to copy or type
STARTER_SNIPPETS = [
    ("gg", "gg"), ("brb", "brb, be right back"), ("afk", "afk for a few minutes"),
    ("Thanks", "Thanks! :)"), ("Join me", "Come join me!"),
]


def clean_text(text):
    """Snippet text: normal line breaks, no control characters, not too long."""
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(c for c in s if c in "\n\t" or (c.isprintable() and c != "\x7f"))
    return s[:MAX_SNIPPET_CHARS]


def clean_snippets(items):
    out, seen = [], set()
    if not isinstance(items, list):
        return out
    for it in items[:MAX_SNIPPETS * 2]:
        if not isinstance(it, dict):
            continue
        name = tidy_name(it.get("name"))
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "text": clean_text(it.get("text"))})
        if len(out) >= MAX_SNIPPETS:
            break
    return out


def starter_snippets():
    return [{"name": n, "text": t} for n, t in STARTER_SNIPPETS]


def load_snippets():
    """(snippets, is_starter). With no file yet you get a few harmless examples to delete or keep."""
    path = data_path("snippets.json")
    if not os.path.exists(path):
        return starter_snippets(), True
    try:
        data = read_json(path)
        return clean_snippets(data.get("items") if isinstance(data, dict) else data), False
    except Exception as e:
        log_error(f"snippets file unreadable ({type(e).__name__}: {e}); starting with the examples")
        return starter_snippets(), True


def save_snippets(items):
    write_json(data_path("snippets.json"), {"format": "OverClock snippets", "version": 1, "items": items})


def read_snippet_file(path):
    data = read_json(path)
    items = clean_snippets(data.get("items") if isinstance(data, dict) else data)
    if not items:
        raise ValueError("no snippets in that file")
    return items


def write_snippet_file(path, items):
    write_json(path, {"format": "OverClock snippets", "version": 1, "items": items})


class TextTyper(threading.Thread):
    """Types a piece of text into whatever window is in front, after a short countdown (to click where it goes)."""
    PER_CHAR = 0.004

    def __init__(self, text, lead=3.0):
        super().__init__(daemon=True)
        self.text = clean_text(text)
        self.lead = lead
        self.t0 = time.perf_counter()
        self.index = 0
        self.stop_event = threading.Event()

    def left(self):
        """Seconds of countdown left (0 once typing has begun)."""
        return max(self.t0 + self.lead - time.perf_counter(), 0.0)

    def run(self):
        stop = self.stop_event
        sleep_until(self.t0 + self.lead, stop)
        for i, ch in enumerate(self.text):
            if stop.is_set():
                break
            self.index = i
            type_char(ch)
            sleep_until(time.perf_counter() + self.PER_CHAR, stop)
        self.index = len(self.text)


def send_unicode(unit, up):
    inp = INPUT()
    inp.type = 1  # INPUT_KEYBOARD
    inp.ki.wVk = 0
    inp.ki.wScan = unit
    inp.ki.dwFlags = 0x0004 | (0x0002 if up else 0)   # KEYEVENTF_UNICODE (| KEYUP)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def type_char(ch):
    if ch in "\r\n":
        send_key(0x0D, 0x1C, 0, False)
        send_key(0x0D, 0x1C, 0, True)
    elif ch == "\t":
        send_key(0x09, 0x0F, 0, False)
        send_key(0x09, 0x0F, 0, True)
    elif ch.isprintable():
        b = ch.encode("utf-16-le")
        for i in range(0, len(b), 2):   # characters outside the basic range go as two halves
            unit = b[i] | (b[i + 1] << 8)
            send_unicode(unit, False)
            send_unicode(unit, True)


# ---- start later
def parse_clock(text):
    """'21:30', '9:05', '9.05', '930pm', '9:30 AM' -> (hour, minute), or None."""
    t = str(text or "").strip().lower().replace(" ", "").replace(".", ":")
    pm = am = False
    if t.endswith("pm"):
        pm, t = True, t[:-2]
    elif t.endswith("am"):
        am, t = True, t[:-2]
    if ":" in t:
        a, _, b = t.partition(":")
    elif t.isdigit() and 3 <= len(t) <= 4:
        a, b = t[:-2], t[-2:]
    elif t.isdigit() and (am or pm):
        a, b = t, "0"
    else:
        return None
    if not (a.isdigit() and b.isdigit() and 1 <= len(a) <= 2 and 1 <= len(b) <= 2):
        return None
    h, m = int(a), int(b)
    if am or pm:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if pm else 0)
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return h, m


def seconds_until(h, m, now=None):
    """Seconds from now until the next h:m on the clock (today if it is still ahead, otherwise tomorrow)."""
    now = time.time() if now is None else now
    lt = time.localtime(now)
    target = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))
    if target <= now:
        target = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + 1, h, m, 0, 0, 0, -1))
    return target - now


def later_delay(mode, value, unit, at_text, now=None):
    """Seconds to wait for START LATER, or None when the settings aren't usable."""
    if mode == "at":
        hm = parse_clock(at_text)
        return None if hm is None else seconds_until(hm[0], hm[1], now)
    try:
        secs = float(value) * UNIT_SECONDS.get(unit, 1)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(secs) or secs <= 0:
        return None
    return min(secs, MAX_LATER_S)


# ---- statistics
class Stats:
    """Click totals, per-day totals and CPS tester results. Saved in stats.json."""
    KEEP_DAYS, KEEP_TESTS = 90, 40

    def __init__(self):
        self.clear()

    def clear(self):
        self.totals = {"clicks": 0, "runs": 0, "seconds": 0.0, "longest": 0.0, "best_avg": 0.0, "peak": 0.0,
                       "plays": 0, "play_seconds": 0.0}
        self.days, self.tests, self.bests = {}, [], {}
        self.dirty = False

    @staticmethod
    def day_key(now=None):
        return time.strftime("%Y-%m-%d", time.localtime(now))

    def _day(self, now=None):
        k = self.day_key(now)
        d = self.days.get(k)
        if d is None:
            d = self.days[k] = {"clicks": 0, "runs": 0, "seconds": 0.0, "plays": 0}
            for old in sorted(self.days)[:-self.KEEP_DAYS]:
                del self.days[old]
        return d

    def run_started(self, now=None):
        self.totals["runs"] += 1
        self._day(now)["runs"] += 1
        self.dirty = True

    def add_clicks(self, n, secs, rate=0.0, now=None):
        n, secs = max(int(n), 0), max(float(secs), 0.0)
        self.totals["clicks"] += n
        self.totals["seconds"] += secs
        d = self._day(now)
        d["clicks"] += n
        d["seconds"] += secs
        if secs >= 0.2 and rate > self.totals["peak"]:
            self.totals["peak"] = float(rate)
        self.dirty = True

    def run_finished(self, count, secs):
        t = self.totals
        t["longest"] = max(t["longest"], float(secs))
        if secs >= 2.0 and count > 0:
            t["best_avg"] = max(t["best_avg"], count / secs)
        self.dirty = True

    def play_finished(self, loops, secs, now=None):
        self.totals["plays"] += 1
        self.totals["play_seconds"] += max(float(secs), 0.0)
        self._day(now)["plays"] += 1
        self.dirty = True

    def add_test(self, rec):
        """Remember a CPS tester result. Returns True when it is a new best for its mode (and not the first)."""
        rec = {"t": float(rec.get("t", time.time())), "mode": str(rec["mode"]), "secs": float(rec["secs"]),
               "clicks": int(rec["clicks"]), "avg": float(rec["avg"]), "peak": float(rec["peak"]),
               "steady": float(rec["steady"])}
        self.tests.insert(0, rec)
        del self.tests[self.KEEP_TESTS:]
        old = self.bests.get(rec["mode"], 0.0)
        new_best = rec["avg"] > old and old > 0
        if rec["avg"] > old:
            self.bests[rec["mode"]] = rec["avg"]
        self.dirty = True
        return new_best

    def today(self, now=None):
        d = self.days.get(self.day_key(now))
        return dict(d) if d else {"clicks": 0, "runs": 0, "seconds": 0.0, "plays": 0}

    # ---- file
    def to_dict(self):
        return {"format": "OverClock stats", "version": 1, "totals": self.totals, "days": self.days,
                "tests": self.tests, "bests": self.bests}

    def load(self, path):
        self.clear()
        try:
            data = read_json(path)
            if not isinstance(data, dict):
                raise ValueError("not a stats file")
        except Exception:
            return False

        def num(v, lo=0.0, hi=1e15):
            try:
                x = float(v)
                return min(max(x, lo), hi) if math.isfinite(x) else lo
            except (TypeError, ValueError):
                return lo
        t = data.get("totals") if isinstance(data.get("totals"), dict) else {}
        for k in ("clicks", "runs", "plays"):
            self.totals[k] = int(num(t.get(k)))
        for k in ("seconds", "longest", "best_avg", "peak", "play_seconds"):
            self.totals[k] = num(t.get(k))
        days = data.get("days") if isinstance(data.get("days"), dict) else {}
        for k in sorted(days)[-self.KEEP_DAYS:]:
            d = days[k]
            if isinstance(k, str) and len(k) == 10 and isinstance(d, dict):
                self.days[k] = {"clicks": int(num(d.get("clicks"))), "runs": int(num(d.get("runs"))),
                                "seconds": num(d.get("seconds")), "plays": int(num(d.get("plays")))}
        for r in (data.get("tests") if isinstance(data.get("tests"), list) else [])[:self.KEEP_TESTS]:
            try:
                if r["mode"] in TESTER_MODES:
                    self.tests.append({"t": num(r.get("t")), "mode": r["mode"], "secs": num(r.get("secs")),
                                       "clicks": int(num(r.get("clicks"))), "avg": num(r.get("avg")),
                                       "peak": num(r.get("peak")), "steady": num(r.get("steady"), 0.0, 100.0)})
            except Exception:
                continue
        b = data.get("bests") if isinstance(data.get("bests"), dict) else {}
        for m in TESTER_MODES:
            if m in b:
                self.bests[m] = num(b[m])
        self.dirty = False
        return True

    def save(self, path):
        if not self.dirty:
            return
        write_json(path, self.to_dict())
        self.dirty = False


# ---- CPS tester maths
class CpsMeter:
    """Counts clicks and works out the live numbers. click() is called for every click, so it does very little;
    everything else is worked out when the window asks (snapshot)."""
    B = 0.1   # clicks are counted in 0.1 s slots

    def __init__(self, duration=0.0, idle_end=2.0):
        self.duration = float(duration)   # seconds, or 0 = FREE: ends after idle_end seconds without a click
        self.idle_end = idle_end
        self.reset()

    def reset(self):
        self.t0 = self.last = None
        self.n = 0
        self.btn = [0, 0, 0]
        self.cnt = []
        self.k = 0               # number of gaps between clicks
        self.mean = self.m2 = 0.0   # running mean / spread of the gaps (Welford)
        self.gap_max = 0.0
        self.done = False
        self.t_end = None
        self._peak, self._pi = 0.0, 0

    def click(self, t, button=1):
        """Count one click at time t. Returns False if the test is over (the click wasn't counted)."""
        if self.done:
            return False
        if self.t0 is None:
            self.t0 = t
        elif self.duration and t - self.t0 >= self.duration:
            self.finish(self.t0 + self.duration)
            return False
        last = self.last
        if last is not None:
            d = t - last
            self.k += 1
            delta = d - self.mean
            self.mean += delta / self.k
            self.m2 += delta * (d - self.mean)
            if d > self.gap_max:
                self.gap_max = d
        self.last = t
        self.n += 1
        if 1 <= button <= 3:
            self.btn[button - 1] += 1
        i = int((t - self.t0) / self.B)
        c = self.cnt
        if i >= len(c):
            c.extend([0] * (i + 1 - len(c)))
        c[i] += 1
        return True

    def finish(self, t_end=None):
        if self.done or self.t0 is None:
            return
        self.done = True
        self.t_end = t_end if t_end is not None else (self.last if self.last is not None else self.t0)

    def tick(self, now):
        """Call regularly: ends a timed test on time, and a FREE test after a pause. Returns True when it just ended."""
        if self.done or self.t0 is None:
            return False
        if self.duration and now - self.t0 >= self.duration:
            self.finish(self.t0 + self.duration)
            return True
        if not self.duration and self.last is not None and now - self.last >= self.idle_end:
            self.finish(self.last)
            return True
        return False

    def _window(self, upto, ci):
        """Clicks in the last 1 s of slots up to slot ci (inclusive), and how long that stretch is."""
        lo = max(ci - 9, 0)
        c = self.cnt
        total = sum(c[lo:min(ci + 1, len(c))])
        return total, lo

    def snapshot(self, now):
        """The numbers for the display."""
        if self.t0 is None:
            return {"time": 0.0, "clicks": 0, "cps": 0.0, "avg": 0.0, "peak": 0.0, "steady": 0.0,
                    "gap": 0.0, "btn": [0, 0, 0], "done": False, "idle": 0.0}
        end = self.t_end if self.done else now
        el = max(end - self.t0, 0.0)
        shown = self.duration if (self.done and self.duration) else el
        B = self.B
        ci = int(el / B)
        total, lo = self._window(el, ci)
        cps = self.n / 0.25 if el < 0.25 else total / max(el - lo * B, 0.25)
        avg = self.n / max(shown, 0.25)
        # the best full second so far: look at each slot that has completed since last time
        last_full = len(self.cnt) - 1 if self.done else ci - 1
        for i in range(self._pi, last_full + 1):
            if (i + 1) * B >= 0.5:
                s, _lo = self._window(el, i)
                length = min((i + 1) * B, 1.0)
                self._peak = max(self._peak, s / length)
        self._pi = max(self._pi, last_full + 1)
        peak = max(self._peak, avg if el < 0.5 else 0.0)
        steady = 0.0
        if self.k >= 3 and self.mean > 0:
            cv = math.sqrt(max(self.m2 / self.k, 0.0)) / self.mean
            steady = max(0.0, 1.0 - min(cv, 1.0)) * 100.0
        return {"time": shown if self.done else el, "clicks": self.n, "cps": cps, "avg": avg, "peak": max(peak, 0.0),
                "steady": steady, "gap": self.gap_max, "btn": list(self.btn), "done": self.done,
                "idle": (now - self.last) if self.last is not None else 0.0}

    def series(self, now, span=30.0):
        """CPS over time for the graph: [(seconds ago, cps)] for the last `span` seconds, oldest first. Each point is
        the average over the second leading up to it."""
        if self.t0 is None or not self.cnt:
            return []
        B = self.B
        end = (self.t_end if self.done else now) - self.t0
        last_slot = min(int(end / B), len(self.cnt) - 1)
        first = max(int((end - span) / B), 0)
        out = []
        c = self.cnt
        run = sum(c[max(first - 9, 0):first])      # the slots just before the first point
        for i in range(first, last_slot + 1):
            run += c[i]
            if i - 10 >= 0:
                run -= c[i - 10]
            out.append((i * B - end, run / min((i + 1) * B, 1.0)))
        return out


def fmt_span(sec):
    """Seconds -> 4:05 or 1:02:03 (for the stats)."""
    sec = max(int(sec), 0)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


# ---------------------------------------------------------------- safety guard
class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def set_cursor(x, y):
    user32.SetCursorPos(x, y)


class WinApi:
    """The few Windows calls the safety guard needs, all in one place."""
    own_pid = os.getpid()

    def __init__(self):
        self.k, self.u = k, u = ctypes.windll.kernel32, user32
        vp, dw = ctypes.c_void_p, wintypes.DWORD
        self.dwm = None

        def part(what, setup):
            """Each group of Windows calls is set up on its own, so a hiccup in one never takes the corner kill down."""
            try:
                setup()
            except Exception as e:
                log_error(f"guard api ({what}): {type(e).__name__}: {e}")

        def monitors():
            u.MonitorFromPoint.restype, u.MonitorFromPoint.argtypes = vp, [wintypes.POINT, dw]
            u.GetMonitorInfoW.argtypes = [vp, ctypes.POINTER(MONITORINFO)]

        def windows():
            u.GetForegroundWindow.restype = vp
            u.GetWindowThreadProcessId.argtypes = [vp, ctypes.POINTER(dw)]
            u.IsWindowVisible.argtypes = [vp]
            u.GetWindow.restype, u.GetWindow.argtypes = vp, [vp, wintypes.UINT]
            u.GetWindowLongW.restype, u.GetWindowLongW.argtypes = ctypes.c_long, [vp, ctypes.c_int]

        def processes():
            k.CreateToolhelp32Snapshot.restype, k.CreateToolhelp32Snapshot.argtypes = vp, [dw, dw]
            k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [vp, ctypes.POINTER(PROCESSENTRY32W)]
            k.OpenProcess.restype, k.OpenProcess.argtypes = vp, [dw, wintypes.BOOL, dw]
            k.QueryFullProcessImageNameW.argtypes = [vp, dw, wintypes.LPWSTR, ctypes.POINTER(dw)]
            k.TerminateProcess.argtypes = [vp, wintypes.UINT]
            k.CloseHandle.argtypes = [vp]
            k.GetCurrentProcess.restype = vp

        def dwm():
            d = ctypes.windll.dwmapi
            d.DwmGetWindowAttribute.argtypes = [vp, dw, vp, dw]
            self.dwm = d

        part("monitors", monitors)
        part("windows", windows)
        part("processes", processes)
        part("dwm", dwm)

    def cursor(self):
        return cursor_pos()

    def monitor_rect(self, x, y):
        """(left, top, right, bottom) of the monitor the point is on."""
        try:
            mon = self.u.MonitorFromPoint(wintypes.POINT(x, y), 2)  # nearest monitor
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if mon and self.u.GetMonitorInfoW(mon, ctypes.byref(info)):
                r = info.rcMonitor
                return r.left, r.top, r.right, r.bottom
        except Exception:
            pass
        return 0, 0, self.u.GetSystemMetrics(0), self.u.GetSystemMetrics(1)

    def foreground(self):
        return self.u.GetForegroundWindow()

    def window_pid(self, hwnd):
        pid = wintypes.DWORD(0)
        self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def exe_name(self, pid):
        """Program file name (lower case), or 'pid1234' when Windows won't say (e.g. an admin-only program)."""
        h = self.k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            try:
                buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
                if self.k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                    return os.path.basename(buf.value).lower()
            finally:
                self.k.CloseHandle(h)
        return f"pid{pid}"

    def processes(self):
        """{pid: (exe name, parent pid)} for everything running."""
        out = {}
        snap = self.k.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
        if snap in (None, 0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
            return out
        try:
            e = PROCESSENTRY32W()
            e.dwSize = ctypes.sizeof(e)
            ok = self.k.Process32FirstW(snap, ctypes.byref(e))
            for _ in range(20000):  # (a cap, so an odd answer from Windows can never loop forever)
                if not ok:
                    break
                out[e.th32ProcessID] = (e.szExeFile.lower(), e.th32ParentProcessID)
                ok = self.k.Process32NextW(snap, ctypes.byref(e))
        finally:
            self.k.CloseHandle(snap)
        return out

    def visible_pids(self):
        """Process ids that own a normal, visible, top-level window (i.e. an app you can see)."""
        pids, u, dwm = set(), self.u, self.dwm

        def each(hwnd, _):
            try:
                if u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd, 4) and not (u.GetWindowLongW(hwnd, -20) & 0x80):
                    cloaked = ctypes.c_int(0)  # hidden UWP windows count as "visible" but are cloaked
                    if dwm is not None:
                        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
                    if not cloaked.value:
                        pids.add(self.window_pid(hwnd))
            except Exception:
                pass
            return True

        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, wintypes.LPARAM)(each), 0)
        return pids

    def terminate(self, pid):
        h = self.k.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
        if not h:
            return False
        try:
            return bool(self.k.TerminateProcess(h, 1))
        finally:
            self.k.CloseHandle(h)

    def kill_self(self):
        try:
            self.k.TerminateProcess(self.k.GetCurrentProcess(), 1)  # instant, no clean-up that could hang
        finally:
            os._exit(1)


class Guard(threading.Thread):
    """Safety watchdog. It runs on its own thread, separate from the window and the clicking, so it keeps
    working even if the window is frozen. It only does anything while a run is armed.
      CORNER   mouse in the top-right corner of the screen -> OverClock closes (it watches all the time, over
               any window, and on a thread of its own so nothing else in the guard can hold it up).
      APP LOCK another app comes to the front -> clicking stops.
      CLOSE    a new app opens while clicking -> clicking stops and the app is closed."""
    CORNER_PX = 6          # size of the kill corner, in screen pixels
    CORNER_DWELL = 0.03    # while clicking: the mouse must stay in the corner this long (seconds)
    IDLE_DWELL = 0.8       # when nothing is running: hold it this long, so just clicking a window's X never sets it off
    SAME_APP = frozenset({"applicationframehost.exe", "windows10universal.exe"})  # a Store app's window and its frame
    PROTECTED = frozenset({
        "explorer.exe", "dwm.exe", "csrss.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe",
        "smss.exe", "wininit.exe", "fontdrvhost.exe", "sihost.exe", "taskhostw.exe", "ctfmon.exe",
        "runtimebroker.exe", "applicationframehost.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
        "searchhost.exe", "searchapp.exe", "textinputhost.exe", "securityhealthsystray.exe", "msmpeng.exe",
        "consent.exe", "logonui.exe", "lockapp.exe", "werfault.exe", "taskmgr.exe", "procexp.exe", "procexp64.exe",
        "processhacker.exe", "perfmon.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "conhost.exe",
        "windowsterminal.exe", "wt.exe", "python.exe", "pythonw.exe", "py.exe",
    })

    def __init__(self, api=None, kill_self=None, note_file=None):
        super().__init__(daemon=True)
        self.api = api or WinApi()
        self.kill_self = kill_self or self.api.kill_self
        self.note_file = note_file or NOTE_FILE
        self.logged = False
        self.rect = None           # the screen the mouse was last seen on (saves a Windows call each time)
        self.corner_since = None
        self._dwell = None         # which hold time corner_since is counting for (idle or running)
        self.standing = False      # CORNER is on: watch the corner even when nothing is running
        self.corner_thread = None
        self.mx = threading.Lock()
        self.armed = False
        self.tripped = None        # why a run was stopped (the window picks this up)
        self.closed = []           # programs that were closed
        self.run_stop = None       # the click thread's stop event
        self.corner = self.lock_on = self.close_on = False
        self.lock_name = None
        self.ok_hwnd = None
        self.baseline, self.safe_pids, self.names = set(), set(), {}
        self.next_fg = self.next_scan = 0.0
        self.grace_until = None
        self.before_kill = None    # called just before the corner kill (macro playback lets go of held keys)

    # ---- arming
    def arm(self, run_stop, corner=True, lock=True, close=True):
        a = self.api
        with self.mx:
            self.run_stop = run_stop
            self.corner, self.lock_on, self.close_on = bool(corner), bool(lock), bool(close)
            self.tripped, self.closed, self.names = None, [], {}
            fg = a.foreground()
            self.ok_hwnd = fg
            self.lock_name = None  # the program in front when clicking starts (not OverClock itself)
            if fg and a.window_pid(fg) != a.own_pid:
                self.lock_name = self.name_of(fg)
            procs = a.processes() if close else {}
            self.baseline = set(procs)
            self.safe_pids = self.ancestors(a.own_pid, procs)
            self.corner_since, self.rect = None, None
            self.next_fg = self.next_scan = 0.0
            self.grace_until = None
            self.armed = True

    def disarm(self):
        with self.mx:
            self.armed = False
            self.run_stop = None
            self.corner_since = None

    def set_standing(self, on):
        """CORNER switch (and not recording): keep watching the corner when nothing is running."""
        self.standing = bool(on)

    @staticmethod
    def ancestors(pid, procs):
        out = {pid}
        while pid in procs and procs[pid][1] not in out and procs[pid][1] in procs:
            pid = procs[pid][1]
            out.add(pid)
        return out

    @staticmethod
    def descendants(pid, procs):
        out, todo = set(), [pid]
        while todo:
            cur = todo.pop()
            for p, (_name, parent) in procs.items():
                if parent == cur and p not in out and p != pid:
                    out.add(p)
                    todo.append(p)
        return out

    def name_of(self, hwnd):
        pid = self.api.window_pid(hwnd)
        n = self.names.get(pid)
        if n is None:
            n = self.names[pid] = self.api.exe_name(pid)
        return n

    # ---- the three checks
    def in_zone(self, x, y):
        """True when (x, y) is inside the top-right corner square of the screen it is on."""
        r = self.rect
        if r is None or not (r[0] <= x < r[2] and r[1] <= y < r[3]):
            r = self.rect = self.api.monitor_rect(x, y)
        return x >= r[2] - self.CORNER_PX and y <= r[1] + self.CORNER_PX - 1

    def corner_hot(self):
        """Called by the click thread before every batch: True = the mouse is in the kill corner, send nothing."""
        if not (self.armed and self.corner):
            return False
        try:
            return self.in_zone(*self.api.cursor())
        except Exception:
            return False

    def check_foreground(self):
        """None if the program in front is allowed, else a short reason."""
        a = self.api
        hwnd = a.foreground()
        if not hwnd or hwnd == self.ok_hwnd:
            return None
        if a.window_pid(hwnd) == a.own_pid:
            self.ok_hwnd = hwnd
            return None
        name = self.name_of(hwnd)
        if self.lock_name is None:  # started from OverClock's own button: lock onto the first program you click into
            self.lock_name, self.ok_hwnd = name, hwnd
            return None
        if name == self.lock_name or {name, self.lock_name} <= self.SAME_APP:
            self.ok_hwnd = hwnd
            return None
        return f"{name} came to the front"

    def fast_check(self):
        """Called by the click thread before every batch. False = stop now."""
        if not (self.armed and self.lock_on):
            return True
        try:
            reason = self.check_foreground()
        except Exception:
            return True
        if reason:
            self.trip(reason)
            return False
        return True

    def is_protected(self, pid, name):
        return (pid == self.api.own_pid or pid in self.safe_pids or name in self.PROTECTED
                or name.startswith("roblox") or name.startswith("overclock")
                or (self.lock_name is not None and name == self.lock_name))

    def scan_new_apps(self):
        a = self.api
        procs = a.processes()
        new = [p for p in procs if p not in self.baseline]
        if not new:
            return
        vis = a.visible_pids()
        shut, failed = [], []
        for pid in new:
            if pid in self.baseline or pid not in vis:  # background helpers aren't apps; checked again next time
                continue
            name = procs[pid][0]
            if self.is_protected(pid, name):
                self.baseline.add(pid)
                continue
            victims = [pid] + sorted(self.descendants(pid, procs))
            ok = False
            for v in victims:
                vname = procs[v][0]
                if v == pid or not self.is_protected(v, vname):
                    ok = a.terminate(v) or ok
                self.baseline.add(v)
            (shut if ok else failed).append(name)
        if shut or failed:
            self.closed.extend(shut)
            what = ("closed " + ", ".join(sorted(set(shut)))) if shut else \
                   ("couldn't close " + ", ".join(sorted(set(failed))))
            self.trip(what)

    def trip(self, reason):
        if self.tripped is None:
            self.tripped = reason
        rs = self.run_stop
        if rs is not None:
            rs.set()
        if self.grace_until is None:  # keep watching briefly so an app that is still opening gets closed too
            self.grace_until = time.perf_counter() + 1.5

    def fire_corner(self):
        try:
            os.makedirs(os.path.dirname(self.note_file), exist_ok=True)
            with open(self.note_file, "w", encoding="utf-8") as fh:
                fh.write(f"corner {int(time.time())}")
        except Exception:
            pass
        try:
            if self.before_kill:
                self.before_kill()
        except Exception:
            pass
        self.kill_self()

    # ---- the watchdog loops
    def corner_step(self, now=None):
        """The corner kill. While a run is armed the mouse only has to stay in the corner for a blink; when nothing is
        running it has to be held there a moment, so clicking the X of a maximized window never sets it off."""
        now = time.perf_counter() if now is None else now
        if self.armed:
            live, dwell = self.corner, self.CORNER_DWELL
        else:
            live, dwell = self.standing, self.IDLE_DWELL
        if not live:
            self.corner_since = None
            return
        if dwell != self._dwell:   # went from idle to running (or back): count again from zero
            self._dwell, self.corner_since = dwell, None
        if self.in_zone(*self.api.cursor()):
            if self.corner_since is None:
                self.corner_since = now
            elif now - self.corner_since >= dwell:
                self.fire_corner()
        else:
            self.corner_since = None

    def slow_step(self, now):
        """APP LOCK and AUTO-CLOSE."""
        if self.lock_on and now >= self.next_fg:
            self.next_fg = now + 0.008
            reason = self.check_foreground()
            if reason:
                self.trip(reason)
        if self.close_on and now >= self.next_scan:
            self.next_scan = now + 0.12
            self.scan_new_apps()
        if self.grace_until is not None and now > self.grace_until:
            self.armed = False

    def step(self):
        now = time.perf_counter()
        self.corner_step(now)
        self.slow_step(now)

    def start(self):
        super().start()
        self.corner_thread = threading.Thread(target=self.run_corner, name="corner-watch", daemon=True)
        self.corner_thread.start()

    def run_corner(self):
        """The corner watcher: a loop of its own, so a slow app scan or a stuck window call can never delay it."""
        logged = False
        while True:
            try:
                if self.corner if self.armed else self.standing:
                    self.corner_step()
                    time.sleep(0.002 if self.armed else 0.01)
                    continue
                self.corner_since = None
            except Exception as e:  # a watchdog must never die
                if not logged:
                    logged = True
                    log_error(f"corner watch: {type(e).__name__}: {e}")
            time.sleep(0.05)

    def run(self):
        while True:
            if not self.armed:
                time.sleep(0.05)
                continue
            try:
                self.slow_step(time.perf_counter())
            except Exception as e:  # a watchdog must never die
                if not self.logged:
                    self.logged = True
                    log_error(f"guard: {type(e).__name__}: {e}")
            time.sleep(0.002)


# ---------------------------------------------------------------- worker threads
class ClickWorker(threading.Thread):
    MAX_BURST = 32  # clicks per SendInput call in MAX mode
    HOLD = 0.15     # FIXED target: how long the mouse must sit still before clicking carries on

    def __init__(self, cfg, guard=None):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.guard = guard
        self.count = 0
        self.deadline = None   # perf_counter() time STOP AFTER runs out
        self.next_due = None   # perf_counter() time of the next click (interval modes)
        self.reason = None     # "time" or "count" when the run ended by itself
        self.stop_event = threading.Event()

    def remaining(self):
        d = self.deadline
        return None if d is None else max(d - time.perf_counter(), 0.0)

    def next_in(self):
        d = self.next_due
        return None if d is None else max(d - time.perf_counter(), 0.0)

    def run(self):
        c, g = self.cfg, self.guard
        down, up, _ = BUTTONS[c["button"]]
        per = 2 if c["double"] else 1
        limit = c["repeat"]
        interval = c.get("interval_s") or (1.0 / c["cps"] if c["cps"] else 0.0)  # 0 = MAX mode; interval_s = EVERY
        jitter = c["jitter"]
        pos = c["pos"]
        yielding = bool(pos and c.get("yield_move"))    # FIXED target: let go of the mouse while you move it
        seat, hold_until, last = None, 0.0, None
        next_t = time.perf_counter()
        if c.get("limit_s"):
            self.deadline = next_t + c["limit_s"]
        while not self.stop_event.is_set():
            now = time.perf_counter()
            if self.deadline is not None and now >= self.deadline:
                self.reason = "time"
                break
            if g is not None:
                if g.corner_hot():      # the mouse is in the kill corner: send nothing (the guard closes OverClock)
                    time.sleep(0.001)
                    continue
                if not g.fast_check():  # another app came to the front
                    break
            if yielding:
                if now < hold_until:    # you are moving the mouse: wait until it has been still for a moment
                    cur = cursor_pos()
                    if cur != last:
                        last, hold_until = cur, now + self.HOLD
                    time.sleep(0.004)
                    continue
                if hold_until:
                    hold_until, next_t = 0.0, now
                cur = cursor_pos()
                if seat is not None and cur != seat:  # somebody moved it
                    seat, last, hold_until = None, cur, now + self.HOLD
                    continue
                if cur != pos:
                    set_cursor(*pos)
                    cur = cursor_pos()
                seat = cur
            if interval:
                self.next_due = next_t
                if now < next_t:
                    sleep_until(next_t if self.deadline is None else min(next_t, self.deadline), self.stop_event)
                    continue
                n = 0
                while next_t <= now and n < 256:  # every click that is due goes out in one batch
                    n += 1
                    next_t += interval * (1 + random.uniform(-jitter, jitter)) if jitter else interval
                if next_t < now - 0.05:
                    next_t = now  # fell behind; don't try to catch up
                self.next_due = next_t
            else:
                n = self.MAX_BURST
            if limit:
                n = min(n, limit - self.count)
            if pos and not yielding:
                user32.SetCursorPos(*pos)
            send_clicks(down, up, n * per)
            self.count += n
            if limit and self.count >= limit:
                self.reason = "count"
                break
            if not interval:
                time.sleep(0)  # let the UI thread (and your hotkey) breathe


# ---------------------------------------------------------------- custom widgets
class GlowBorder:
    """Animated conic-gradient border: four thin canvases around the window, colours flowing around the loop."""
    N, T = 28, 2  # segments per edge, thickness in px

    def __init__(self, root, app):
        # width/height 1: Tk's default canvas size (10cm x 7cm) would otherwise set a minimum window size
        mk = lambda: tk.Canvas(root, bg=BG, highlightthickness=0, width=1, height=1)
        self.edges = {"top": mk(), "right": mk(), "bottom": mk(), "left": mk()}
        app.cf(self.edges["top"], height=self.T)
        app.cf(self.edges["bottom"], height=self.T)
        app.cf(self.edges["left"], width=self.T)
        app.cf(self.edges["right"], width=self.T)
        self.edges["top"].grid(row=0, column=0, columnspan=3, sticky="ew")
        self.edges["left"].grid(row=1, column=0, sticky="ns")
        self.edges["right"].grid(row=1, column=2, sticky="ns")
        self.edges["bottom"].grid(row=2, column=0, columnspan=3, sticky="ew")
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)
        N = self.N
        # position along the perimeter (0..4) of segment i, per edge
        self.spot = {
            "top": lambda i: i / N, "right": lambda i: 1 + i / N,
            "bottom": lambda i: 2 + (N - 1 - i) / N, "left": lambda i: 3 + (N - 1 - i) / N,
        }
        self.items = {}
        for name, c in self.edges.items():
            self.items[name] = [c.create_rectangle(0, 0, 1, 1, width=0, fill=BG) for _ in range(N)]
            c.bind("<Configure>", lambda e, n=name: self.layout(n, e.width, e.height))
        app.tickers.append(self.refresh)

    def layout(self, name, w, h):
        horizontal = name in ("top", "bottom")
        length = w if horizontal else h
        for i, item in enumerate(self.items[name]):
            a, b = i * length / self.N, (i + 1) * length / self.N + 1
            self.edges[name].coords(item, (a, 0, b, h) if horizontal else (0, a, w, b))

    def refresh(self, p):
        k = len(PALETTE) / 4.0  # four edges = exactly one trip around the palette, so it loops seamlessly
        for name, items in self.items.items():
            c, spot = self.edges[name], self.spot[name]
            for i, item in enumerate(items):
                c.itemconfig(item, fill=color_at(p + spot(i) * k))


class Btn(tk.Label):
    def __init__(self, master, app, text, command, filled=False, offset=0.0, font=None, pady=7, padx=10):
        super().__init__(master, text=text, font=font or app.f_btn, cursor="hand2", bd=0, highlightthickness=1)
        app.cf(self, padx=padx, pady=pady)
        self.app, self.cmd, self.filled, self.offset = app, command, filled, offset
        self.enabled, self.hover, self.override = True, False, None
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        app.tickers.append(self.refresh)
        self.refresh(app.phase)

    def _click(self, _e):
        if self.enabled and self.cmd:
            self.cmd()

    def _set_hover(self, flag):
        self.hover = flag
        self.refresh(self.app.phase)

    def refresh(self, p):
        c = self.override or color_at(p + self.offset, True)
        if self.filled:
            bg, fg, edge = (lighten(c, 0.3) if self.hover else c), "#000000", c
        else:
            bg, fg, edge = (FIELD_HI if self.hover else FIELD), c, EDGE
        self.configure(bg=bg, fg=fg, highlightbackground=edge, highlightcolor=edge)


class MiniScroll(tk.Canvas):
    """Slim scrollbar for a Text widget, coloured by the rotating palette."""

    def __init__(self, master, app, target):
        super().__init__(master, width=app.px(6), height=1, bg=BG, highlightthickness=0, cursor="hand2")
        self.app, self.target, self.min_len = app, target, app.px(18)
        self.lo, self.hi = 0.0, 1.0
        target.configure(yscrollcommand=self.set)
        self.bind("<Configure>", lambda e: self.redraw(self.app.phase))
        self.bind("<Button-1>", self._jump)
        self.bind("<B1-Motion>", self._jump)
        app.tickers.append(self.redraw)

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self.redraw(self.app.phase)

    def redraw(self, p):
        self.delete("all")
        if self.hi - self.lo >= 0.999:  # everything fits, nothing to scroll
            return
        h, w = self.winfo_height(), self.winfo_width()
        y0 = self.lo * h
        y1 = max(self.hi * h, y0 + self.min_len)
        self.create_rectangle(1, y0, w - 1, y1, fill=color_at(p, True), width=0)

    def _jump(self, e):
        h = max(self.winfo_height(), 1)
        span = self.hi - self.lo
        self.target.yview_moveto(min(max(e.y / h - span / 2, 0.0), 1.0 - span))


# ---------------------------------------------------------------- the app
class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)   # always on top of other windows
        self.dpi = max(self.root.winfo_fpixels("1i") / 96.0, 1.0)
        self.zoom = 1.0                  # window scale, 1.0 = the design size
        self.scale = self.dpi            # dpi * zoom
        self._aux = False                # True while building the help / record windows (they don't zoom)
        self.main_tickers, self.aux_tickers = [], []
        self._into = self.main_tickers
        self.rescalers = []              # re-apply every pixel size when the window scale changes
        self.fonts, self.afonts = {}, {}
        self.stats_text = "Drag the corner to resize"
        self._last_cfg = self._last_paint = 0.0
        self._ready = False              # becomes True after the first full draw
        self.bw1 = self.bh1 = None       # natural window size at zoom 1.0
        self.nat = (1, 1)                # natural window size at the current zoom
        self._last_size = None
        self._cfg_job = self._settle_job = self._save_job = None
        self._gp = None                  # grip drag state
        self.phase = 0.0
        self.worker = self.recorder = self.player = self.help_win = self.edit_win = self.lib_win = None
        self.prof_win = self.snip_win = self.stats_win = self.tester_win = None
        self.pending = self.typer = None  # START LATER waiting to fire / a snippet being typed
        self.hold_started = self.hold_prev = False
        self._stats_job = None
        self._st_t, self._st_n, self._run_t0, self._play_t0 = 0.0, 0, 0.0, 0.0
        self.snip_rows = []
        self.macro = Macro()             # the macro being worked on
        self._loading = False            # True while a macro's settings are being shown (that isn't an edit)
        self._macro_pending = False      # the working macro changed and needs keeping
        self._ed_select = None
        self.ask_dialog = None
        self.rec_t0 = 0.0
        self._dims = {}
        self.topic, self._hover_topic = "quick", None
        self.prev_hot = self.prev_rec = self.prev_play = False
        self.capturing = False           # True while the "press a key" hotkey dialog is open
        self.hotkey = (0x75, "F6")  # (virtual-key, display name): start / stop clicking
        self.hotkey_rec = (0x76, "F7")    # start / stop recording
        self.hotkey_play = (0x77, "F8")   # start / stop playback
        self.saved_pos = self.saved_size = None
        self.stat_prev = (time.perf_counter(), 0)
        self.guard = None                # the safety watchdog (see Guard)
        self.guard_handled = True        # True once a guard stop has been shown for the current run
        self._closed_seen = 0
        self.profiles = load_profiles()
        self.snips, self._snips_default = load_snippets()
        self.stats = Stats()
        self.stats.load(data_path("stats.json"))

        reg = self.root.register
        self.vc_digits = (reg(lambda p: p == "" or p.isdigit()), "%P")
        self.vc_decimal = (reg(lambda p: p == "" or p.replace(".", "", 1).isdigit()), "%P")
        self.vc_signed = (reg(lambda p: p in ("", "-") or p.lstrip("-").isdigit()), "%P")
        self.vc_sdecimal = (reg(lambda p: p in ("", "-", ".", "-.") or p.lstrip("-").replace(".", "", 1).isdigit()), "%P")
        self.vc_clock = (reg(lambda p: len(p) <= 8 and all(c in "0123456789:. apmAPM" for c in p)), "%P")

        sv = tk.StringVar
        self.v = {
            "cps": sv(value="25"), "max": tk.BooleanVar(value=False),
            "jit": tk.BooleanVar(value=False), "jit_pct": sv(value="20"),
            "button": sv(value="Left"), "ctype": sv(value="Single"),
            "repeat_mode": sv(value="until"), "repeat_n": sv(value="100"),
            "pos_mode": sv(value="current"), "x": sv(value="0"), "y": sv(value="0"),
            "mode": sv(value="auto"),
            "m_speed": sv(value="1"), "m_rep": sv(value="once"), "m_n": sv(value="1"), "m_gap": sv(value="0"),
            "m_moves": tk.BooleanVar(value=True), "m_keys": tk.BooleanVar(value=True),
            "m_wheel": tk.BooleanVar(value=True),
            "limit_on": tk.BooleanVar(value=False), "limit_val": sv(value="10"), "limit_unit": sv(value="SEC"),
            "every_on": tk.BooleanVar(value=False), "every_val": sv(value="10"), "every_unit": sv(value="SEC"),
            "fs_corner": tk.BooleanVar(value=True), "fs_lock": tk.BooleanVar(value=True),
            "fs_close": tk.BooleanVar(value=True),
            "run_mode": sv(value="toggle"), "hold_src": sv(value="KEY"),
            "later_on": tk.BooleanVar(value=False), "later_mode": sv(value="in"), "later_in": sv(value="10"),
            "later_unit": sv(value="SEC"), "later_at": sv(value="21:30"),
            "profile": sv(value=""), "tester_mode": sv(value="10"),
        }
        self.load_settings()
        if self.v["limit_unit"].get() not in UNIT_SECONDS:
            self.v["limit_unit"].set("SEC")
        if self.v["every_unit"].get() not in UNIT_SECONDS:
            self.v["every_unit"].set("SEC")
        if self.v["every_on"].get() and self.v["max"].get():   # they can't both be on
            self.v["every_on"].set(False)
        if self.v["mode"].get() not in self.VIEWS:
            self.v["mode"].set("auto")
        for key, ok, default in (("run_mode", RUN_MODES, "toggle"), ("hold_src", HOLD_SRCS, "KEY"),
                                 ("later_mode", ("in", "at"), "in"), ("later_unit", UNIT_ORDER, "SEC"),
                                 ("tester_mode", TESTER_MODES, "10")):
            if self.v[key].get() not in ok:
                self.v[key].set(default)
        self.v["later_on"].set(False)   # a wait is never carried over to the next launch
        if self.v["m_rep"].get() not in ("once", "count", "forever"):
            self.v["m_rep"].set("once")
        self.dedupe_hotkeys()
        self.load_last_macro()
        self.scale = self.dpi * self.zoom
        self.font_setup()
        self.build_fonts(self.fonts, self.zoom)
        self.build_fonts(self.afonts, 1.0)
        self.make_icon()
        self.build_main()
        self.natural_size()
        z = self.clamp_zoom(self.zoom)  # a saved size from a bigger screen may not fit this one
        if abs(z - self.zoom) > 0.01:
            self.set_zoom(z)
        self.update_limits()
        self.cv.configure(width=self.nat[0], height=self.nat[1])
        self.style_titlebar(self.root)
        for var in self.v.values():  # autosave whenever anything changes
            var.trace_add("write", self.queue_save)
        self.v["fs_corner"].trace_add("write", lambda *a: self.sync_corner())
        self.restore_geometry()
        self.start_guard()
        self.check_failsafe_note()
        self.refresh_buttons()
        self.root.update_idletasks()
        self.paint()
        self._ready = True
        self.cv.bind("<Configure>", self.on_configure)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(15, self.poll)
        self.root.after(40, self.tick)
        self.root.after(250, self.update_stats)

    # ---- scale and fonts. The main window scales with its size; the help / record windows stay fixed.
    @property
    def tickers(self):
        return self._into

    def px(self, n):
        return int(round(n * (self.dpi if self._aux else self.scale)))

    def _f(self, name):
        return (self.afonts if self._aux else self.fonts)[name]

    f_title = property(lambda s: s._f("title"))
    f_big = property(lambda s: s._f("big"))
    f_btn = property(lambda s: s._f("btn"))
    f_small = property(lambda s: s._f("small"))
    f_body = property(lambda s: s._f("body"))

    def font_setup(self):
        fam = set(tkfont.families())
        pick = lambda names, fb: next((n for n in names if n in fam), fb)
        self.ff = {
            "title": pick(["Bahnschrift SemiBold", "Bahnschrift", "Segoe UI Black", "Impact"], "Segoe UI"),
            "ui": pick(["Bahnschrift", "Segoe UI"], "Segoe UI"),
            "mono": pick(["Cascadia Mono", "Consolas"], "Courier New"),
        }
        try:
            self.ppt = float(self.root.tk.call("tk", "scaling"))  # screen pixels per point
        except Exception:
            self.ppt = 96.0 / 72.0 * self.dpi

    def build_fonts(self, store, z):
        for name, (kind, pt, weight, slant) in FONT_SPECS.items():
            size = -max(5, round(pt * self.ppt * z))  # negative = pixels, so scaling is smooth
            if name in store:
                store[name].configure(size=size)
            else:
                store[name] = tkfont.Font(family=self.ff[kind], size=size, weight=weight, slant=slant)

    def watch(self, var, fn):
        """Call fn() whenever var changes."""
        def cb(*_):
            try:
                fn()
            except tk.TclError:
                pass
        var.trace_add("write", cb)

    # Sizes are given in "design pixels" and re-applied whenever the window scale changes, so the UI can
    # scale in place instead of being rebuilt (rebuilding on every drag step made the window flicker).
    def _sc(self, v):
        return tuple(self.px(x) for x in v) if isinstance(v, (tuple, list)) else self.px(v)

    def _scaled(self, apply):
        apply()
        if not self._aux:  # help / record windows keep a fixed size
            self.rescalers.append(apply)

    def cf(self, w, **kw):
        """w.configure(...) with pixel sizes (padx, pady, bd, width, height, wraplength) in design pixels."""
        self._scaled(lambda: w.configure(**{k: self.px(v) for k, v in kw.items()}))
        return w

    def pk(self, w, **kw):
        """w.pack(...) with padx / pady / ipadx / ipady in design pixels."""
        self._scaled(lambda: w.pack_configure(**{k: self._sc(v) if k in ("padx", "pady", "ipadx", "ipady") else v
                                                 for k, v in kw.items()}))
        return w

    def gr(self, w, **kw):
        """w.grid(...) with padx / pady / ipadx / ipady in design pixels."""
        self._scaled(lambda: w.grid_configure(**{k: self._sc(v) if k in ("padx", "pady", "ipadx", "ipady") else v
                                                 for k, v in kw.items()}))
        return w

    def begin_aux(self):
        self._aux, self._into = True, self.aux_tickers

    def end_aux(self):
        self._aux, self._into = False, self.main_tickers

    # ============================================================ the main window
    # The main window is drawn on ONE canvas and redrawn in full, instead of being ~60 separate Windows
    # controls. That is what makes resizing clean: each frame is painted whole, so it can't tear or show
    # half-moved controls. Only the five text boxes are real controls. All sizes below are "design pixels"
    # (100% size); they are multiplied by self.scale when drawn.
    PAD, BORDER, GLOW_N = 16, 2, 20
    CPS_LO, CPS_HI = 1.0, 1000.0

    def build_main(self):
        cv = self.cv = tk.Canvas(self.root, bg=BG, highlightthickness=0, bd=0, width=1, height=1)
        cv.pack(fill="both", expand=True)
        self.anim, self.hits, self.ids = [], [], {}   # per-frame colour updates, clickable areas, item ids
        self.hover = self._grab = None
        self._tw = {}
        self.ent_item = {}
        self.slider_span = (0, 1)
        self._grip_t = 0.0
        self._paint_job = None
        V, F = self.v, self.fonts

        def mk(var, chars, vcmd, font):
            return tk.Entry(cv, textvariable=var, width=chars, justify="center", font=F[font], bg=FIELD, fg=TEXT,
                            disabledbackground=FIELD, disabledforeground=MUTED, insertbackground=TEXT,
                            relief="flat", bd=0, highlightthickness=1, highlightbackground=EDGE,
                            highlightcolor="#ffffff", validate="key", validatecommand=vcmd)

        self.ent = {
            "cps": mk(V["cps"], 6, self.vc_decimal, "big"), "ev": mk(V["every_val"], 6, self.vc_decimal, "big"),
            "jit": mk(V["jit_pct"], 3, self.vc_digits, "body"),
            "rep": mk(V["repeat_n"], 6, self.vc_digits, "body"),
            "x": mk(V["x"], 4, self.vc_signed, "body"), "y": mk(V["y"], 4, self.vc_signed, "body"),
            "lim": mk(V["limit_val"], 4, self.vc_decimal, "body"),
            "mspd": mk(V["m_speed"], 6, self.vc_decimal, "body"), "mn": mk(V["m_n"], 6, self.vc_digits, "body"),
            "mgap": mk(V["m_gap"], 6, self.vc_decimal, "body"),
            "lin": mk(V["later_in"], 5, self.vc_decimal, "body"), "lat": mk(V["later_at"], 7, self.vc_clock, "body"),
        }
        for var in V.values():
            self.watch(var, self.redraw_soon)
        self.watch(V["max"], self.on_max_change)
        self.on_max_change()
        self.watch(V["every_on"], self.on_every_change)
        self.watch(V["limit_on"], self.on_limit_change)
        self.on_limit_change()
        self.watch(V["m_rep"], self.on_mrep_change)
        self.on_mrep_change()
        self.watch(V["later_on"], self.on_later_change)
        self.on_later_change()
        for k in ("m_speed", "m_rep", "m_n", "m_gap"):
            self.watch(V[k], self.macro_settings_changed)
        cv.bind("<Motion>", self.on_motion)
        cv.bind("<Leave>", lambda e: self.set_hover(None, ""))
        cv.bind("<ButtonPress-1>", self.on_press)
        cv.bind("<B1-Motion>", self.on_drag)
        cv.bind("<ButtonRelease-1>", self.on_release)
        self.main_tickers.append(self.animate)
        try:  # the diagonal-resize cursor is called different things on different systems
            cv.configure(cursor="size_nw_se")
            cv.configure(cursor="")
            self.grip_cursor = "size_nw_se"
        except tk.TclError:
            self.grip_cursor = "bottom_right_corner"

    def text_w(self, txt, key):
        """Width of text in design pixels, measured at 100% (cached: measuring is slow)."""
        k = (txt, key)
        w = self._tw.get(k)
        if w is None:
            w = self._tw[k] = self.afonts[key].measure(txt) / self.dpi
        return w

    def natural_size(self):
        """Work out the window's natural size at 100% (without drawing anything)."""
        dims = []
        for view in self.VIEWS:
            self.paint(dry=True, view=view)
            dims.append((self.DW, self.DH))
        self.DW, self.DH = max(d[0] for d in dims), max(d[1] for d in dims)
        self.bw1, self.bh1 = self.DW * self.dpi, self.DH * self.dpi
        self.nat = (int(round(self.bw1 * self.zoom)), int(round(self.bh1 * self.zoom)))

    def redraw_soon(self, *_):
        if self._paint_job is None:
            self._paint_job = self.root.after_idle(self._redraw)

    def _redraw(self):
        self._paint_job = None
        self.paint()

    def slider_frac(self):
        try:
            v = float(self.v["cps"].get())
        except ValueError:
            v = self.CPS_LO
        v = min(max(v, self.CPS_LO), self.CPS_HI)
        return math.log(v / self.CPS_LO) / math.log(self.CPS_HI / self.CPS_LO)

    SPD_LO, SPD_HI = 0.1, 100.0

    def mspeed_frac(self):
        try:
            v = float(self.v["m_speed"].get())
        except ValueError:
            v = 1.0
        v = min(max(v, self.SPD_LO), self.SPD_HI)
        return math.log(v / self.SPD_LO) / math.log(self.SPD_HI / self.SPD_LO)

    def mslider_set(self, e):
        x0, x1 = self.mslider_span
        f = min(max((e.x - x0) / max(x1 - x0, 1), 0.0), 1.0)
        v = self.SPD_LO * (self.SPD_HI / self.SPD_LO) ** f
        if abs(v - 1.0) < 0.05:
            v = 1.0   # a little magnet at normal speed
        self.v["m_speed"].set(f"{v:.0f}" if v >= 10 else f"{v:.2f}".rstrip("0").rstrip("."))

    def slider_set(self, e):
        if self.v["max"].get() or self.v["every_on"].get():
            return
        x0, x1 = self.slider_span
        f = min(max((e.x - x0) / max(x1 - x0, 1), 0.0), 1.0)
        v = self.CPS_LO * (self.CPS_HI / self.CPS_LO) ** f
        self.v["cps"].set(f"{v:.0f}" if v >= 10 else f"{v:.1f}")

    BODY_END = 450.0   # where every menu's controls end (design px); the footer follows

    def paint(self, dry=False, view=None):
        """Draw the whole main window. With dry=True nothing is drawn; it only measures the natural size."""
        view = view or self.view
        s, cv, V, F = self.scale, self.cv, self.v, self.fonts
        P = lambda v: int(round(v * s))
        W = 4000.0 * s if dry else float(cv.winfo_width())
        H = 0.0 if dry else float(cv.winfo_height())
        wd = W / s
        L, R = self.PAD, wd - self.PAD
        need = [0.0]                      # widest fixed-size row (design px) = the natural window width
        tw = self.text_w                    # text widths come from the 100% fonts, so the layout stays linear
        if not dry:
            cv.delete("ui")
            self.anim, self.hits, self.ids = [], [], {}
            for it in self.ent_item.values():   # text boxes of the other view stay hidden
                cv.itemconfigure(it, state="hidden")

        def fit(x):
            need[0] = max(need[0], x + self.PAD)

        def text(x, y, txt, key, fill, anchor="w", **kw):
            if dry:
                return None
            return cv.create_text(P(x), P(y), text=txt, font=F[key], fill=fill, anchor=anchor, tags="ui", **kw)

        def rect(x0, y0, x1, y1, fill, outline):
            if dry:
                return None
            return cv.create_rectangle(P(x0), P(y0), P(x1), P(y1), fill=fill, outline=outline, width=1, tags="ui")

        def hit(x, y, w, h, key, press=None, drag=None, release=None, cursor="hand2"):
            if not dry:
                self.hits.append({"box": (P(x), P(y), P(x + w), P(y + h)), "key": key, "press": press,
                                  "drag": drag, "release": release, "cursor": cursor})

        def chip(key, x, y, w, h, label, font, colors, press):
            """A clickable rectangle with centred text. colors(p) -> (fill, text colour, edge colour)."""
            if dry:
                return
            r = rect(x, y, x + w, y + h, FIELD, FIELD)
            t = text(x + w / 2, y + h / 2, label, font, MUTED, "center")
            hit(x, y, w, h, key, press)
            last = [None]

            def fn(p):
                c = colors(p)
                if c != last[0]:
                    last[0] = c
                    cv.itemconfigure(r, fill=c[0], outline=c[2])
                    cv.itemconfigure(t, fill=c[1])
            fn(self.phase)
            self.anim.append(fn)

        def btn_colors(key, off, filled=False, red_when_running=False):
            def f(p):
                c = "#ff1744" if (red_when_running and self.worker) else color_at(p + off, True)
                hov = self.hover == key
                if filled:
                    return (lighten(c, 0.3) if hov else c, "#000000", c)
                return (FIELD_HI if hov else FIELD, c, EDGE)
            return f

        def toggle_colors(var, off):
            def f(p):
                c = color_at(p + off, True)
                return (c, "#000000", c) if var.get() else (FIELD, MUTED, EDGE)
            return f

        def seg_colors(var, value, off):
            def f(p):
                if var.get() == value:
                    c = color_at(p + off, True)
                    return (c, "#000000", c)
                return (FIELD, MUTED, FIELD)
            return f

        def toggle(var):
            return lambda e: var.set(not var.get())

        def segs(x, y, var, options, off):
            """A row of choices; the selected one lights up. Returns where the row ends."""
            for label, value in options:
                w = tw(label, "small") + 16
                chip(("seg", id(var), value), x, y, w, 22, label, "small", seg_colors(var, value, off),
                     lambda e, v=value: var.set(v))
                x += w + 2
            return x - 2

        def entry(name, x, y, w, h):
            if dry:
                return
            e = self.ent[name]
            item = self.ent_item.get(name)
            if item is None:
                self.ent_item[name] = cv.create_window(P(x), P(y), window=e, anchor="nw", width=P(w), height=P(h),
                                                       tags="win", state="normal")
            else:
                cv.coords(item, P(x), P(y))
                cv.itemconfigure(item, width=P(w), height=P(h), state="normal")

        y = float(self.BORDER)

        def section(label, until=None):
            nonlocal y
            y += 10
            c = y + 7
            text(L, c, label, "small", DIM)
            if not dry:
                cv.create_line(P(L + tw(label, "small") + 8), P(c), P(R if until is None else until), P(c), fill=EDGE,
                               tags="ui")
            y += 18

        def clip(txt, key, width):
            if tw(txt, key) <= width:
                return txt
            while len(txt) > 1 and tw(txt + "…", key) > width:
                txt = txt[:-1]
            return txt + "…"

        def later_row(kind, cx):
            """LATER: wait before starting. Shared by the AUTO menu (START) and the MACRO menu (PLAY)."""
            nonlocal y
            text(L, y + 14, "LATER", "small", MUTED)
            if kind == "auto" and self.run_hold():
                hint_ = "not used in HOLD mode"
                text(cx, y + 14, hint_, "small", DIM)
                fit(cx + tw(hint_, "small"))
            else:
                ow = max(tw("ON", "small"), tw("OFF", "small")) + 16
                chip(("tog", "later_on"), cx, y + 3, ow, 22, "ON" if V["later_on"].get() else "OFF", "small",
                     toggle_colors(V["later_on"], 1.4), toggle(V["later_on"]))
                x = segs(cx + ow + 6, y + 3, V["later_mode"], [("IN", "in"), ("AT", "at")], 1.4)
                if V["later_mode"].get() == "at":
                    entry("lat", x + 8, y + 3, 58, 22)
                    x += 8 + 58
                else:
                    entry("lin", x + 8, y + 3, 44, 22)
                    uw2 = max(tw(u, "small") for u in UNIT_ORDER) + 16

                    def lunit_colors(p):
                        hov = FIELD_HI if self.hover == ("btn", "lunit") else FIELD
                        return (hov, color_at(p + 1.4, True) if V["later_on"].get() else DIM, EDGE)
                    chip(("btn", "lunit"), x + 8 + 44 + 4, y + 3, uw2, 22, V["later_unit"].get(), "small", lunit_colors,
                         lambda e: self.cycle_later_unit())
                    x += 8 + 44 + 4 + uw2
                fit(x)
            y += 28

        def statrow(items):
            """A row of small stat boxes: (value, label, colour offset)."""
            nonlocal y
            n = len(items)
            bw = (R - L - 6 * (n - 1)) / n
            BH = 46
            vals = []
            for i, (value, label, off) in enumerate(items):
                x0 = L + i * (bw + 6)
                rect(x0, y, x0 + bw, y + BH, FIELD, EDGE)
                vals.append((text(x0 + bw / 2, y + 19, value, "btn", TEXT, "center"), off))
                text(x0 + bw / 2, y + 36, label, "small", DIM, "center")
            fit(L + n * 62 + 6 * (n - 1))
            if not dry:
                def recolor(p):
                    for it, off in vals:
                        cv.itemconfigure(it, fill=color_at(p + off, True))
                recolor(self.phase)
                self.anim.append(recolor)
            y += BH

        def tools_body():
            nonlocal y
            S, T = self.stats, self.stats.totals
            td = S.today()
            section("TOOLS")
            tw2, TH = (R - L - 6) / 2, 56
            for i, (key, title, sub_, off, fn) in enumerate((
                    ("tester", "CPS TESTER", "test your click speed", 0.0, self.open_tester),
                    ("stats", "STATS", f"{td['clicks']:,} clicks today", 0.5, self.open_stats),
                    ("snips", "SNIPPETS", f"{len(self.snips)} saved", 1.0, self.open_snippets),
                    ("profs", "PROFILES", f"{len(self.profiles)} saved", 1.5, self.open_profiles))):
                x0, y0 = L + (i % 2) * (tw2 + 6), y + (i // 2) * (TH + 6)
                if not dry:
                    r = rect(x0, y0, x0 + tw2, y0 + TH, FIELD, EDGE)
                    ttl = text(x0 + 12, y0 + 20, title, "btn", MUTED)
                    text(x0 + 12, y0 + 40, sub_, "small", DIM)
                    hit(x0, y0, tw2, TH, ("tile", key), lambda e, fn=fn: fn())

                    def tile_anim(p, r=r, ttl=ttl, key=key, off=off):
                        hov = self.hover == ("tile", key)
                        c = color_at(p + off, True)
                        cv.itemconfigure(r, fill=FIELD_HI if hov else FIELD, outline=c if hov else EDGE)
                        cv.itemconfigure(ttl, fill=c)
                    tile_anim(self.phase)
                    self.anim.append(tile_anim)
            fit(L + 2 * (tw("SNIPPETS", "btn") + 40) + 6)
            y += 2 * TH + 6
            section("TODAY")
            statrow([(f"{td['clicks']:,}", "CLICKS", 0.0), (f"{td['runs']:,}", "RUNS", 0.6),
                     (fmt_span(td["seconds"]), "TIME CLICKING", 1.2)])
            section("ALL TIME")
            statrow([(f"{T['clicks']:,}", "CLICKS", 1.8), (f"{T['runs']:,}", "RUNS", 2.4),
                     (f"{T['best_avg']:.1f}" if T["best_avg"] > 0 else "-", "BEST AVG CPS", 3.0)])
            section("CPS TESTER BESTS")
            statrow([(f"{S.bests[m]:.1f}" if S.bests.get(m, 0) > 0 else "-", self.tester_mode_label(m), 3.6 + i * 0.3)
                     for i, m in enumerate(TESTER_MODES)])
            y += 10
            if not dry:
                cv.create_text(P(L), P(y), anchor="nw", width=P(R - L), font=F["body"], tags="ui", fill=DIM,
                               text="Your hotkey still starts and stops the clicker from here, so you can test "
                                    "OverClock in the CPS tester.")
            y += 30

        def macro_body():
            nonlocal y
            m, rec, ply = self.macro, self.recorder is not None, self.player is not None
            RED = "#ff1744"
            play_wait = bool(self.pending and self.pending["kind"] == "play")
            section("MACRO")
            half = (R - L - 6) / 2
            TH = 60
            rk, pk = key_label(self.hotkey_rec[1]), key_label(self.hotkey_play[1])

            def rec_colors(p):
                hov = self.hover == ("btn", "rec")
                if rec:
                    return (lighten(RED, 0.3) if hov else RED, "#000000", RED)
                return (FIELD_HI if hov else FIELD, RED, RED)

            def play_colors(p):
                c = RED if ply else color_at(p + 0.3, True)
                return (lighten(c, 0.3) if self.hover == ("btn", "play") else c, "#000000", c)

            chip(("btn", "rec"), L, y, half, TH, f"{'STOP' if rec else 'RECORD'}  ·  {rk}", "btn", rec_colors,
                 lambda e: self.on_hotkey("rec"))
            chip(("btn", "play"), L + half + 6, y, half, TH, f"{'STOP' if ply else 'CANCEL' if play_wait else 'PLAY'}  ·  {pk}", "btn",
                 play_colors, lambda e: self.on_hotkey("play"))
            fit(L + 2 * (tw("RECORD  ·  F10", "btn") + 24) + 6)
            y += TH + 6

            # the macro card: name, size, and whether it is saved. Click it to rename.
            CH = 48
            rect(L, y, R, y + CH, FIELD, EDGE)
            hit(L, y, R - L, CH, ("btn", "mname"), lambda e: self.rename_current())

            def clip(txt, key, width):
                if tw(txt, key) <= width:
                    return txt
                while len(txt) > 1 and tw(txt + "…", key) > width:
                    txt = txt[:-1]
                return txt + "…"

            unsaved = m.dirty and bool(m.steps) and not rec
            if rec:
                name, sub_, col = "Recording...", f"{len(self.recorder.events):,} steps", RED
            else:
                name, col = m.name, TEXT
                sub_ = (f"{len(m.steps):,} steps  ·  {fmt_len(m.duration())}" if m.steps
                        else "Empty  ·  press RECORD to make one")
            text(L + 10, y + 16, clip(name, "btn", R - L - 20 - (tw("UNSAVED", "small") + 10 if unsaved else 0)),
                 "btn", col)
            info = text(L + 10, y + 35, sub_, "small", MUTED)
            if not dry:
                self.ids["minfo"] = info
            if unsaved:
                text(R - 10, y + 16, "UNSAVED", "small", "#ff2d95", "e")
            y += CH + 6

            cw = (R - L - 12) / 3
            for i, (label, fn) in enumerate((("EDIT", self.open_editor), ("SAVE", self.save_macro),
                                             ("LIBRARY", self.open_library))):
                chip(("btn", "m" + label), L + i * (cw + 6), y, cw, 26, label, "small",
                     btn_colors(("btn", "m" + label), 0.6 + i * 0.5), lambda e, fn=fn: fn())
            fit(L + 3 * (tw("LIBRARY", "small") + 20) + 12)
            y += 26

            section("PLAYBACK")
            cx = L + max(tw(t, "small") for t in ("SPEED", "REPEAT", "PAUSE", "CAPTURE", "LATER", "SAFETY")) + 10
            text(L, y + 14, "SPEED", "small", MUTED)
            entry("mspd", cx, y + 3, 52, 22)
            text(cx + 56, y + 14, "x", "small", MUTED)
            sx0, sx1 = cx + 56 + tw("x", "small") + 12, R - 8
            fit(sx0 + 70 + 8)
            if not dry:
                sy = y + 14
                self.mslider_span = (P(sx0), P(sx1))
                xk = sx0 + self.mspeed_frac() * (sx1 - sx0)
                cv.create_line(P(sx0), P(sy), P(sx1), P(sy), width=max(1, P(3)), fill=FIELD_HI, capstyle="round",
                               tags="ui")
                pieces, xs, i = [], sx0, 0
                while xs < xk:
                    xe = min(xs + 10, xk)
                    pieces.append((cv.create_line(P(xs), P(sy), P(xe), P(sy), width=max(1, P(3)), fill=BG,
                                                  tags="ui"), i))
                    xs, i = xe, i + 1
                thumb = cv.create_oval(P(xk - 6), P(sy - 6), P(xk + 6), P(sy + 6), fill=BG, outline=EDGE, width=2,
                                       tags="ui")
                hit(sx0 - 8, y, sx1 - sx0 + 16, 28, "mslider", self.mslider_set, self.mslider_set)

                def mslide(p):
                    for it, k in pieces:
                        cv.itemconfigure(it, fill=color_at(p + k * 0.07))
                    cv.itemconfigure(thumb, outline=color_at(p, True))
                mslide(self.phase)
                self.anim.append(mslide)
            y += 28
            text(L, y + 14, "REPEAT", "small", MUTED)
            x = segs(cx, y + 3, V["m_rep"], [("ONCE", "once"), ("COUNT", "count"), ("FOREVER", "forever")], 1.2)
            entry("mn", x + 8, y + 3, 56, 22)
            fit(x + 8 + 56)
            y += 28
            text(L, y + 14, "PAUSE", "small", MUTED)
            entry("mgap", cx, y + 3, 52, 22)
            text(cx + 52 + 8, y + 14, "sec between runs", "small", MUTED)
            fit(cx + 52 + 8 + tw("sec between runs", "small"))
            y += 28
            text(L, y + 14, "CAPTURE", "small", MUTED)
            x = cx
            for label, key, off in (("MOVES", "m_moves", 2.0), ("KEYS", "m_keys", 2.5), ("SCROLL", "m_wheel", 3.0)):
                bw = tw(label, "small") + 16
                chip(("tog", key), x, y + 3, bw, 22, label, "small", toggle_colors(V[key], off), toggle(V[key]))
                x += bw + 4
            fit(x - 4)
            y += 28
            later_row("play", cx)
            text(L, y + 14, "SAFETY", "small", MUTED)
            bw = tw("CORNER", "small") + 16
            chip(("tog", "fs_corner"), cx, y + 3, bw, 22, "CORNER", "small", toggle_colors(V["fs_corner"], 2.4),
                 toggle(V["fs_corner"]))
            hint = "top-right corner quits"
            text(cx + bw + 8, y + 14, hint, "small", DIM)
            fit(cx + bw + 8 + tw(hint, "small"))
            y += 28

            by = self.BODY_END - 26
            chip(("btn", "hk_rec"), L, by, half, 26, "REC KEY", "small", btn_colors(("btn", "hk_rec"), 1.5),
                 lambda e: self.set_hotkey("rec"))
            chip(("btn", "hk_play"), L + half + 6, by, half, 26, "PLAY KEY", "small",
                 btn_colors(("btn", "hk_play"), 2.0), lambda e: self.set_hotkey("play"))
            fit(L + 2 * (tw("PLAY KEY", "small") + 24) + 6)
            y = max(y, by + 26)

        # ---- header: wordmark on the left, status and the help button on the right
        y += 10
        cy = y + 15
        x, letters = L + 1, []
        for ch in "OverClock":
            letters.append(text(x, cy, ch, "title", "#ffffff"))
            x += tw(ch, "title") + 2
        if self.recorder:
            dot = "#ff1744"
        elif self.player or self.worker or self.typer:
            dot = "#ff2d95"
        elif self.pending:
            dot = "#9632ff"
        else:
            dot = "#39ff14"
        tabs = (("AUTO", "auto", 3.3), ("MACRO", "macro", 3.7), ("TOOLS", "tools", 4.1))
        tab_w = [tw(lbl, "small") + 14 for lbl, _k, _o in tabs]

        def tab_colors(name, off):
            def f(p):
                if view == name:
                    c = color_at(p + off, True)
                    return (c, "#000000", c)
                return (FIELD_HI if self.hover == ("tab", name) else FIELD, MUTED, EDGE)
            return f

        fit(x + 8 + sum(tab_w) + 4 + 6 + 9 + 6 + 26)
        chip(("btn", "help"), R - 26, cy - 12, 26, 24, "?", "btn", btn_colors(("btn", "help"), 2.2),
             lambda e: self.open_help())
        dx = R - 26 - 6 - 9                              # status dot: green ready, pink busy, red recording
        if not dry:
            self.ids["dot"] = cv.create_oval(P(dx), P(cy - 4.5), P(dx + 9), P(cy + 4.5), fill=dot, outline="", tags="ui")
        tx_ = dx - 6 - sum(tab_w) - 4
        for (lbl, key, off), wd in zip(tabs, tab_w):
            chip(("tab", key), tx_, cy - 11, wd, 22, lbl, "small", tab_colors(key, off),
                 lambda e, k=key: self.set_view(k))
            tx_ += wd + 2
        if not dry:
            def word(p):
                for i, it in enumerate(letters):
                    cv.itemconfigure(it, fill=color_at(p + i * 0.4, True))
            word(self.phase)
            self.anim.append(word)
        y += 30

        if view == "macro":
            macro_body()
        elif view == "tools":
            tools_body()
        else:
            # ---- speed. The profile chips sit on the section line, on the right.
            pl, pmod = self.profile_label()
            AW = 20
            pn_w = min(max(tw("PROFILES", "small"), tw(pl, "small")), 112) + 16
            gx_ = R - (AW + 2 + pn_w + 2 + AW)
            section("SPEED", until=gx_ - 6)
            ytop = y - 21
            chip(("btn", "pprev"), gx_, ytop, AW, 20, "<", "small", btn_colors(("btn", "pprev"), 0.2),
                 lambda e: self.cycle_profile(-1))
            chip(("btn", "profile"), gx_ + AW + 2, ytop, pn_w, 20, clip(pl, "small", pn_w - 12), "small",
                 btn_colors(("btn", "profile"), 0.8), lambda e: self.open_profiles())
            chip(("btn", "pnext"), gx_ + AW + 2 + pn_w + 2, ytop, AW, 20, ">", "small",
                 btn_colors(("btn", "pnext"), 1.4), lambda e: self.cycle_profile(1))
            fit(L + tw("SPEED", "small") + 14 + AW + 2 + tw("PROFILES", "small") + 16 + 2 + AW)
            EW, EH = 112, 46
            every = V["every_on"].get()
            entry("ev" if every else "cps", L, y, EW, EH)
            mw = tw("MAX", "small") + 20
            ew_ = tw("EVERY", "small") + 20
            uw = max(tw(u, "small") for u in UNIT_ORDER) + 16

            def every_colors(p):
                hov = FIELD_HI if self.hover == ("btn", "every_unit") else FIELD
                return (hov, color_at(p + 0.4, True), EDGE)
            if every:       # EVERY: the box is a time, and its unit sits where the "CPS" label is
                chip(("btn", "every_unit"), L + EW + 8, y + EH - 22, uw, 22, V["every_unit"].get(), "small",
                     every_colors, lambda e: self.cycle_every_unit())
            else:
                text(L + EW + 8, y + EH - 6, "CPS", "small", MUTED, "sw")
            chip(("tog", "max"), L + EW + 8, y, mw, 22, "MAX", "small", toggle_colors(V["max"], 0.5), toggle(V["max"]))
            chip(("tog", "every_on"), L + EW + 8 + mw + 4, y, ew_, 22, "EVERY", "small",
                 toggle_colors(V["every_on"], 0.7), toggle(V["every_on"]))
            # MAX and EVERY sit right beside the speed box. STOP AFTER is on the right: a switch, a number box, and
            # the unit (click to cycle)
            tmw = tw("STOP AFTER", "small") + 16
            gx = R - (tmw + 4 + 44 + 4 + uw)
            fit(L + EW + 8 + uw + 8 + tmw + 4 + 44 + 4 + uw)
            fit(L + EW + 8 + mw + 4 + ew_)

            def unit_colors(p):
                hov = FIELD_HI if self.hover == ("btn", "unit") else FIELD
                return (hov, color_at(p + 0.9, True) if V["limit_on"].get() else DIM, EDGE)
            chip(("tog", "limit_on"), gx, y + 24, tmw, 22, "STOP AFTER", "small", toggle_colors(V["limit_on"], 0.9),
                 toggle(V["limit_on"]))
            entry("lim", gx + tmw + 4, y + 24, 44, 22)
            chip(("btn", "unit"), R - uw, y + 24, uw, 22, V["limit_unit"].get(), "small", unit_colors,
                 lambda e: self.cycle_unit())
            y += EH + 4

            sy = y + 11                                  # the slider
            sx0, sx1 = L + 8, R - 8
            enabled = not V["max"].get() and not V["every_on"].get()
            if not dry:
                self.slider_span = (P(sx0), P(sx1))
                xk = sx0 + self.slider_frac() * (sx1 - sx0)
                cv.create_line(P(sx0), P(sy), P(sx1), P(sy), width=max(1, P(3)), fill=FIELD_HI, capstyle="round",
                               tags="ui")
                pieces, xs, i = [], sx0, 0
                while enabled and xs < xk:
                    xe = min(xs + 10, xk)
                    pieces.append((cv.create_line(P(xs), P(sy), P(xe), P(sy), width=max(1, P(3)), fill=BG, tags="ui"), i))
                    xs, i = xe, i + 1
                thumb = cv.create_oval(P(xk - 6), P(sy - 6), P(xk + 6), P(sy + 6), fill=BG, outline=EDGE, width=2,
                                       tags="ui")
                hit(L, y, R - L, 22, "slider", self.slider_set, self.slider_set)

                def slide(p):
                    for it, k in pieces:
                        cv.itemconfigure(it, fill=color_at(p + k * 0.07))
                    cv.itemconfigure(thumb, outline=color_at(p, True) if enabled else EDGE)
                slide(self.phase)
                self.anim.append(slide)
            y += 22 + 4

            jw = tw("JITTER", "small") + 20              # jitter
            chip(("tog", "jit"), L, y, jw, 24, "JITTER", "small", toggle_colors(V["jit"], 1.0), toggle(V["jit"]))
            x = L + jw + 8
            text(x, y + 12, "±", "small", MUTED)
            x += tw("±", "small") + 2
            entry("jit", x, y + 1, 40, 22)
            x += 42
            text(x, y + 12, "%", "small", MUTED)
            fit(x + tw("%", "small"))
            y += 24 + 4

            mx = V["max"].get()                          # the one-line hint
            hint = ("MAX = no limit; it can lag your PC. Hotkey stops." if mx else
                    f"One click every {V['every_val'].get() or '?'} {V['every_unit'].get().lower()}, "
                    f"the first right away." if V["every_on"].get() else
                    "Games cap counted clicks, so faster isn't always better.")
            if not dry:
                cv.create_text(P(L), P(y), anchor="nw", width=P(R - L), font=F["body"], tags="ui",
                               fill="#ff2d95" if mx else DIM,
                               text=hint)
            y += 18

            # ---- click
            section("CLICK")
            cx = L + max(tw(t, "small") for t in ("BUTTON", "REPEAT", "TARGET", "MODE", "LATER", "SAFETY")) + 10
            text(L, y + 14, "BUTTON", "small", MUTED)
            x = segs(cx, y + 3, V["button"], [("LEFT", "Left"), ("MID", "Middle"), ("RIGHT", "Right")], 0.6)
            x = segs(x + 8, y + 3, V["ctype"], [("1X", "Single"), ("2X", "Double")], 0.6)
            fit(x)
            y += 28
            text(L, y + 14, "REPEAT", "small", MUTED)
            x = segs(cx, y + 3, V["repeat_mode"], [("FOREVER", "until"), ("COUNT", "times")], 1.2)
            entry("rep", x + 8, y + 3, 60, 22)
            fit(x + 68)
            y += 28
            text(L, y + 14, "TARGET", "small", MUTED)
            x = segs(cx, y + 3, V["pos_mode"], [("CURSOR", "current"), ("FIXED", "pick")], 1.8)
            pw = tw("PICK", "small") + 16
            chip(("btn", "pick"), x + 6, y + 3, pw, 22, "PICK", "small", btn_colors(("btn", "pick"), 1.8),
                 lambda e: self.pick_location())
            x += 6 + pw + 8
            text(x, y + 14, "X", "small", MUTED)
            x += tw("X", "small") + 2
            entry("x", x, y + 3, 46, 22)
            x += 46 + 6
            text(x, y + 14, "Y", "small", MUTED)
            x += tw("Y", "small") + 2
            entry("y", x, y + 3, 46, 22)
            fit(x + 46)
            y += 28
            text(L, y + 14, "MODE", "small", MUTED)
            x = segs(cx, y + 3, V["run_mode"], [("TOGGLE", "toggle"), ("HOLD", "hold")], 2.0)
            if self.run_hold():
                hw = max(tw(t, "small") for t in ("BY MIDDLE", "BY SIDE 1", "BY " + key_label(self.hotkey[1]))) + 16

                def hold_colors(p):
                    if self.hold_conflict():
                        return ("#ff1744", "#000000", "#ff1744")
                    return btn_colors(("btn", "holdsrc"), 2.0)(p)
                chip(("btn", "holdsrc"), x + 8, y + 3, hw, 22, "BY " + self.hold_label(), "small", hold_colors,
                     lambda e: self.cycle_hold_src())
                x += 8 + hw
            else:
                hint_ = "your key starts / stops"
                text(x + 8, y + 14, hint_, "small", DIM)
                x += 8 + tw(hint_, "small")
            fit(x)
            y += 28
            later_row("auto", cx)
            text(L, y + 14, "SAFETY", "small", MUTED)
            x = cx
            for label, key, off in (("CORNER", "fs_corner", 2.4), ("APP LOCK", "fs_lock", 3.0),
                                    ("AUTO-CLOSE", "fs_close", 3.6)):
                bw = tw(label, "small") + 16
                chip(("tog", key), x, y + 3, bw, 22, label, "small", toggle_colors(V[key], off), toggle(V[key]))
                x += bw + 4
            fit(x - 4)
            y += 28

            # ---- start / stop, with the hotkey button beside it
            y += 18
            hk = key_label(self.hotkey[1])
            if self.worker:
                word_ = f"STOP  ·  {hk}"
            elif self.pending:
                word_ = f"CANCEL  ·  {hk}"
            elif self.run_hold():
                word_ = f"HOLD  ·  {self.hold_label()}"
            else:
                word_ = f"START  ·  {hk}"
            hkw = tw("HOTKEY", "small") + 24
            chip(("btn", "main"), L, y, R - L - hkw - 6, 38, word_, "btn",
                 btn_colors(("btn", "main"), 0.3, True, True), lambda e: self.toggle_run())
            chip(("btn", "hotkey"), R - hkw, y, hkw, 38, "HOTKEY", "small", btn_colors(("btn", "hotkey"), 1.5),
                 lambda e: self.set_hotkey("auto"))
            fit(L + tw("CANCEL  ·  MIDDLE", "btn") + 24 + 6 + hkw)
            y += 38

        y = max(y, self.BODY_END)

        # ---- footer (the right end leaves room for the resize grip)
        y += 8
        ver = self.version_label(view)
        room = (R - L) - tw(ver, "small") - 24
        self._foot_room = None if dry else room
        self.ids["stats"] = text(L, y + 7, self.foot_fit(self.stats_text, room), "small", MUTED)
        vid = text(R - 16, y + 7, ver, "small", MUTED, "e")
        fit(L + tw("Drag the corner to resize", "small") + 14 + tw(ver, "small") + 16)
        if not dry:
            def recolor_ver(p, it=vid):
                cv.itemconfigure(it, fill=color_at(p + 1.2, True))
            recolor_ver(self.phase)
            self.anim.append(recolor_ver)
        y += 14 + 10 + self.BORDER

        if dry:
            self.DW, self.DH = max(need[0], 300.0), y
            return

        # ---- animated border: colours flow around the loop
        t, N, k = max(1, P(self.BORDER)), self.GLOW_N, len(PALETTE) / 4.0
        edges = []
        for i in range(N):
            a, b, c, d = i * W / N, (i + 1) * W / N + 1, i * H / N, (i + 1) * H / N + 1
            for box, spot in (((a, 0, b, t), i / N), ((W - t, c, W, d), 1 + i / N),
                              ((a, H - t, b, H), 2 + (N - 1 - i) / N), ((0, c, t, d), 3 + (N - 1 - i) / N)):
                edges.append((cv.create_rectangle(*box, width=0, fill=BG, tags="ui"), spot * k))

        def glow(p):
            for it, off in edges:
                cv.itemconfigure(it, fill=color_at(p + off))
        glow(self.phase)
        self.anim.append(glow)

        # ---- resize grip, bottom-right
        g = max(P(14), 10)
        gx, gy = W - t - g, H - t - g
        ticks = [cv.create_line(gx + g - 1 - d, gy + g - 1, gx + g - 1, gy + g - 1 - d, width=max(1, P(1)),
                                fill=DIM, tags="ui") for d in (g / 4.0, g / 2.0, g * 0.75)]
        self.hits.append({"box": (int(gx), int(gy), int(W), int(H)), "key": "grip", "press": self.grip_press,
                          "drag": self.grip_drag, "release": self.grip_release, "cursor": self.grip_cursor})

        def grip(p):
            col = color_at(p, True) if self.hover == "grip" else DIM
            for it in ticks:
                cv.itemconfigure(it, fill=col)
        self.anim.append(grip)
        self._last_paint = time.perf_counter()

    # ---- animation and mouse handling for the canvas
    def animate(self, p, force=False):
        if not force and time.perf_counter() - self._last_cfg < 0.15:  # don't compete with a resize drag
            return
        for fn in self.anim:
            fn(p)
        try:
            e = self.root.focus_get()
        except Exception:  # Tk can raise KeyError for some internal widgets
            e = None
        if isinstance(e, tk.Entry):
            e.configure(highlightcolor=color_at(p, True))

    def hit_at(self, x, y):
        for h in reversed(self.hits):
            x0, y0, x1, y1 = h["box"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return h
        return None

    def set_hover(self, key, cursor):
        if key != self.hover:
            self.hover = key
            self.cv.configure(cursor=cursor)
            self.animate(self.phase, True)

    def on_motion(self, e):
        h = self.hit_at(e.x, e.y)
        self.set_hover(h["key"] if h else None, h["cursor"] if h else "")

    def on_press(self, e):
        self.cv.focus_set()  # takes the cursor out of any text box
        h = self._grab = self.hit_at(e.x, e.y)
        if not (h and h["press"]):
            return
        if h["key"] == "grip":
            now = time.perf_counter()
            if now - self._grip_t < 0.4:  # double-click the grip: back to 100%
                self._grip_t = 0.0
                self._grab = None
                self.reset_size()
                return
            self._grip_t = now
        h["press"](e)

    def on_drag(self, e):
        if self._grab and self._grab["drag"]:
            self._grab["drag"](e)

    def on_release(self, e):
        h, self._grab = self._grab, None
        if h and h["release"]:
            h["release"](e)

    def on_max_change(self, *_):
        self.ent["cps"].configure(state="disabled" if self.v["max"].get() else "normal")
        if self.v["max"].get() and self.v["every_on"].get():
            self.v["every_on"].set(False)       # MAX and EVERY can't both be on

    def on_every_change(self, *_):
        if self.v["every_on"].get() and self.v["max"].get():
            self.v["max"].set(False)

    def cycle_every_unit(self):
        u = self.v["every_unit"].get()
        i = UNIT_ORDER.index(u) if u in UNIT_ORDER else -1
        self.v["every_unit"].set(UNIT_ORDER[(i + 1) % len(UNIT_ORDER)])

    def on_mrep_change(self, *_):
        self.ent["mn"].configure(state="normal" if self.v["m_rep"].get() == "count" else "disabled")

    def on_limit_change(self, *_):
        self.ent["lim"].configure(state="normal" if self.v["limit_on"].get() else "disabled")

    def cycle_unit(self):
        u = self.v["limit_unit"].get()
        i = UNIT_ORDER.index(u) if u in UNIT_ORDER else -1
        self.v["limit_unit"].set(UNIT_ORDER[(i + 1) % len(UNIT_ORDER)])

    def set_stats(self, txt):
        self.stats_text = txt
        if self.ids.get("stats"):
            self.cv.itemconfigure(self.ids["stats"], text=self.foot_fit(txt))

    # ---- the window scales with its size, like a mini player: drag the grip or any edge
    def set_zoom(self, z):
        self.zoom = z
        self.scale = self.dpi * z
        self.build_fonts(self.fonts, z)
        self.nat = (int(round(self.bw1 * z)), int(round(self.bh1 * z)))

    def rescale(self, z):
        """Scale the whole UI to zoom z. The canvas is simply redrawn at the new scale."""
        self.set_zoom(z)
        self.update_limits()
        self.paint()

    def zmax(self):
        z = ZOOM_MAX
        try:
            sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
            if sw > 0 and sh > 0 and self.bw1 and self.bh1:
                z = min(z, (sh - 90) / self.bh1, (sw - 20) / self.bw1)  # keep it on screen
        except Exception:
            pass
        return max(z, ZOOM_MIN)

    def clamp_zoom(self, z):
        return min(max(z, ZOOM_MIN), self.zmax())

    def update_limits(self):
        try:
            sw = user32.GetSystemMetrics(0) or 10 ** 6
            self.root.minsize(int(self.bw1 * ZOOM_MIN), int(self.bh1 * ZOOM_MIN))
            self.root.maxsize(min(int(self.bw1 * self.zmax() * 1.5), sw), int(self.bh1 * self.zmax()))
        except Exception:
            pass

    def on_configure(self, e):
        if e.width < 60 or e.height < 60:  # minimised
            return
        size = (e.width, e.height)
        if size == self._last_size:
            return
        self._last_size = size
        self._last_cfg = time.perf_counter()
        if self._last_cfg - self._last_paint >= 0.012:  # draw right away so the content keeps up with the frame
            self.fit_paint()
        elif self._cfg_job is None:
            self._cfg_job = self.root.after(12, self.fit_paint)
        self.settle_soon()

    def fit_paint(self):
        """Match the zoom to the window size and draw the frame."""
        self._cfg_job = None
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if self.root.state() == "normal":
            z = self.clamp_zoom(min(w / self.bw1, h / self.bh1))
            if abs(z - self.zoom) / self.zoom > 0.002:
                self.set_zoom(z)
                self.update_limits()
                self.queue_save()
        self.paint()
        self.cv.update_idletasks()  # show it now, not at the next idle moment

    def settle_soon(self):
        if self._settle_job:
            self.root.after_cancel(self._settle_job)
        self._settle_job = self.root.after(220, self.settle)

    def settle(self):
        """Once you let go, snap the window to the UI's proportions (the height; extra width just stretches)."""
        self._settle_job = None
        if self._gp is not None or self.root.state() != "normal":
            return
        if (user32.GetAsyncKeyState(0x01) | user32.GetAsyncKeyState(0x02)) & 0x8000:  # still dragging an edge
            self.settle_soon()
            return
        if self._cfg_job is not None:
            self.settle_soon()
            return
        w, h = self.root.winfo_width(), self.root.winfo_height()
        nw, nh = self.nat
        new_w = max(w, nw)
        if abs(h - nh) > 2 or new_w != w:
            self.root.geometry(f"{new_w}x{nh}")  # the resulting resize event redraws at the final size
        self.queue_save()

    def grip_press(self, e):
        self._gp = (e.x_root, e.y_root, self.root.winfo_width(), self.root.winfo_height(), self.zoom)

    def grip_drag(self, e):
        if self._gp is None:
            return
        x0, y0, w0, h0, z0 = self._gp
        rw, rh = (w0 + e.x_root - x0) / w0, (h0 + e.y_root - y0) / h0
        r = rw if abs(rw - 1) >= abs(rh - 1) else rh  # follow whichever way you're dragging most
        z = self.clamp_zoom(z0 * r)
        r = z / z0
        self.root.geometry(f"{int(w0 * r)}x{int(h0 * r)}")

    def grip_release(self, _e):
        self._gp = None
        self.settle_soon()

    def reset_size(self):
        """Double-click the grip: back to 100%."""
        self._gp = None
        self.root.geometry(f"{int(round(self.bw1))}x{int(round(self.bh1))}")

    def style_titlebar(self, win):
        """Dark title bar that matches the UI (Windows 10/11; quietly ignored where unsupported)."""
        try:
            win.update_idletasks()
            get_parent = user32.GetParent
            get_parent.restype, get_parent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
            hwnd = get_parent(win.winfo_id())
            set_attr = ctypes.windll.dwmapi.DwmSetWindowAttribute
            set_attr.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
            # dark mode (20, or 19 on older Windows 10), border colour, caption colour, caption text colour
            for attr, val in ((20, 1), (19, 1), (34, 0x000C0707), (35, 0x000C0707), (36, 0x00FAF2F2)):
                v = ctypes.c_int(val)
                set_attr(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
        except Exception:
            pass

    # ---- icon: a neon ring on black
    def make_icon(self):
        try:
            size = 64
            ring = [color_at(i / size * len(PALETTE)) for i in range(size)]
            rows = []
            for y in range(size):
                row = []
                for x in range(size):
                    dx, dy = x - 31.5, y - 31.5
                    d = math.hypot(dx, dy)
                    if 17 <= d <= 28:
                        row.append(ring[int((math.atan2(dy, dx) + math.pi) / (2 * math.pi) * size) % size])
                    else:
                        row.append(BG)
                rows.append("{" + " ".join(row) + "}")
            img = tk.PhotoImage(width=size, height=size)
            img.put(" ".join(rows))
            self.root.iconphoto(True, img)
            self._icon = img  # keep a reference
        except Exception:
            pass

    # ---- animation
    def tick(self):
        self.phase = (self.phase + 0.0145) % len(PALETTE)
        if self.root.state() != "iconic":  # don't animate while minimised
            for lst in (self.main_tickers, self.aux_tickers):
                for fn in list(lst):
                    try:
                        fn(self.phase)
                    except tk.TclError:  # widget was destroyed
                        if fn in lst:
                            lst.remove(fn)
        self.root.after(40, self.tick)

    # ---- small builders
    def label(self, parent, text, **kw):
        opts = dict(text=text, font=self.f_small, bg=BG, fg=MUTED)
        opts.update(kw)
        return tk.Label(parent, **opts)

    def entry(self, parent, var, width, vcmd, font=None):
        e = tk.Entry(parent, textvariable=var, width=width, justify="center", font=font or self.f_body,
                     bg=FIELD, fg=TEXT, disabledbackground=FIELD, disabledforeground=MUTED,
                     insertbackground=TEXT, relief="flat", highlightthickness=1,
                     highlightbackground=EDGE, highlightcolor="#ffffff",
                     validate="key", validatecommand=vcmd)
        self.cf(e, bd=3)
        self.tickers.append(lambda p, e=e: e.configure(highlightcolor=color_at(p, True)))
        return e

    # ---- reading settings from the UI
    def num(self, key, default=0.0):
        try:
            return float(self.v[key].get())
        except ValueError:
            return default

    def read_config(self):
        V = self.v
        return {
            "cps": None if V["max"].get() else min(max(self.num("cps", 10), 0.1), 100000),
            "jitter": min(max(self.num("jit_pct"), 0), 90) / 100 if V["jit"].get() else 0,
            "button": V["button"].get(),
            "double": V["ctype"].get() == "Double",
            "repeat": int(max(self.num("repeat_n", 1), 1)) if V["repeat_mode"].get() == "times" else 0,
            "pos": (int(self.num("x")), int(self.num("y"))) if V["pos_mode"].get() == "pick" else None,
            "limit_s": self.limit_seconds(),
            "interval_s": self.every_seconds(),   # EVERY: one click per this many seconds (0 = off)
            "yield_move": V["fs_corner"].get(),   # FIXED target: pause while you move the mouse, so you can reach the corner
        }

    def every_seconds(self):
        """The EVERY interval in seconds, or 0 when it is off."""
        if not self.v["every_on"].get():
            return 0
        s = min(max(self.num("every_val") * UNIT_SECONDS.get(self.v["every_unit"].get(), 1), 0.0), MAX_LIMIT_S)
        return max(s, 0.00001) if s > 0 else 0

    def limit_seconds(self):
        """STOP AFTER in seconds, or 0 when it is off."""
        if not self.v["limit_on"].get():
            return 0
        return min(self.num("limit_val") * UNIT_SECONDS.get(self.v["limit_unit"].get(), 1), MAX_LIMIT_S)

    # ---- start / stop
    def toggle_run(self):
        if self.worker:
            self.stop()
        elif self.pending:
            self.cancel_pending()
        elif not self.busy():
            self.request_start()

    def say(self, txt):
        """Show a short message in the footer (long ones are cut so they never run into the version number)."""
        self.set_stats(txt if len(txt) <= 44 else txt[:43] + "…")

    def start_guard(self):
        try:
            self.guard = Guard()
            self.guard.start()
            self.sync_corner()
        except Exception as e:  # the app still works without it, but say so
            self.guard = None
            log_error(f"guard failed to start: {type(e).__name__}: {e}")
            self.stats_text = "Safety guard failed to load"

    def sync_corner(self):
        """CORNER on = the corner kill watches all the time, not only while clicking. Not while recording: a recording
        sends nothing, and you may park the mouse anywhere."""
        g = self.guard
        if g is not None:
            g.set_standing(self.v["fs_corner"].get() and not self.recorder)

    def check_failsafe_note(self):
        """If the corner kill closed OverClock last time, say so (it can't, at the moment it happens)."""
        try:
            with open(NOTE_FILE, encoding="utf-8") as fh:
                _kind, ts = fh.read().split()
            os.remove(NOTE_FILE)
            self.stats_text = "Closed by corner fail-safe at " + time.strftime("%H:%M", time.localtime(int(ts)))
        except Exception:
            pass

    def start_checks(self):
        """The refusals before a start (START LATER runs them up front too). Returns the config, or None after
        saying why."""
        V, g = self.v, self.guard
        cfg = self.read_config()
        if V["limit_on"].get() and cfg["limit_s"] <= 0:
            self.say("STOP AFTER needs a time above 0")
            return None
        if V["every_on"].get() and cfg["interval_s"] <= 0:
            self.say("EVERY needs a time above 0")
            return None
        if g is not None and V["fs_corner"].get() and cfg["pos"]:
            try:
                if g.in_zone(*cfg["pos"]):
                    self.say("FIXED spot is in the kill corner")
                    return None
            except Exception:
                pass
        return cfg

    def start(self):
        if self.busy():
            return
        V, g = self.v, self.guard
        cfg = self.start_checks()
        if cfg is None:
            return
        corner, lock, close = V["fs_corner"].get(), V["fs_lock"].get(), V["fs_close"].get()
        watching = g is not None and (corner or lock or close)
        w = ClickWorker(cfg, g if watching else None)
        if watching:
            try:
                g.arm(w.stop_event, corner, lock, close)
            except Exception as e:
                log_error(f"guard arm failed: {type(e).__name__}: {e}")
                self.say("Safety guard error (see error.log)")
                return
        self.guard_handled = not watching   # nothing to report afterwards when every switch is off
        self._closed_seen = len(g.closed) if g is not None else 0
        self.worker = w
        self.stat_prev = (time.perf_counter(), 0)
        w.start()
        self.stat_begin()
        self.refresh_buttons()

    def stop(self):
        self.end_worker()

    def end_worker(self, note=None, tripped=False):
        w, self.worker = self.worker, None
        self.hold_started = False
        if w:
            w.stop_event.set()
            self.stat_end(w)
            if note:
                self.stats_text = note
            elif w.reason == "time":
                self.stats_text = f"TIME UP  ·  {w.count:,} clicks"
            else:
                self.stats_text = f"LAST RUN: {w.count:,} clicks"
        if self.guard is not None and not tripped:  # after a trip it keeps watching for a moment (see Guard.trip)
            self.guard.disarm()
        self.refresh_buttons()

    def refresh_buttons(self):
        self.sync_corner()
        state = ("RECORDING" if self.recorder else "PLAYING" if self.player else "CLICKING" if self.worker
                 else "TYPING" if self.typer else "WAITING" if self.pending else "")
        self.root.title(f"{APP_NAME} - {state}" if state else APP_NAME)
        if self._ready:
            self.paint()

    def update_stats(self):
        if self.recorder:
            r = self.recorder
            if r.full:
                self.stop_recording()
                self.say("Step limit reached  ·  recording stopped")
            else:
                n = len(r.events)
                self.set_stats(self.fit_stats("REC", f"{n:,} steps", fmt_len(time.perf_counter() - self.rec_t0)))
                if self.ids.get("minfo"):
                    self.cv.itemconfigure(self.ids["minfo"], text=f"{n:,} steps")
        elif self.player:
            p = self.player
            tot = 1 if p.repeat == "once" else p.count if p.repeat == "count" else 0
            run = f"run {min(p.loops + 1, tot)}/{tot}" if tot else f"run {p.loops + 1}"
            self.set_stats(self.fit_stats("PLAYING", run, f"step {min(p.index + 1, len(p.steps)):,}/{len(p.steps):,}"))
        elif self.typer:
            t_ = self.typer
            if t_.left() > 0:
                self.set_stats(self.fit_stats(f"TYPING IN {int(math.ceil(t_.left()))}", "click where it goes",
                                              f"{key_label(self.hotkey[1])} cancels"))
            else:
                self.set_stats(self.fit_stats("TYPING", f"{min(t_.index + 1, len(t_.text)):,}/{len(t_.text):,}"))
        elif self.pending:
            self.set_stats(self.fit_stats("WAITING", f"starts in {fmt_dur(self.pending_left())}",
                                          f"{key_label(self.hotkey[1])} cancels"))
        elif self.worker:
            now, count = time.perf_counter(), self.worker.count
            t0, c0 = self.stat_prev
            rate = (count - c0) / max(now - t0, 1e-6)
            self.stat_prev = (now, count)
            self.stat_tick(count, rate)
            left = self.worker.remaining()
            more = "" if left is None else f"  ·  {fmt_dur(left)} left"
            if self.worker.cfg.get("interval_s"):
                parts = [f"{count:,} sent", f"next in {fmt_dur(self.worker.next_in() or 0)}"]
                if left is not None:
                    parts.append(f"{fmt_dur(left)} left")
                self.set_stats(self.fit_stats(*parts))
            else:
                self.set_stats(f"{rate:,.0f} CPS  ·  {count:,} sent{more}")
            if self.view == "tools":
                self.redraw_soon()   # the TODAY / ALL TIME boxes count along
        self.root.after(250, self.update_stats)

    # ---- global hotkey (polled on the UI thread)
    def poll(self):
        pressed = bool(user32.GetAsyncKeyState(self.hotkey[0]) & 0x8000)
        if pressed and not self.prev_hot and not self.typing_into_box(self.hotkey):
            idle = not self.busy()
            self.on_hotkey("auto")
            if idle and self.worker and self.run_hold("KEY"):
                self.hold_started = True     # HOLD mode: it clicks for as long as the key stays down
        elif self.prev_hot and not pressed and self.hold_started:
            self.hold_started = False
            if self.worker:
                self.stop()
        self.prev_hot = pressed
        pressed = bool(user32.GetAsyncKeyState(self.hotkey_rec[0]) & 0x8000)
        if pressed and not self.prev_rec and not self.typing_into_box(self.hotkey_rec):
            self.on_hotkey("rec")
        self.prev_rec = pressed
        pressed = bool(user32.GetAsyncKeyState(self.hotkey_play[0]) & 0x8000)
        if pressed and not self.prev_play and not self.typing_into_box(self.hotkey_play):
            self.on_hotkey("play")
        self.prev_play = pressed
        self.hold_poll()
        self.pending_tick()

        g = self.guard
        if g is not None and g.tripped and not self.guard_handled:  # a fail-safe stopped the run
            self.guard_handled = True
            if self.worker:
                self.end_worker("STOPPED  ·  " + g.tripped, tripped=True)
            else:
                self.say("STOPPED  ·  " + g.tripped)
        elif g is not None and self.guard_handled and not self.worker and len(g.closed) != self._closed_seen:
            self._closed_seen = len(g.closed)   # something else was closed while it was still watching
            if g.closed:
                self.say("STOPPED  ·  closed " + ", ".join(sorted(set(g.closed))))
        if self.worker and not self.worker.is_alive():  # finished its repeat count or time
            self.end_worker()
        if self.player and not self.player.is_alive():  # playback finished
            self.end_playback()
        if self.typer and not self.typer.is_alive():    # a snippet finished typing
            self.end_typing()
        self.root.after(10, self.poll)

    def typing_into_box(self, key=None):
        """True when this hotkey is a key you can type (like -) and you're typing in one of OverClock's own boxes.
        Stopping is never blocked."""
        if self.capturing or self.worker or self.recorder or self.player or self.pending or self.typer:
            return self.capturing
        label = key_label((key or self.hotkey)[1])
        if len(label) != 1 and label != "SPACE":
            return False
        try:
            return isinstance(self.root.focus_get(), tk.Entry)
        except Exception:  # Tk can raise KeyError for some internal widgets
            return False

    def on_hotkey(self, what="auto"):
        """One of the three keys (or its on-screen button). Any of them stops whatever is running (or waiting); when
        idle each one starts its own thing, in the menu it belongs to (F6 works in AUTO and TOOLS)."""
        if self.busy():
            self.stop_anything()
        elif what == "auto" and self.auto_ok():
            self.request_start()
        elif what == "rec" and self.view == "macro":
            self.start_recording()
        elif what == "play" and self.view == "macro":
            self.request_play()

    HOTKEY_INFO = {"auto": ("hotkey", "prev_hot", "start / stop clicking"),
                   "rec": ("hotkey_rec", "prev_rec", "start / stop recording"),
                   "play": ("hotkey_play", "prev_play", "start / stop playback")}

    def dedupe_hotkeys(self):
        """No two of the three keys may be the same (an old settings file could have it)."""
        taken = {self.hotkey[0]}
        for attr, pool in (("hotkey_rec", (0x76, 0x77, 0x78, 0x79, 0x7A, 0x7B)),
                           ("hotkey_play", (0x77, 0x78, 0x79, 0x7A, 0x7B, 0x76))):
            if getattr(self, attr)[0] in taken:
                vk = next(v for v in pool if v not in taken)
                setattr(self, attr, (vk, f"F{vk - 0x6F}"))
            taken.add(getattr(self, attr)[0])

    def set_hotkey(self, which="auto"):
        if self.capturing:
            return
        attr, prev, what = self.HOTKEY_INFO.get(which, self.HOTKEY_INFO["auto"])
        self.capturing = True
        self.begin_aux()  # the dialog keeps a fixed size, whatever zoom the main window is at
        try:
            dlg = tk.Toplevel(self.root)
            dlg.title("Hotkey")
            dlg.configure(bg=BG)
            dlg.resizable(False, False)
            dlg.transient(self.root)
            dlg.attributes("-topmost", True)
            msg = tk.Label(dlg, bg=BG, fg=TEXT, font=self.f_body, justify="center",
                           padx=self.px(30), pady=self.px(22),
                           text=f"Press the key you want to use\nto {what}.\n\n(Esc to cancel)")
            msg.pack()
        finally:
            self.end_aux()
        self.style_titlebar(dlg)

        def close():
            self.capturing = False
            dlg.destroy()

        def on_key(e):
            if e.keysym == "Escape":
                close()
                return
            vk = e.keycode  # on Windows, keycode is the virtual-key code
            others = {self.hotkey[0], self.hotkey_rec[0], self.hotkey_play[0]} - {getattr(self, attr)[0]}
            if vk in WIN_VKS:
                msg.configure(text="The Windows key can't be used.\nPress another key.\n\n(Esc to cancel)", fg="#ff1744")
                return
            if vk in others:
                msg.configure(text="That key is already used by another\nOverClock hotkey. Press a different one.\n\n(Esc to cancel)",
                              fg="#ff1744")
                return
            setattr(self, attr, (vk, e.keysym))
            setattr(self, prev, True)   # don't let the key you just chose also fire the hotkey
            self.refresh_buttons()
            self.queue_save()
            close()

        dlg.bind("<Key>", on_key)
        dlg.protocol("WM_DELETE_WINDOW", close)
        dlg.grab_set()
        dlg.focus_force()

    # ---- pick a screen position
    def pick_location(self):
        left, top, w, h = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))  # whole virtual desktop
        ov = tk.Toplevel(self.root)
        ov.overrideredirect(True)
        ov.geometry(f"{w}x{h}+{left}+{top}")
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.35)
        ov.configure(bg="black", cursor="crosshair")
        tk.Label(ov, fg="white", bg="black", font=("Segoe UI", 18),
                 text="Click where OverClock should click   (Esc to cancel)").place(relx=0.5, rely=0.1, anchor="center")

        def choose(e):
            self.v["x"].set(str(e.x_root))
            self.v["y"].set(str(e.y_root))
            self.v["pos_mode"].set("pick")
            ov.destroy()

        ov.bind("<Button-1>", choose)
        ov.bind("<Escape>", lambda e: ov.destroy())
        ov.focus_force()

    # ============================================================ menus, profiles, hold mode, start later, stats
    VIEWS = ("auto", "macro", "tools")

    def set_view(self, name):
        if name in self.VIEWS and name != self.view:
            self.v["mode"].set(name)
        self.cv.focus_set()

    def auto_ok(self):
        """Clicking can be started from the AUTO and TOOLS menus (the TOOLS menu holds the CPS tester)."""
        return self.view in ("auto", "tools")

    def busy(self):
        return bool(self.worker or self.recorder or self.player or self.pending or self.typer)

    # ---- profiles
    def profile_values(self):
        return clean_profile({k: self.v[k].get() for k in PROFILE_FIELDS})

    def profile_find(self, name):
        low = (name or "").lower()
        for i, p in enumerate(self.profiles):
            if p["name"].lower() == low:
                return i
        return -1

    def profile_label(self):
        """(text for the little chip in the SPEED line, whether the settings differ from the saved profile)."""
        i = self.profile_find(self.v["profile"].get())
        if i < 0:
            return "PROFILES", False
        mod = self.profile_values() != self.profiles[i]["settings"]
        return self.profiles[i]["name"] + ("*" if mod else ""), mod

    def apply_profile(self, i):
        p = self.profiles[i]
        for key, val in p["settings"].items():
            try:
                self.v[key].set(profile_to_var(key, val))
            except tk.TclError:
                pass
        self.v["profile"].set(p["name"])
        self.say(f"PROFILE  ·  {p['name']}")
        self.refresh_profiles()

    def cycle_profile(self, step):
        if not self.profiles:
            self.say("No profiles yet  ·  click PROFILES to save one")
            return
        i = self.profile_find(self.v["profile"].get())
        i = (0 if step > 0 else len(self.profiles) - 1) if i < 0 else (i + step) % len(self.profiles)
        self.apply_profile(i)

    def persist_profiles(self):
        try:
            save_profiles(self.profiles)
        except Exception as e:
            log_error(f"couldn't save profiles: {type(e).__name__}: {e}")
            self.say("Couldn't save profiles (see error.log)")
        self.redraw_soon()
        self.refresh_profiles()

    def prof_selected(self):
        try:
            sel = self.prof_list.curselection()
            return int(sel[0]) if sel and int(sel[0]) < len(self.profiles) else None
        except Exception:
            return None

    def prof_names(self, skip=None):
        return [p["name"] for j, p in enumerate(self.profiles) if j != skip]

    def prof_do(self, what):
        win, i = self.prof_win, self.prof_selected()
        if what == "new":
            if len(self.profiles) >= MAX_PROFILES:
                self.say("Too many profiles  ·  delete some first")
                return
            r = self.ask("Save profile", [("name", "Name", "text", "", None)], ok="SAVE", parent=win,
                         note="Saves the current AUTO settings (speed, button, target, timer, hold mode) under a name.")
            if r and tidy_name(r["name"]):
                name = unique_name(r["name"], self.prof_names())
                self.profiles.append({"name": name, "settings": self.profile_values()})
                self.v["profile"].set(name)
                self.persist_profiles()
                self.say(f"SAVED  ·  {name}")
        elif what == "import":
            try:
                from tkinter import filedialog
                paths = filedialog.askopenfilenames(parent=win, title="Import profiles",
                                                    filetypes=[("OverClock profiles", "*" + PROFILE_EXT), ("All files", "*.*")])
            except Exception:
                paths = ()
            added, bad = 0, 0
            for path in paths:
                try:
                    self.profiles, n = merge_named(self.profiles, read_profile_file(path), MAX_PROFILES)
                    added += n
                except Exception as e:
                    bad += 1
                    log_error(f"couldn't import profiles from {path}: {type(e).__name__}: {e}")
            if paths:
                self.persist_profiles()
                self.say(f"Imported {added} profile{'s' if added != 1 else ''}" + (f"  ·  {bad} unreadable" if bad else ""))
        elif i is None:
            self.say("Pick a profile in the list first")
        elif what == "load":
            self.apply_profile(i)
        elif what == "save":
            self.profiles[i]["settings"] = self.profile_values()
            self.v["profile"].set(self.profiles[i]["name"])
            self.persist_profiles()
            self.say(f"SAVED  ·  {self.profiles[i]['name']}")
        elif what == "rename":
            r = self.ask("Rename profile", [("name", "Name", "text", self.profiles[i]["name"], None)], ok="RENAME", parent=win)
            if r and tidy_name(r["name"]):
                old = self.profiles[i]["name"]
                name = unique_name(r["name"], self.prof_names(skip=i))
                self.profiles[i]["name"] = name
                if self.v["profile"].get().lower() == old.lower():
                    self.v["profile"].set(name)
                self.persist_profiles()
        elif what == "dup":
            if len(self.profiles) >= MAX_PROFILES:
                self.say("Too many profiles  ·  delete some first")
                return
            name = unique_name(self.profiles[i]["name"], self.prof_names())
            self.profiles.insert(i + 1, {"name": name, "settings": dict(self.profiles[i]["settings"])})
            self.persist_profiles()
        elif what == "delete":
            name = self.profiles[i]["name"]
            try:
                from tkinter import messagebox as mb
                yes = mb.askyesno(APP_NAME, f"Delete '{name}'?\nThis can't be undone.", parent=win)
            except Exception:
                yes = False
            if yes:
                del self.profiles[i]
                if self.v["profile"].get().lower() == name.lower():
                    self.v["profile"].set("")
                self.persist_profiles()
        elif what == "export":
            try:
                from tkinter import filedialog
                dest = filedialog.asksaveasfilename(parent=win, title="Export profile", defaultextension=PROFILE_EXT,
                                                    initialfile=safe_name(self.profiles[i]["name"]) + PROFILE_EXT,
                                                    filetypes=[("OverClock profiles", "*" + PROFILE_EXT)])
            except Exception:
                dest = ""
            if dest:
                try:
                    write_profile_file(dest, [self.profiles[i]])
                    self.say(f"EXPORTED  ·  {self.profiles[i]['name']}")
                except Exception as e:
                    log_error(f"couldn't export the profile: {type(e).__name__}: {e}")
                    self.say("Couldn't export (see error.log)")

    def open_profiles(self):
        if self.prof_win and self.prof_win.winfo_exists():
            self.prof_win.deiconify()
            self.prof_win.lift()
            self.refresh_profiles()
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.prof_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Profiles")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.minsize(px(560), px(340))
            self.style_titlebar(w)
            self.place_aux(w, px(640), px(440), 2)
            w.bind("<Escape>", lambda e: w.destroy())
            body = self.aux_body(w)
            tk.Label(body, text="Your saved setups", font=self.f_btn, bg=BG, fg=TEXT, anchor="w").pack(
                side="top", fill="x", padx=px(14), pady=(px(12), px(2)))
            tk.Label(body, text="A profile keeps your AUTO settings. Your safety switches and hotkeys are never part of one.",
                     font=self.f_small, bg=BG, fg=MUTED, anchor="w", justify="left", wraplength=px(600)).pack(
                side="top", fill="x", padx=px(14), pady=(0, px(6)))
            tk.Label(body, text=f"  {'NAME':<24}  SETTINGS", font=self._f("code"), bg=BG, fg=DIM, anchor="w").pack(
                side="top", fill="x", padx=px(14))
            r2 = tk.Frame(body, bg=BG)
            r2.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), px(12)))
            r1 = tk.Frame(body, bg=BG)
            r1.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), 0))
            mid = tk.Frame(body, bg=BG)
            mid.pack(side="top", fill="both", expand=True, padx=px(14), pady=(px(2), 0))
            lb = self.prof_list = tk.Listbox(
                mid, selectmode="browse", font=self._f("code"), bg=FIELD, fg=TEXT, relief="flat", bd=0,
                highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE, activestyle="none",
                selectforeground="#000000", exportselection=False)
            MiniScroll(mid, self, lb).pack(side="right", fill="y", padx=(px(6), 0))
            lb.pack(side="left", fill="both", expand=True)
            lb.bind("<Double-Button-1>", lambda e: self.prof_do("load"))
            self.aux_tickers.append(lambda p: lb.configure(selectbackground=color_at(p + 0.6, True)))
            small = dict(font=self.f_small, pady=5, padx=12)
            for i, (text, key) in enumerate([("LOAD", "load"), ("SAVE NEW", "new"), ("UPDATE", "save"),
                                              ("RENAME", "rename"), ("DUPLICATE", "dup"), ("DELETE", "delete")]):
                Btn(r1, self, text, lambda k=key: self.prof_do(k), filled=(key == "load"), offset=0.5 + i * 0.4,
                    **small).pack(side="left", padx=(0, px(6)))
            for i, (text, key) in enumerate([("IMPORT", "import"), ("EXPORT", "export")]):
                Btn(r2, self, text, lambda k=key: self.prof_do(k), offset=2.6 + i * 0.4, **small).pack(
                    side="left", padx=(0, px(6)))
            self.refresh_profiles()
        finally:
            self.end_aux()

    def refresh_profiles(self):
        w = self.prof_win
        if not (w and w.winfo_exists()):
            return
        lb = self.prof_list
        keep = self.prof_selected()
        lb.delete(0, "end")
        cur = self.profile_find(self.v["profile"].get())
        rows = [f"{'> ' if j == cur else '  '}{p['name'][:24]:<24}  {profile_summary(p['settings'])}"
                for j, p in enumerate(self.profiles)]
        if rows:
            lb.insert("end", *rows)
        else:
            lb.insert("end", "  No profiles yet  ·  set up AUTO the way you like, then click SAVE NEW")
        if keep is not None and keep < len(rows):
            lb.selection_set(keep)
        elif cur >= 0:
            lb.selection_set(cur)

    # ---- hold mode
    def run_hold(self, src=None):
        """True when HOLD mode is on (and, when src is given, when it is that source)."""
        if self.v["run_mode"].get() != "hold":
            return False
        return src is None or self.v["hold_src"].get() == src

    def hold_label(self):
        src = self.v["hold_src"].get()
        return key_label(self.hotkey[1]) if src == "KEY" else src

    def cycle_hold_src(self):
        cur = self.v["hold_src"].get()
        i = HOLD_SRCS.index(cur) if cur in HOLD_SRCS else -1
        self.v["hold_src"].set(HOLD_SRCS[(i + 1) % len(HOLD_SRCS)])

    def hold_conflict(self):
        """The button you hold can't also be the button being clicked: the clicks would let go of it by themselves."""
        src, btn = self.v["hold_src"].get(), self.v["button"].get()
        return (src == "RIGHT" and btn == "Right") or (src == "MIDDLE" and btn == "Middle")

    def over_main_window(self):
        try:
            x, y = cursor_pos()
            r = self.root
            return r.winfo_rootx() <= x < r.winfo_rootx() + r.winfo_width() and \
                r.winfo_rooty() <= y < r.winfo_rooty() + r.winfo_height()
        except Exception:
            return False

    def hold_poll(self):
        """HOLD mode with a mouse button: clicking runs while the button is down. (With the hotkey as the source, poll()
        does it, together with the other hotkeys.)"""
        src = self.v["hold_src"].get()
        vk = HOLD_VKS.get(src)
        if not self.run_hold() or vk is None:
            self.hold_prev = False
            return
        down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        prev, self.hold_prev = self.hold_prev, down
        if down and not prev:
            if self.capturing or self.busy() or not self.auto_ok() or self.over_main_window():
                return
            if self.hold_conflict():
                self.say("The hold button can't also be the click button")
                return
            self.start()
            if self.worker:
                self.hold_started = True
        elif prev and not down and self.hold_started and self.worker:
            self.stop()

    # ---- start later
    def later_wanted(self, kind):
        """START LATER applies to starting the clicker (not in HOLD mode, where you start it yourself) and to PLAY."""
        return bool(self.v["later_on"].get()) and not (kind == "auto" and self.run_hold())

    def later_seconds(self):
        V = self.v
        return later_delay(V["later_mode"].get(), V["later_in"].get(), V["later_unit"].get(), V["later_at"].get())

    def cycle_later_unit(self):
        u = self.v["later_unit"].get()
        i = UNIT_ORDER.index(u) if u in UNIT_ORDER else -1
        self.v["later_unit"].set(UNIT_ORDER[(i + 1) % len(UNIT_ORDER)])

    def on_later_change(self, *_):
        state = "normal" if self.v["later_on"].get() else "disabled"
        for k in ("lin", "lat"):
            self.ent[k].configure(state=state)

    def begin_pending(self, kind):
        secs = self.later_seconds()
        if secs is None:
            self.say("LATER: enter a time like 21:30" if self.v["later_mode"].get() == "at"
                     else "LATER needs a time above 0")
            return
        self.pending = {"kind": kind, "due": time.time() + secs}
        self.refresh_buttons()

    def cancel_pending(self, note="LATER cancelled"):
        if self.pending:
            self.pending = None
            self.say(note)
            self.refresh_buttons()

    def pending_left(self):
        return max(self.pending["due"] - time.time(), 0.0) if self.pending else 0.0

    def pending_tick(self):
        p = self.pending
        if p and time.time() >= p["due"]:
            self.pending = None
            self.refresh_buttons()
            if time.time() - p["due"] > 30:   # the PC was asleep or frozen: don't start something minutes late
                self.say("LATER missed  ·  too late to start")
            elif p["kind"] == "auto":
                self.start()
            else:
                self.start_playback()

    def request_start(self):
        """START (button or hotkey): right away, or after the START LATER wait."""
        if self.later_wanted("auto"):
            if self.start_checks() is not None:   # same refusals as a real start, up front
                self.begin_pending("auto")
        else:
            self.start()

    def request_play(self):
        if self.later_wanted("play"):
            if self.play_checks() is not None:
                self.begin_pending("play")
        else:
            self.start_playback()

    # ---- statistics
    def stat_begin(self):
        self.stats.run_started()
        self._st_t = self._run_t0 = time.perf_counter()
        self._st_n = 0
        self.stats_save_soon()

    def stat_tick(self, count, rate=0.0):
        now = time.perf_counter()
        self.stats.add_clicks(count - self._st_n, now - self._st_t, rate)
        self._st_t, self._st_n = now, count
        self.stats_save_soon()

    def stat_end(self, w):
        if not self._run_t0:
            return
        self.stat_tick(w.count, 0.0)
        self.stats.run_finished(w.count, time.perf_counter() - self._run_t0)
        self._run_t0 = 0.0
        self.flush_stats()

    def stats_save_soon(self):
        if self._stats_job is None:
            self._stats_job = self.root.after(4000, self.flush_stats)

    def flush_stats(self):
        if self._stats_job is not None:
            try:
                self.root.after_cancel(self._stats_job)
            except Exception:
                pass
            self._stats_job = None
        try:
            self.stats.save(data_path("stats.json"))
        except Exception as e:
            log_error(f"couldn't save stats: {type(e).__name__}: {e}")

    def reset_stats(self):
        try:
            from tkinter import messagebox as mb
            yes = mb.askyesno(APP_NAME, "Reset all statistics?\nThis can't be undone.", parent=self.stats_win)
        except Exception:
            yes = False
        if yes:
            self.stats.clear()
            self.stats.dirty = True
            self.flush_stats()
            self.refresh_stats(force=True)
            self.redraw_soon()

    # ---- snippets: saved text to copy, or to type into the window in front
    def persist_snips(self):
        try:
            save_snippets(self.snips)
            self._snips_default = False
        except Exception as e:
            log_error(f"couldn't save snippets: {type(e).__name__}: {e}")
            self.say("Couldn't save snippets (see error.log)")
        self.redraw_soon()
        self.refresh_snippets()

    def snip_names(self, skip=None):
        return [s["name"] for j, s in enumerate(self.snips) if j != skip]

    def snip_selected(self):
        """Index into self.snips of the highlighted row, or None."""
        try:
            sel = self.snip_list.curselection()
            return self.snip_rows[int(sel[0])] if sel else None
        except Exception:
            return None

    def snippet_form(self, title, name, text, parent=None):
        """Name + text form. Returns (name, text) or None."""
        was, self.capturing = self.capturing, True
        parent = parent or self.root
        try:
            if not parent.winfo_viewable():
                parent = self.root
        except tk.TclError:
            parent = self.root
        out = {"v": None}
        self.begin_aux()
        try:
            px = self.px
            dlg = tk.Toplevel(self.root)
            dlg.title(title)
            dlg.configure(bg=BG)
            dlg.resizable(False, False)
            dlg.attributes("-topmost", True)
            try:
                dlg.transient(parent)
            except tk.TclError:
                pass
            self.style_titlebar(dlg)
            body = tk.Frame(self.aux_body(dlg), bg=BG)
            body.pack(padx=px(18), pady=px(14))
            tk.Label(body, text="Name", font=self.f_small, bg=BG, fg=MUTED, anchor="w").grid(row=0, column=0, sticky="w")
            nv = tk.StringVar(value=name)
            reg = self.root.register(lambda p: len(p) <= 40)
            ne = self.entry(body, nv, 34, (reg, "%P"))
            ne.configure(justify="left")
            ne.grid(row=1, column=0, sticky="w", pady=(px(2), px(8)))
            tk.Label(body, text="Text", font=self.f_small, bg=BG, fg=MUTED, anchor="w").grid(row=2, column=0, sticky="w")
            fr = tk.Frame(body, bg=BG)
            fr.grid(row=3, column=0, sticky="w", pady=(px(2), 0))
            tx = tk.Text(fr, width=56, height=10, wrap="word", font=self._f("code"), bg=FIELD, fg=TEXT,
                         insertbackground=TEXT, relief="flat", bd=0, highlightthickness=1, highlightbackground=EDGE,
                         highlightcolor=EDGE, padx=px(6), pady=px(4), undo=True)
            MiniScroll(fr, self, tx).pack(side="right", fill="y", padx=(px(6), 0))
            tx.pack(side="left")
            tx.insert("1.0", text)
            self.aux_tickers.append(lambda p: tx.configure(highlightcolor=color_at(p, True)))
            info = tk.Label(body, text="", font=self.f_small, bg=BG, fg=DIM, anchor="w")
            info.grid(row=4, column=0, sticky="w", pady=(px(4), 0))

            def count(*_):
                n = len(tx.get("1.0", "end-1c"))
                info.configure(text=f"{n:,} / {MAX_SNIPPET_CHARS:,} characters" + ("  ·  the rest will be cut" if n > MAX_SNIPPET_CHARS else ""),
                               fg="#ff1744" if n > MAX_SNIPPET_CHARS else DIM)
            tx.bind("<KeyRelease>", count)
            tx.bind("<<Paste>>", lambda e: dlg.after(20, count))
            count()
            msg = tk.Label(body, text="", font=self.f_small, bg=BG, fg="#ff1744", anchor="w")
            msg.grid(row=5, column=0, sticky="w")

            def done():
                nm, body_text = tidy_name(nv.get()), clean_text(tx.get("1.0", "end-1c"))
                if not nm:
                    msg.configure(text="Give it a name")
                    return
                if not body_text.strip():
                    msg.configure(text="The text is empty")
                    return
                out["v"] = (nm, body_text)
                dlg.destroy()

            brow = tk.Frame(body, bg=BG)
            brow.grid(row=6, column=0, sticky="e", pady=(px(8), 0))
            Btn(brow, self, "CANCEL", dlg.destroy, font=self.f_small, pady=5, padx=14).pack(side="left", padx=(0, px(6)))
            Btn(brow, self, "SAVE", done, filled=True, font=self.f_small, pady=5, padx=16).pack(side="left")
            dlg.bind("<Escape>", lambda e: dlg.destroy())
            dlg.bind("<Control-Return>", lambda e: done())
            self.ask_dialog = dlg
            dlg.update_idletasks()
            w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
            x = parent.winfo_rootx() + max((parent.winfo_width() - w) // 2, 20)
            y = parent.winfo_rooty() + max((parent.winfo_height() - h) // 3, 20)
            dlg.geometry(f"{w}x{h}+{x}+{y}")
            ne.focus_set()
            ne.select_range(0, "end")
        finally:
            self.end_aux()
        try:
            dlg.grab_set()
            ne.focus_force()
            self.root.wait_window(dlg)
        except tk.TclError:
            pass
        finally:
            self.capturing = was
            self.ask_dialog = None
        return out["v"]

    def open_snippets(self):
        if self.snip_win and self.snip_win.winfo_exists():
            self.snip_win.deiconify()
            self.snip_win.lift()
            self.refresh_snippets()
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.snip_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Snippets")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.minsize(px(600), px(380))
            self.style_titlebar(w)
            self.place_aux(w, px(700), px(480), 2)
            w.bind("<Escape>", lambda e: w.destroy())
            body = self.aux_body(w)
            top = tk.Frame(body, bg=BG)
            top.pack(side="top", fill="x", padx=px(14), pady=(px(12), px(6)))
            tk.Label(top, text="Saved text", font=self.f_btn, bg=BG, fg=TEXT, anchor="w").pack(side="left")
            self.snip_q = tk.StringVar()
            reg = self.root.register(lambda p: len(p) <= 40)
            qe = self.entry(top, self.snip_q, 22, (reg, "%P"))
            qe.configure(justify="left")
            qe.pack(side="right")
            tk.Label(top, text="SEARCH", font=self.f_small, bg=BG, fg=DIM).pack(side="right", padx=(0, px(6)))
            self.snip_q.trace_add("write", lambda *a: self.refresh_snippets())
            r2 = tk.Frame(body, bg=BG)
            r2.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), px(12)))
            r1 = tk.Frame(body, bg=BG)
            r1.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), 0))
            mid = tk.Frame(body, bg=BG)
            mid.pack(side="top", fill="both", expand=True, padx=px(14), pady=(px(2), 0))
            left = tk.Frame(mid, bg=BG)
            left.pack(side="left", fill="y")
            lb = self.snip_list = tk.Listbox(
                left, selectmode="browse", font=self.f_body, bg=FIELD, fg=TEXT, relief="flat", bd=0, width=24,
                highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE, activestyle="none",
                selectforeground="#000000", exportselection=False)
            MiniScroll(left, self, lb).pack(side="right", fill="y", padx=(px(4), 0))
            lb.pack(side="left", fill="y", expand=True)
            lb.bind("<<ListboxSelect>>", lambda e: self.snip_preview())
            lb.bind("<Double-Button-1>", lambda e: self.snip_do("copy"))
            self.aux_tickers.append(lambda p: lb.configure(selectbackground=color_at(p + 0.6, True)))
            right = tk.Frame(mid, bg=BG)
            right.pack(side="left", fill="both", expand=True, padx=(px(10), 0))
            self.snip_head = tk.Label(right, text="", font=self.f_small, bg=BG, fg=MUTED, anchor="w")
            self.snip_head.pack(side="top", fill="x", pady=(0, px(3)))
            pv = tk.Frame(right, bg=BG)
            pv.pack(side="top", fill="both", expand=True)
            tx = self.snip_text = tk.Text(pv, wrap="word", font=self._f("code"), bg=FIELD, fg=TEXT, relief="flat", bd=0,
                                          highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE,
                                          padx=px(8), pady=px(6), state="disabled", cursor="arrow",
                                          selectbackground=EDGE, inactiveselectbackground=EDGE)
            MiniScroll(pv, self, tx).pack(side="right", fill="y", padx=(px(4), 0))
            tx.pack(side="left", fill="both", expand=True)
            small = dict(font=self.f_small, pady=5, padx=12)
            for i, (text, key) in enumerate([("COPY", "copy"), ("TYPE", "type"), ("NEW", "new"), ("EDIT", "edit"),
                                              ("DUPLICATE", "dup"), ("DELETE", "delete")]):
                Btn(r1, self, text, lambda k=key: self.snip_do(k), filled=(key == "copy"), offset=0.5 + i * 0.4,
                    **small).pack(side="left", padx=(0, px(6)))
            for i, (text, key) in enumerate([("IMPORT", "import"), ("EXPORT ALL", "export")]):
                Btn(r2, self, text, lambda k=key: self.snip_do(k), offset=2.6 + i * 0.4, **small).pack(
                    side="left", padx=(0, px(6)))
            tk.Label(r2, text="TYPE waits 3 s so you can click where the text goes", font=self.f_small, bg=BG,
                     fg=DIM).pack(side="right")
            self.refresh_snippets()
        finally:
            self.end_aux()

    def refresh_snippets(self):
        w = self.snip_win
        if not (w and w.winfo_exists()):
            return
        lb = self.snip_list
        keep = self.snip_selected()
        q = self.snip_q.get().strip().lower()
        self.snip_rows = [i for i, s in enumerate(self.snips)
                          if not q or q in s["name"].lower() or q in s["text"].lower()]
        lb.delete(0, "end")
        if self.snip_rows:
            lb.insert("end", *[self.snips[i]["name"] for i in self.snip_rows])
        if keep in self.snip_rows:
            lb.selection_set(self.snip_rows.index(keep))
        elif self.snip_rows:
            lb.selection_set(0)
        self.snip_preview()

    def snip_preview(self):
        i = self.snip_selected()
        tx = self.snip_text
        tx.configure(state="normal")
        tx.delete("1.0", "end")
        if i is None:
            self.snip_head.configure(text="No snippets match" if self.snips else "No snippets yet  ·  click NEW")
        else:
            s = self.snips[i]
            self.snip_head.configure(text=f"{s['name']}   ·   {len(s['text']):,} characters")
            tx.insert("1.0", s["text"])
        tx.configure(state="disabled")

    def snip_do(self, what):
        win, i = self.snip_win, self.snip_selected()
        if what == "new":
            if len(self.snips) >= MAX_SNIPPETS:
                self.say("Too many snippets  ·  delete some first")
                return
            r = self.snippet_form("New snippet", "", "", win)
            if r:
                self.snips.append({"name": unique_name(r[0], self.snip_names()), "text": r[1]})
                self.persist_snips()
                self.select_snippet(len(self.snips) - 1)
        elif what == "import":
            try:
                from tkinter import filedialog
                paths = filedialog.askopenfilenames(parent=win, title="Import snippets",
                                                    filetypes=[("OverClock snippets", "*" + SNIPPET_EXT), ("All files", "*.*")])
            except Exception:
                paths = ()
            added, bad = 0, 0
            for path in paths:
                try:
                    self.snips, n = merge_named(self.snips, read_snippet_file(path), MAX_SNIPPETS)
                    added += n
                except Exception as e:
                    bad += 1
                    log_error(f"couldn't import snippets from {path}: {type(e).__name__}: {e}")
            if paths:
                self.persist_snips()
                self.say(f"Imported {added} snippet{'s' if added != 1 else ''}" + (f"  ·  {bad} unreadable" if bad else ""))
        elif what == "export":
            if not self.snips:
                self.say("Nothing to export yet")
                return
            try:
                from tkinter import filedialog
                dest = filedialog.asksaveasfilename(parent=win, title="Export snippets", defaultextension=SNIPPET_EXT,
                                                    initialfile="snippets" + SNIPPET_EXT,
                                                    filetypes=[("OverClock snippets", "*" + SNIPPET_EXT)])
            except Exception:
                dest = ""
            if dest:
                try:
                    write_snippet_file(dest, self.snips)
                    self.say(f"EXPORTED  ·  {len(self.snips)} snippets")
                except Exception as e:
                    log_error(f"couldn't export snippets: {type(e).__name__}: {e}")
                    self.say("Couldn't export (see error.log)")
        elif i is None:
            self.say("Pick a snippet in the list first")
        elif what == "copy":
            self.snip_copy(i)
        elif what == "type":
            self.snip_type(i)
        elif what == "edit":
            s = self.snips[i]
            r = self.snippet_form("Edit snippet", s["name"], s["text"], win)
            if r:
                s["name"] = unique_name(r[0], self.snip_names(skip=i))
                s["text"] = r[1]
                self.persist_snips()
        elif what == "dup":
            if len(self.snips) >= MAX_SNIPPETS:
                self.say("Too many snippets  ·  delete some first")
                return
            s = self.snips[i]
            self.snips.insert(i + 1, {"name": unique_name(s["name"], self.snip_names()), "text": s["text"]})
            self.persist_snips()
            self.select_snippet(i + 1)
        elif what == "delete":
            try:
                from tkinter import messagebox as mb
                yes = mb.askyesno(APP_NAME, f"Delete '{self.snips[i]['name']}'?\nThis can't be undone.", parent=win)
            except Exception:
                yes = False
            if yes:
                del self.snips[i]
                self.persist_snips()

    def select_snippet(self, i):
        """Highlight snippet i (clearing the search if it hides it)."""
        if self.snip_q.get() and i not in self.snip_rows:
            self.snip_q.set("")
        try:
            row = self.snip_rows.index(i)
            self.snip_list.selection_clear(0, "end")
            self.snip_list.selection_set(row)
            self.snip_list.see(row)
            self.snip_preview()
        except (ValueError, tk.TclError):
            pass

    def snip_copy(self, i):
        text = self.snips[i]["text"]
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()   # hand it to Windows now
            self.say(f"COPIED  ·  {self.snips[i]['name']}")
        except tk.TclError:
            self.say("Couldn't reach the clipboard")

    def snip_type(self, i):
        if self.busy():
            self.say("Stop what's running first")
            return
        t = TextTyper(self.snips[i]["text"])
        if not t.text:
            self.say("That snippet is empty")
            return
        self.typer = t
        self.hide_windows()
        t.start()
        self.refresh_buttons()

    def end_typing(self):
        t, self.typer = self.typer, None
        if t is None:
            return
        cancelled = t.stop_event.is_set()
        t.stop_event.set()
        self.show_windows()
        self.stats_text = "STOPPED  ·  typing cancelled" if cancelled else f"TYPED  ·  {len(t.text):,} characters"
        self.refresh_buttons()

    # ---- statistics window
    def open_stats(self):
        if self.stats_win and self.stats_win.winfo_exists():
            self.stats_win.deiconify()
            self.stats_win.lift()
            self.refresh_stats(force=True)
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.stats_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Stats")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.resizable(False, False)
            self.style_titlebar(w)
            self.place_aux(w, px(600), px(600), 1)
            w.bind("<Escape>", lambda e: w.destroy())
            body = self.aux_body(w)
            pad = px(14)
            self.stat_tiles = {}
            vals = []

            def block(title, items):
                head = tk.Frame(body, bg=BG)
                head.pack(side="top", fill="x", padx=pad, pady=(px(10), px(4)))
                tk.Label(head, text=title, font=self.f_small, bg=BG, fg=DIM).pack(side="left")
                tk.Frame(head, bg=EDGE, height=1).pack(side="left", fill="x", expand=True, padx=(px(8), 0), pady=(px(2), 0))
                row = tk.Frame(body, bg=BG)
                row.pack(side="top", fill="x", padx=pad)
                for j, (key, label) in enumerate(items):
                    tile = tk.Frame(row, bg=FIELD, highlightthickness=1, highlightbackground=EDGE)
                    tile.pack(side="left", fill="x", expand=True, padx=(0 if j == 0 else px(5), 0))
                    v = tk.Label(tile, text="-", font=self.f_btn, bg=FIELD, fg=TEXT, pady=px(5))
                    v.pack(side="top", fill="x")
                    tk.Label(tile, text=label, font=self.f_small, bg=FIELD, fg=DIM).pack(side="top", pady=(0, px(5)))
                    self.stat_tiles[key] = v
                    vals.append(v)

            block("TODAY", [("t_clicks", "CLICKS"), ("t_runs", "RUNS"), ("t_time", "TIME CLICKING")])
            block("ALL TIME", [("a_clicks", "CLICKS"), ("a_runs", "RUNS"), ("a_time", "TIME CLICKING")])
            block("RECORDS", [("r_avg", "BEST AVG CPS"), ("r_peak", "PEAK CPS"), ("r_long", "LONGEST RUN"),
                              ("r_plays", "MACRO PLAYS")])
            block("CPS TESTER BESTS", [("b_" + m, "FREE" if m == "free" else m + " S") for m in TESTER_MODES])
            head = tk.Frame(body, bg=BG)
            head.pack(side="top", fill="x", padx=pad, pady=(px(10), px(4)))
            tk.Label(head, text="RECENT TESTS", font=self.f_small, bg=BG, fg=DIM).pack(side="left")
            tk.Frame(head, bg=EDGE, height=1).pack(side="left", fill="x", expand=True, padx=(px(8), 0), pady=(px(2), 0))
            bot = tk.Frame(body, bg=BG)
            bot.pack(side="bottom", fill="x", padx=pad, pady=(px(6), px(12)))
            mid = tk.Frame(body, bg=BG)
            mid.pack(side="top", fill="both", expand=True, padx=pad)
            lb = self.stat_list = tk.Listbox(
                mid, selectmode="browse", font=self._f("code"), bg=FIELD, fg=TEXT, relief="flat", bd=0, height=6,
                highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE, activestyle="none",
                selectforeground="#000000", exportselection=False)
            MiniScroll(mid, self, lb).pack(side="right", fill="y", padx=(px(6), 0))
            lb.pack(side="left", fill="both", expand=True)
            self.aux_tickers.append(lambda p: lb.configure(selectbackground=color_at(p + 0.6, True)))
            self.aux_tickers.append(lambda p: [v.configure(fg=color_at(p + i * 0.25, True)) for i, v in enumerate(vals)])
            Btn(bot, self, "OPEN CPS TESTER", self.open_tester, filled=True, font=self.f_small, pady=5, padx=14).pack(side="left")
            Btn(bot, self, "RESET STATS", self.reset_stats, offset=2.0, font=self.f_small, pady=5, padx=14).pack(
                side="left", padx=(px(6), 0))
            self._stats_shown = 0.0
            self.refresh_stats(force=True)
            self.stats_loop()
        finally:
            self.end_aux()

    def stats_loop(self):
        w = self.stats_win
        if w and w.winfo_exists():
            self.refresh_stats()
            self.root.after(1000, self.stats_loop)

    def refresh_stats(self, force=False):
        w = self.stats_win
        if not (w and w.winfo_exists()):
            return
        now = time.perf_counter()
        if not force and now - self._stats_shown < 0.4:
            return
        self._stats_shown = now
        S, T = self.stats, self.stats.totals
        d = S.today()
        t = self.stat_tiles
        cps = lambda x: f"{x:.1f}" if x > 0 else "-"
        text = {
            "t_clicks": f"{d['clicks']:,}", "t_runs": f"{d['runs']:,}", "t_time": fmt_span(d["seconds"]),
            "a_clicks": f"{T['clicks']:,}", "a_runs": f"{T['runs']:,}", "a_time": fmt_span(T["seconds"]),
            "r_avg": cps(T["best_avg"]), "r_peak": cps(T["peak"]), "r_long": fmt_span(T["longest"]),
            "r_plays": f"{T['plays']:,}",
        }
        for m in TESTER_MODES:
            text["b_" + m] = cps(S.bests.get(m, 0.0))
        for k, v in text.items():
            if t[k].cget("text") != v:
                t[k].configure(text=v)
        lb = self.stat_list
        rows = []
        for r in S.tests[:40]:
            when = time.strftime("%m-%d %H:%M", time.localtime(r["t"]))
            mode = "FREE" if r["mode"] == "free" else r["mode"] + " s"
            rows.append(f"{when}  {mode:>5}  {r['avg']:>6.1f} CPS  peak {r['peak']:>5.1f}  steady {r['steady']:>3.0f}%  {r['clicks']:,} clicks")
        if rows != getattr(self, "_stat_rows", None):
            self._stat_rows = rows
            lb.delete(0, "end")
            if rows:
                lb.insert("end", *rows)
            else:
                lb.insert("end", "  No tests yet  ·  open the CPS tester and click the button")

    # ---- the CPS tester: a big RGB button that counts your clicks (or OverClock's) and shows live numbers
    TESTER_W, TESTER_H = 580, 612

    def tester_mode_label(self, m):
        return "FREE" if m == "free" else f"{m} S"

    def open_tester(self):
        if self.tester_win and self.tester_win.winfo_exists():
            self.tester_win.deiconify()
            self.tester_win.lift()
            return
        if self.v["tester_mode"].get() not in TESTER_MODES:
            self.v["tester_mode"].set("10")
        self.begin_aux()
        try:
            d, fonts = self.dpi, self.afonts       # captured now: the frame loop runs after the aux flag is gone
            P = lambda n: int(round(n * d))
            w = self.tester_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - CPS tester")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.resizable(False, False)
            self.style_titlebar(w)
            self.place_aux(w, P(self.TESTER_W), P(self.TESTER_H), 3)
            body = self.aux_body(w)
            cv = tk.Canvas(body, width=P(self.TESTER_W - 8), height=P(self.TESTER_H - 8), bg=BG, highlightthickness=0, bd=0)
            cv.pack()
        finally:
            self.end_aux()
        TW, TH = self.TESTER_W - 8, self.TESTER_H - 8
        pad = 14
        small, body_f, big, btn_f = fonts["small"], fonts["body"], fonts["big"], fonts["btn"]
        F_BIG = fonts["helpt"]
        t = {"meter": CpsMeter(0.0), "mode": "10", "recorded": False, "done_at": 0.0, "new_best": False,
             "last": 0.0, "frames": [], "ripples": [], "res": None, "hover": None, "cache": {}}

        def mk_meter():
            m = self.v["tester_mode"].get()
            t["mode"] = m
            t["meter"] = CpsMeter(0.0 if m == "free" else float(m))
            t["recorded"], t["new_best"], t["res"] = False, False, None

        mk_meter()

        # ---- stat tiles: two rows of four
        tiles = {}
        order = [("time", "TIME"), ("clicks", "CLICKS"), ("cps", "CPS"), ("avg", "AVERAGE"),
                 ("peak", "PEAK"), ("fps", "FPS"), ("steady", "STEADY"), ("best", "BEST")]
        gap = 6
        tw_ = (TW - 2 * pad - 3 * gap) / 4.0
        th_ = 58
        for i, (key, label) in enumerate(order):
            x0 = pad + (i % 4) * (tw_ + gap)
            y0 = 12 + (i // 4) * (th_ + gap)
            r = cv.create_rectangle(P(x0), P(y0), P(x0 + tw_), P(y0 + th_), fill=FIELD, outline=EDGE, width=1)
            cv.create_text(P(x0 + 9), P(y0 + 11), text=label, font=small, fill=DIM, anchor="w")
            v = cv.create_text(P(x0 + tw_ / 2), P(y0 + th_ * 0.64), text="-", font=F_BIG, fill=TEXT, anchor="center")
            tiles[key] = (r, v)
        yi = 12 + 2 * (th_ + gap) + 2
        info = cv.create_text(P(pad), P(yi + 8), text="", font=small, fill=MUTED, anchor="w")
        info_r = cv.create_text(P(TW - pad), P(yi + 8), text="", font=small, fill=DIM, anchor="e")

        # ---- chips: test length, move mouse, reset
        chips, y_chip = [], yi + 22

        def add_chip(label, x, key, fn, wid=None):
            wd = wid or (small.measure(label) / d + 20)
            rr = cv.create_rectangle(P(x), P(y_chip), P(x + wd), P(y_chip + 24), fill=FIELD, outline=FIELD, width=1)
            tt = cv.create_text(P(x + wd / 2), P(y_chip + 12), text=label, font=small, fill=MUTED, anchor="center")
            chips.append({"box": (P(x), P(y_chip), P(x + wd), P(y_chip + 24)), "key": key, "fn": fn, "r": rr, "t": tt})
            return x + wd + 3

        x = pad
        for m in TESTER_MODES:
            x = add_chip(self.tester_mode_label(m), x, ("mode", m), lambda m=m: set_mode(m))
        rw = small.measure("RESET") / d + 24
        mw = small.measure("MOVE MOUSE HERE") / d + 24
        xr = add_chip("RESET", TW - pad - rw, "reset", lambda: reset_test(), rw)
        add_chip("MOVE MOUSE HERE", TW - pad - rw - 3 - mw, "move", lambda: move_mouse(), mw)

        # ---- the button: 40 stripes that flow through the palette, black text on top
        bx0, bx1 = pad, TW - pad
        by0 = y_chip + 34
        by1 = by0 + 190
        stripes, n_st = [], 40
        sw_ = (bx1 - bx0) / n_st
        for i in range(n_st):
            stripes.append(cv.create_rectangle(P(bx0 + i * sw_), P(by0), P(bx0 + (i + 1) * sw_ + 1), P(by1),
                                               fill=BG, width=0))
        frame = cv.create_rectangle(P(bx0), P(by0), P(bx1), P(by1), outline=EDGE, width=1)
        ripples = [cv.create_oval(0, 0, 0, 0, outline="#ffffff", width=2, state="hidden") for _ in range(12)]
        head = cv.create_text(P((bx0 + bx1) / 2), P(by0 + 84), text="CLICK HERE", font=fonts["title"], fill="#000000")
        sub = cv.create_text(P((bx0 + bx1) / 2), P(by0 + 124), text="", font=body_f, fill="#000000")
        bar_bg = cv.create_rectangle(P(bx0), P(by1 - 8), P(bx1), P(by1), fill="#000000", width=0)
        bar = cv.create_rectangle(P(bx0), P(by1 - 8), P(bx0), P(by1), fill="#ffffff", width=0)
        # result card, shown over the button when a test ends
        res_items = [
            cv.create_rectangle(P(bx0 + 40), P(by0 + 18), P(bx1 - 40), P(by1 - 18), fill=BG, outline=EDGE, width=2, state="hidden"),
            cv.create_text(P((bx0 + bx1) / 2), P(by0 + 40), text="RESULT", font=small, fill=DIM, state="hidden"),
            cv.create_text(P((bx0 + bx1) / 2), P(by0 + 84), text="", font=fonts["title"], fill=TEXT, state="hidden"),
            cv.create_text(P((bx0 + bx1) / 2), P(by0 + 124), text="", font=body_f, fill=MUTED, state="hidden"),
            cv.create_text(P((bx0 + bx1) / 2), P(by0 + 150), text="", font=btn_f, fill="#39ff14", state="hidden"),
        ]

        # ---- the graph
        gy0 = by1 + 30
        gy1 = gy0 + 104
        gx0, gx1 = pad + 34, TW - pad
        cv.create_text(P(pad), P(by1 + 16), text="CLICKS PER SECOND  ·  last 30 seconds", font=small, fill=DIM, anchor="w")
        for f in (0.0, 0.5, 1.0):
            gy = gy1 - f * (gy1 - gy0)
            cv.create_line(P(gx0), P(gy), P(gx1), P(gy), fill=EDGE)
        g_top = cv.create_text(P(gx0 - 6), P(gy0), text="", font=small, fill=DIM, anchor="e")
        g_mid = cv.create_text(P(gx0 - 6), P((gy0 + gy1) / 2), text="", font=small, fill=DIM, anchor="e")
        cv.create_text(P(gx0 - 6), P(gy1), text="0", font=small, fill=DIM, anchor="e")
        g_line = cv.create_line(P(gx0), P(gy1), P(gx1), P(gy1), fill=BG, width=max(1, P(2)))
        hint = cv.create_text(P(pad), P(gy1 + 22),
                              text="Click the button as fast as you can, or press your hotkey to test OverClock's own clicker "
                                   "(move the mouse onto the button first). Esc closes this window.",
                              font=small, fill=DIM, anchor="nw", width=P(TW - 2 * pad))

        # ---- actions
        def set_mode(m):
            self.v["tester_mode"].set(m)
            mk_meter()

        def reset_test():
            mk_meter()
            cache.clear()

        def move_mouse():
            try:
                user32.SetCursorPos(int(cv.winfo_rootx() + P((bx0 + bx1) / 2)), int(cv.winfo_rooty() + P((by0 + by1) / 2)))
            except Exception:
                pass

        cache = t["cache"]

        def put(item, **kw):
            """itemconfigure only what changed (the loop runs 60 times a second)."""
            for k, val in kw.items():
                if cache.get((item, k)) != val:
                    cache[(item, k)] = val
                    cv.itemconfigure(item, **{k: val})

        def finalize(now):
            m = t["meter"]
            if not m.done:
                m.finish()
            t["recorded"], t["done_at"] = True, now
            s = m.snapshot(now)
            t["res"] = s
            if s["clicks"] >= 2:
                rec = {"t": time.time(), "mode": t["mode"], "secs": s["time"], "clicks": s["clicks"], "avg": s["avg"],
                       "peak": s["peak"], "steady": s["steady"]}
                t["new_best"] = bool(self.stats.add_test(rec))
                self.flush_stats()
                if self.stats_win and self.stats_win.winfo_exists():
                    self.refresh_stats(force=True)
                self.redraw_soon()
            if self.worker:
                self.stop()   # OverClock's own clicker was the one clicking: it stops with the test

        def on_press(e):
            now = time.perf_counter()
            x, y = e.x, e.y
            if not (P(bx0) <= x <= P(bx1) and P(by0) <= y <= P(by1)):
                if e.num == 1:
                    for c in chips:
                        a, b, c2, d2 = c["box"]
                        if a <= x <= c2 and b <= y <= d2:
                            c["fn"]()
                            break
                return
            m = t["meter"]
            if m.done:
                if now - t["done_at"] < 0.8:
                    return
                mk_meter()
                cache.clear()
                m = t["meter"]
            if m.click(now, e.num):
                t["last"] = now
                rp = t["ripples"]
                rp.append((x, y, now))
                if len(rp) > len(ripples):
                    del rp[0]
            elif m.done and not t["recorded"]:
                finalize(now)

        cv.bind("<ButtonPress-1>", on_press)
        cv.bind("<ButtonPress-2>", on_press)
        cv.bind("<ButtonPress-3>", on_press)

        def on_move(e):
            hv = None
            for c in chips:
                a, b, c2, d2 = c["box"]
                if a <= e.x <= c2 and b <= e.y <= d2:
                    hv = c["key"]
            t["hover"] = hv
            cv.configure(cursor="hand2" if hv else "")
        cv.bind("<Motion>", on_move)
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<KeyPress-r>", lambda e: reset_test())
        w.bind("<KeyPress-R>", lambda e: reset_test())

        def fnum(v):
            return f"{v:,.0f}" if v >= 100 else f"{v:.1f}"

        def fsec(v):
            return f"{v:.1f}s" if v < 60 else fmt_span(v)

        # ---- one frame
        def frame():
            if not w.winfo_exists():
                return
            now = time.perf_counter()
            fr = t["frames"]
            fr.append(now)
            while fr and now - fr[0] > 1.0:
                fr.pop(0)
            m = t["meter"]
            if m.tick(now) and not t["recorded"]:
                finalize(now)
            if m.done and not t["recorded"]:
                finalize(now)
            s = m.snapshot(now)
            ph = self.phase
            running = m.t0 is not None and not m.done
            best = self.stats.bests.get(t["mode"], 0.0)
            show = {"time": fsec(s["time"]), "clicks": f"{s['clicks']:,}", "cps": fnum(s["cps"] if running else (s["avg"] if m.done else 0.0)),
                    "avg": fnum(s["avg"]), "peak": fnum(s["peak"]), "fps": str(len(fr)),
                    "steady": f"{s['steady']:.0f}%" if s["steady"] else "-", "best": fnum(best) if best > 0 else "-"}
            for key, (r, v) in tiles.items():
                put(v, text=show[key])
            c_cps = color_at(ph, True)
            put(tiles["cps"][0], outline=c_cps)
            put(tiles["cps"][1], fill=c_cps)
            put(tiles["fps"][1], fill="#39ff14" if len(fr) >= 50 else "#ffd400" if len(fr) >= 25 else "#ff1744")
            left, mid_, right = s["btn"]
            gap_txt = f"longest pause {s['gap']:.2f}s" if s["clicks"] > 1 else "longest pause -"
            mode_txt = "FREE  ·  ends 2 s after your last click" if t["mode"] == "free" else \
                f"{t['mode']} SECOND TEST" + (f"  ·  {max(float(t['mode']) - s['time'], 0):.1f}s left" if running else "")
            put(info, text=mode_txt)
            put(info_r, text=f"L {left:,}  M {mid_:,}  R {right:,}  ·  {gap_txt}")
            # chips
            for c in chips:
                key = c["key"]
                sel = isinstance(key, tuple) and key[1] == t["mode"]
                hov = t["hover"] == key
                if sel:
                    col = color_at(ph + 0.4, True)
                    put(c["r"], fill=col, outline=col)
                    put(c["t"], fill="#000000")
                else:
                    put(c["r"], fill=FIELD_HI if hov else FIELD, outline=FIELD_HI if hov else FIELD)
                    put(c["t"], fill=color_at(ph + 1.0, True) if hov else MUTED)
            # the button
            age = now - t["last"]
            flash = max(0.0, 1.0 - age / 0.12) * 0.55 if t["last"] else 0.0
            if now - t.get("deco", 0.0) >= 0.035 and (ph != t.get("ph") or flash or t.get("flash")):
                t["deco"], t["ph"], t["flash"] = now, ph, flash    # the colour flow needs ~25 updates a second
                for i, it in enumerate(stripes):
                    c = color_at(ph + i * 0.11)
                    cv.itemconfigure(it, fill=lighten(c, flash) if flash else c)
                cv.itemconfigure(frame, outline=color_at(ph, True))
            if m.done:
                put(head, state="hidden")
                put(sub, state="hidden")
            else:
                put(head, state="normal", text="CLICK HERE" if m.t0 is None else "KEEP CLICKING")
                put(sub, state="normal", text=("the test starts on your first click" if m.t0 is None else
                                               f"{s['clicks']:,} clicks"))
            if m.duration and m.t0 is not None:
                frac = min(s["time"] / m.duration, 1.0) if not m.done else 1.0
                put(bar, state="normal")
                cv.coords(bar, P(bx0), P(by1 - 8), P(bx0 + (bx1 - bx0) * frac), P(by1))
            else:
                put(bar, state="hidden")
            if m.done and t["res"]:
                r = t["res"]
                put(res_items[0], state="normal")
                for it in res_items[1:]:
                    put(it, state="normal")
                cv.itemconfigure(res_items[2], fill=color_at(ph, True))
                put(res_items[2], text=f"{fnum(r['avg'])} CPS")
                put(res_items[3], text=f"{r['clicks']:,} clicks in {r['time']:.1f}s   ·   peak {fnum(r['peak'])}   ·   "
                                       f"steady {r['steady']:.0f}%")
                put(res_items[4], text="NEW BEST!" if t["new_best"] else "click again or press R to go again",
                    fill="#39ff14" if t["new_best"] else DIM)
            else:
                for it in res_items:
                    put(it, state="hidden")
            # ripples
            live = [(x, y, t0) for (x, y, t0) in t["ripples"] if now - t0 < 0.4]
            t["ripples"] = live
            if live or t.get("rshown"):
                t["rshown"] = bool(live)
                for i, it in enumerate(ripples):
                    if i < len(live):
                        x, y, t0 = live[i]
                        rad = 6 + (now - t0) / 0.4 * 34
                        cv.coords(it, x - P(rad), y - P(rad), x + P(rad), y + P(rad))
                        cv.itemconfigure(it, state="normal", outline=lighten(color_at(ph + i * 0.3), 0.5))
                    else:
                        cv.itemconfigure(it, state="hidden")
            # the graph (it moves slowly: ten updates a second is plenty)
            if now - t.get("gr", 0.0) >= 0.1:
                t["gr"] = now
                pts = m.series(now, 30.0) if m.t0 is not None else []
                if len(pts) >= 2:
                    top = max(max(v for _a, v in pts) * 1.15, 10.0)
                    flat = []
                    for a, v in pts:
                        flat += [P(gx0 + (gx1 - gx0) * (1.0 + a / 30.0)), P(gy1 - (gy1 - gy0) * v / top)]
                    cv.coords(g_line, *flat)
                    cv.itemconfigure(g_line, fill=color_at(ph + 0.8, True))
                    put(g_top, text=f"{top:.0f}")
                    put(g_mid, text=f"{top / 2:.0f}")
                else:
                    cv.coords(g_line, P(gx0), P(gy1), P(gx1), P(gy1))
                    cv.itemconfigure(g_line, fill=BG)
                    put(g_top, text="")
                    put(g_mid, text="")
            try:
                slow = w.state() == "iconic"
            except tk.TclError:
                return
            w.after(120 if slow else 16, frame)

        frame()

    # ============================================================ macros
    # The working macro lives in self.macro. It is kept between launches (last_macro.ocm), and saved to the
    # library (the macros folder) with SAVE.
    @property
    def view(self):
        v = self.v["mode"].get()
        return v if v in self.VIEWS else "auto"

    def hotkey_vks(self):
        return (self.hotkey[0], self.hotkey_rec[0], self.hotkey_play[0])

    def read_macro_settings(self):
        V = self.v
        speed = self.num("m_speed", 1.0)
        rep = V["m_rep"].get()
        return {"speed": min(max(speed, 0.05), 1000.0) if speed > 0 else 1.0,
                "repeat": rep if rep in ("once", "count", "forever") else "once",
                "count": int(min(max(self.num("m_n", 1), 1), 1000000)),
                "gap": min(max(self.num("m_gap", 0.0), 0.0), 86400.0)}

    def apply_macro_settings(self, st):
        """Show a macro's playback settings in the boxes (without that counting as an edit)."""
        self._loading = True
        try:
            V = self.v
            V["m_speed"].set(f"{st['speed']:g}")
            V["m_rep"].set(st["repeat"])
            V["m_n"].set(str(st["count"]))
            V["m_gap"].set(f"{st['gap']:g}")
        finally:
            self._loading = False

    def macro_settings_changed(self):
        if self._loading:
            return
        m = self.macro
        m.settings = self.read_macro_settings()
        if m.steps:
            self.macro_changed(steps=False)
        else:
            self._macro_pending = True
            self.queue_save()

    def macro_changed(self, steps=True):
        """The working macro was edited: mark it unsaved, redraw, and keep a copy for next launch."""
        m = self.macro
        if m.steps or m.linked:
            m.dirty = True
        self._macro_pending = True
        self.queue_save()
        self.redraw_soon()
        if steps:
            self.refresh_editor()
        else:
            self.refresh_editor_head()

    def load_last_macro(self):
        try:
            m, raw = read_macro_file(LAST_MACRO)
        except Exception:
            return
        linked = raw.get("linked")
        if isinstance(linked, str) and os.path.isfile(os.path.join(MACRO_DIR, os.path.basename(linked))):
            m.linked = os.path.basename(linked)
        m.dirty = bool(m.steps) and (bool(raw.get("dirty")) or not m.linked)
        self.macro = m
        self.apply_macro_settings(m.settings)

    def save_last_macro(self):
        m = self.macro
        try:
            if not m.steps and not m.linked and m.name == "Untitled":
                if os.path.exists(LAST_MACRO):
                    os.remove(LAST_MACRO)
                return
            m.settings = self.read_macro_settings()
            write_macro_file(m, LAST_MACRO, {"linked": m.linked, "dirty": m.dirty})
        except Exception as e:
            log_error(f"couldn't keep the working macro: {type(e).__name__}: {e}")

    def rescue_macro(self):
        """The working macro is about to be replaced. If it has unsaved work, keep it in the library first.
        Returns the name it was kept under, or None."""
        m = self.macro
        if not (m.steps and m.dirty):
            return None
        stamp = time.strftime("%m-%d %H.%M.%S")
        name = f"Recording {stamp}" if (not m.linked and m.name == "Untitled") else f"{m.name} (old {stamp})"
        try:
            keep = Macro(name, m.steps, m.settings)
            write_macro_file(keep, os.path.join(MACRO_DIR, unique_filename(name)))
            return name
        except Exception as e:
            log_error(f"couldn't keep the old macro: {type(e).__name__}: {e}")
            return None

    def set_macro(self, m):
        """Make m the working macro. Unsaved work in the old one is kept in the library. Returns the kept name."""
        kept = self.rescue_macro() if m is not self.macro else None
        self.macro = m
        self.apply_macro_settings(m.settings)
        self._macro_pending = True
        self.queue_save()
        self.redraw_soon()
        self.refresh_editor()
        self.refresh_library()
        return kept

    def version_label(self, view=None):
        """The version badge in the footer: which menu you are on and the version it is running."""
        return f"{(view or self.view).upper()}  ·  v{__version__}"

    _foot_room = None  # width available for the footer text beside the version badge (set while painting)

    def foot_fit(self, txt, room=None):
        """Cut footer text with an ellipsis so it never runs into the version badge."""
        room = self._foot_room if room is None else room
        if room is None or self.text_w(txt, "small") <= room:
            return txt
        lo, hi = 0, len(txt)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.text_w(txt[:mid].rstrip() + "…", "small") <= room:
                lo = mid
            else:
                hi = mid - 1
        return txt[:lo].rstrip() + "…"

    def fit_stats(self, *parts):
        """Join status parts with dots, dropping the last ones until it fits beside the version number."""
        room = self.DW - 2 * self.PAD - self.text_w(self.version_label(), "small") - 24
        parts = list(parts)
        while len(parts) > 1 and self.text_w("  ·  ".join(parts), "small") > room:
            parts.pop()
        return "  ·  ".join(parts)

    def busy_with_macro(self):
        if self.recorder or self.player:
            self.say("Stop recording / playing first")
            return True
        return False

    # ---- recording
    def start_recording(self):
        if self.busy():
            return
        V = self.v
        r = MacroRecorder(V["m_moves"].get(), V["m_keys"].get(), V["m_wheel"].get(), self.hotkey_vks())
        r.start()
        r.ready.wait(0.5)
        if r.mode is None:
            r.stop()
            log_error(f"recorder couldn't start: {r.error or 'no reply'}")
            self.say("Couldn't start recording (see error.log)")
            return
        if r.error:
            log_error(f"recorder: {r.error} - recording by polling instead (no scroll wheel)")
        self.recorder = r
        self.rec_t0 = time.perf_counter()
        self.hide_windows()
        self.refresh_buttons()

    def stop_recording(self):
        r, self.recorder = self.recorder, None
        if r is None:
            return
        r.stop()
        r.join(1.0)
        steps = r.steps()
        self.show_windows()
        if not steps:
            self.say("Nothing was recorded")
        else:
            m = Macro("Untitled", steps, self.read_macro_settings())
            m.dirty = True
            kept = self.set_macro(m)
            self.say(f"RECORDED  ·  {len(steps):,} steps  ·  " + ("old one saved" if kept else fmt_len(m.duration())))
        self.refresh_buttons()

    # ---- playback
    def play_checks(self):
        """The refusals before a playback (START LATER runs them up front too). Returns the settings, or None."""
        m, g = self.macro, self.guard
        if not m.steps:
            self.say("Nothing to play  ·  record something first")
            return None
        cfg = self.read_macro_settings()
        if g is not None and self.v["fs_corner"].get():
            try:
                for st in m.steps:  # a macro that reaches the kill corner would close OverClock
                    k = st[1]
                    pos = st[2:4] if k == "move" else st[3:5] if k in ("mdown", "mup") else st[4:6] if k == "wheel" else None
                    if pos and g.in_zone(pos[0], pos[1]):
                        self.say("Macro reaches the kill corner  ·  CORNER off?")
                        return None
            except Exception:
                pass
        return cfg

    def start_playback(self):
        if self.busy():
            return
        cfg = self.play_checks()
        if cfg is None:
            return
        m, g = self.macro, self.guard
        corner = self.v["fs_corner"].get()
        p = MacroPlayer(m.steps, cfg["speed"], cfg["repeat"], cfg["count"], cfg["gap"], self.hotkey_vks())
        if g is not None and corner:  # the corner kill only: a macro may switch apps and open things
            try:
                g.arm(p.stop_event, True, False, False)
                g.before_kill = p.release_all   # let go of any held key / button before the corner closes us
            except Exception as e:
                log_error(f"guard arm failed: {type(e).__name__}: {e}")
        self.guard_handled = True
        self.player = p
        self._play_t0 = time.perf_counter()
        p.start()
        self.hide_windows()
        self.refresh_buttons()

    def end_playback(self):
        p, self.player = self.player, None
        if p is None:
            return
        p.release_all()
        if self.guard is not None:
            self.guard.disarm()
            self.guard.before_kill = None
        self.show_windows()
        n = p.loops
        if n:
            self.stats.play_finished(n, time.perf_counter() - self._play_t0)
            self.stats_save_soon()
        self.stats_text = f"{'STOPPED' if p.stop_event.is_set() else 'PLAYED'}  ·  {n} run{'s' if n != 1 else ''}"
        self.refresh_buttons()

    def stop_anything(self):
        if self.recorder:
            self.stop_recording()
        elif self.player:
            self.player.stop_event.set()
        elif self.typer:
            self.typer.stop_event.set()
        elif self.pending:
            self.cancel_pending()
        elif self.worker:
            self.stop()

    # ---- saving, the library
    def save_macro(self):
        m = self.macro
        if not m.steps:
            self.say("Nothing to save yet")
            return
        if m.linked:
            self.save_linked()
            return
        r = self.ask("Save macro", [("name", "Name", "text", "" if m.name == "Untitled" else m.name, None)], ok="SAVE")
        if r and r["name"].strip():
            self.save_as(r["name"])

    def save_linked(self):
        m = self.macro
        try:
            m.settings = self.read_macro_settings()
            write_macro_file(m, os.path.join(MACRO_DIR, m.linked))
        except Exception as e:
            log_error(f"save failed: {type(e).__name__}: {e}")
            self.say("Couldn't save (see error.log)")
            return
        m.dirty = False
        self.after_save(f"SAVED  ·  {m.name}")

    def save_as(self, name):
        m = self.macro
        name = name.strip()[:80] or "Macro"
        try:
            fn = unique_filename(name)
            m.name, m.settings = name, self.read_macro_settings()
            write_macro_file(m, os.path.join(MACRO_DIR, fn))
        except Exception as e:
            log_error(f"save failed: {type(e).__name__}: {e}")
            self.say("Couldn't save (see error.log)")
            return
        m.linked, m.dirty = fn, False
        self.after_save(f"SAVED  ·  {name}")

    def after_save(self, msg):
        self._macro_pending = True
        self.queue_save()
        self.say(msg)
        self.redraw_soon()
        self.refresh_editor_head()
        self.refresh_library()

    def rename_current(self):
        m = self.macro
        r = self.ask("Rename macro", [("name", "Name", "text", m.name, None)], ok="RENAME")
        if not r or not r["name"].strip():
            return
        if m.linked:
            self.lib_rename(m.linked, r["name"])
        else:
            m.name = r["name"].strip()[:80]
            self.macro_changed(steps=False)

    def lib_path(self, fn):
        return os.path.join(MACRO_DIR, os.path.basename(fn))

    def lib_open(self, fn):
        if self.busy_with_macro():
            return
        try:
            m, _raw = read_macro_file(self.lib_path(fn))
        except Exception as e:
            log_error(f"couldn't open {fn}: {e}")
            self.say("Couldn't open that macro")
            return
        m.linked, m.dirty = os.path.basename(fn), False
        kept = self.set_macro(m)
        self.say("OPENED  ·  old one saved" if kept else f"OPENED  ·  {m.name}")

    def lib_new(self):
        if self.busy_with_macro():
            return
        kept = self.set_macro(Macro("Untitled", [], self.read_macro_settings()))
        self.say("New macro  ·  old one saved" if kept else "New macro")

    def lib_rename(self, fn, new):
        new = new.strip()[:80]
        if not new:
            return
        try:
            m, _ = read_macro_file(self.lib_path(fn))
            m.name = new
            nf = fn if safe_name(new) + MACRO_EXT == fn else unique_filename(new)
            write_macro_file(m, self.lib_path(nf))
            if nf != fn:
                os.remove(self.lib_path(fn))
        except Exception as e:
            log_error(f"rename failed: {type(e).__name__}: {e}")
            self.say("Couldn't rename (see error.log)")
            return
        if self.macro.linked == fn:
            self.macro.linked, self.macro.name = nf, new
            self._macro_pending = True
            self.queue_save()
        self.redraw_soon()
        self.refresh_editor_head()
        self.refresh_library()

    def lib_duplicate(self, fn):
        try:
            m, _ = read_macro_file(self.lib_path(fn))
            m.name = f"{m.name} copy"[:80]
            write_macro_file(m, self.lib_path(unique_filename(m.name)))
        except Exception as e:
            log_error(f"duplicate failed: {type(e).__name__}: {e}")
            self.say("Couldn't duplicate (see error.log)")
            return
        self.refresh_library()

    def lib_delete(self, fn):
        try:
            os.remove(self.lib_path(fn))
        except OSError as e:
            log_error(f"delete failed: {e}")
            self.say("Couldn't delete (see error.log)")
            return
        if self.macro.linked == fn:   # it stays open as an unsaved macro
            self.macro.linked = None
            self.macro.dirty = bool(self.macro.steps)
            self._macro_pending = True
            self.queue_save()
            self.redraw_soon()
        self.refresh_editor_head()
        self.refresh_library()

    def lib_import(self, paths):
        ok = bad = 0
        for p in paths:
            try:
                m, _ = read_macro_file(p)
                write_macro_file(m, self.lib_path(unique_filename(m.name)))
                ok += 1
            except Exception as e:
                bad += 1
                log_error(f"import of {p} failed: {e}")
        self.say(f"Imported {ok}" + (f"  ·  {bad} not valid" if bad else ""))
        self.refresh_library()
        return ok, bad

    def lib_export(self, fn, dest):
        try:
            if fn:
                m, _ = read_macro_file(self.lib_path(fn))
            else:
                m = self.macro
            write_macro_file(m, dest)
        except Exception as e:
            log_error(f"export failed: {type(e).__name__}: {e}")
            self.say("Couldn't export (see error.log)")
            return False
        self.say("EXPORTED  ·  " + os.path.basename(dest))
        return True

    # ---- editing the steps (the windows call these; so can tests)
    def push_undo(self):
        m = self.macro
        m.undo.append(list(m.steps))   # steps are never changed in place, so a shallow copy is a true snapshot
        while len(m.undo) > 50 or sum(len(u) for u in m.undo) > 3000000:
            m.undo.pop(0)

    def apply_steps(self, new, select=None):
        self.push_undo()
        self.macro.steps = new
        self._ed_select = select
        self.macro_changed()

    def ed_sel(self):
        try:
            return sorted(int(i) for i in self.ed_list.curselection())
        except Exception:
            return []

    def ed_undo(self):
        m = self.macro
        if not m.undo:
            self.say("Nothing to undo")
            return
        m.steps = m.undo.pop()
        self._ed_select = None
        self.macro_changed()

    def ed_delete(self, idx=None):
        idx = self.ed_sel() if idx is None else sorted(idx)
        if not idx:
            return
        new = delete_steps(self.macro.steps, idx)
        self.apply_steps(new, [min(idx[0], len(new) - 1)] if new else [])

    def ed_move(self, direction, idx=None):
        idx = self.ed_sel() if idx is None else sorted(idx)
        if not idx:
            return
        new, sel = shift_steps(self.macro.steps, idx, direction)
        if sel == idx:
            return
        self.apply_steps(new, sel)

    def ed_remove_moves(self):
        before = len(self.macro.steps)
        new = remove_moves(self.macro.steps)
        if len(new) != before:
            self.apply_steps(new)
        self.say(f"Removed {before - len(new):,} mouse moves")

    def ed_thin(self, every=None):
        if every is None:
            r = self.ask("Thin out mouse moves", [("n", "Keep every Nth move", "int", 2, (2, 1000))], ok="THIN",
                         note="Smooth paths need fewer points than a recording has.")
            if not r:
                return
            every = r["n"]
        before = len(self.macro.steps)
        new = thin_moves(self.macro.steps, every)
        if len(new) != before:
            self.apply_steps(new)
        self.say(f"Removed {before - len(new):,} mouse moves")

    def ed_cap(self, ms=None):
        if ms is None:
            r = self.ask("Cap delays", [("ms", "Longest wait (ms)", "float", 500, (0, 86400000))], ok="CAP",
                         note="Any wait longer than this is shortened to it.")
            if not r:
                return
            ms = r["ms"]
        self.apply_steps(cap_delays(self.macro.steps, ms / 1000.0))

    def ed_set_delays(self, ms=None, idx=None):
        idx = self.ed_sel() if idx is None else sorted(idx)
        if ms is None:
            r = self.ask("Set delays", [("ms", "Wait before each step (ms)", "float", 10, (0, 86400000))], ok="SET",
                         note="Applies to the selected steps, or to every step if none are selected.")
            if not r:
                return
            ms = r["ms"]
        pick = set(idx) if idx else None
        d = round(ms / 1000.0, 4)
        new = [[d] + list(s[1:]) if (pick is None or i in pick) else s for i, s in enumerate(self.macro.steps)]
        self.apply_steps(new, idx or None)

    BTN_OPTS = [("LEFT", "L"), ("RIGHT", "R"), ("MIDDLE", "M"), ("SIDE 1", "X1"), ("SIDE 2", "X2")]

    def step_fields(self, st):
        k = st[1]
        f = [("delay", "Wait before (ms)", "float", round(st[0] * 1000, 1), (0, 86400000))]
        pos = lambda x, y: [("x", "X", "int", x, (-100000, 100000)), ("y", "Y", "int", y, (-100000, 100000))]
        if k == "move":
            f += pos(st[2], st[3])
        elif k in ("mdown", "mup"):
            f += [("btn", "Button", "choice", st[2], self.BTN_OPTS),
                  ("act", "Action", "choice", "DOWN" if k == "mdown" else "UP", ["DOWN", "UP"])] + pos(st[3], st[4])
        elif k == "wheel":
            f += [("notches", "Scroll (notches, - = down)", "float", st[2] / 120.0, (-1000, 1000)),
                  ("dir", "Direction", "choice", "SIDEWAYS" if st[3] else "UP / DOWN", ["UP / DOWN", "SIDEWAYS"])] + pos(st[4], st[5])
        elif k in ("kdown", "kup"):
            f += [("key", "Key", "key", (st[2], st[3], st[4]), None),
                  ("act", "Action", "choice", "DOWN" if k == "kdown" else "UP", ["DOWN", "UP"])]
        return f

    def step_from(self, kind, v):
        """Build a step from form values (None if they don't make a valid step)."""
        d = round(v["delay"] / 1000.0, 4)
        if kind in ("move",):
            st = [d, "move", v["x"], v["y"]]
        elif kind in ("mdown", "mup"):
            st = [d, "mdown" if v["act"] == "DOWN" else "mup", v["btn"], v["x"], v["y"]]
        elif kind == "wheel":
            st = [d, "wheel", int(round(v["notches"] * 120)), 1 if v["dir"] == "SIDEWAYS" else 0, v["x"], v["y"]]
        elif kind in ("kdown", "kup"):
            st = [d, "kdown" if v["act"] == "DOWN" else "kup", v["key"][0], v["key"][1], v["key"][2]]
        else:
            st = [d, "wait"]
        return clean_step(st)

    def ed_edit(self, idx=None):
        idx = self.ed_sel() if idx is None else sorted(idx)
        steps = self.macro.steps
        idx = [i for i in idx if 0 <= i < len(steps)]
        if not idx:
            return
        if len(idx) > 1:
            self.ed_set_delays(idx=idx)
            return
        i = idx[0]
        old = steps[i]
        r = self.ask(f"Edit step {i + 1}", self.step_fields(old), ok="SAVE")
        if not r:
            return
        st = self.step_from(old[1], r)
        if st is None:
            self.say("That isn't a valid step")
            return
        new = list(steps)
        new[i] = st
        self.apply_steps(new, [i])

    def build_insert(self, what, v):
        """The steps for an INSERT form (a click or key press is a press + a release)."""
        d, hold = round(v["delay"] / 1000.0, 4), round(v.get("hold", 50) / 1000.0, 4)
        if what == "click":
            return [clean_step([d, "mdown", v["btn"], v["x"], v["y"]]), clean_step([hold, "mup", v["btn"], v["x"], v["y"]])]
        if what == "key":
            return [clean_step([d, "kdown"] + list(v["key"])), clean_step([hold, "kup"] + list(v["key"]))]
        if what == "move":
            return [clean_step([d, "move", v["x"], v["y"]])]
        if what == "scroll":
            return [clean_step([d, "wheel", int(round(v["notches"] * 120)), 1 if v["dir"] == "SIDEWAYS" else 0, v["x"], v["y"]])]
        return [clean_step([d, "wait"])]

    def ed_insert(self, what=None, values=None, at=None):
        if what is None:
            r = self.ask("Insert", [("what", "Insert a", "choice", "click",
                                     [("CLICK", "click"), ("KEY PRESS", "key"), ("MOVE", "move"),
                                      ("SCROLL", "scroll"), ("WAIT", "wait")])], ok="NEXT")
            if not r:
                return
            what = r["what"]
        if values is None:
            try:
                cx, cy = cursor_pos()
            except Exception:
                cx = cy = 0
            f = [("delay", "Wait before (ms)", "float", 1000 if what == "wait" else 100, (0, 86400000))]
            pos = [("x", "X", "int", cx, (-100000, 100000)), ("y", "Y", "int", cy, (-100000, 100000))]
            if what == "click":
                f += [("btn", "Button", "choice", "L", self.BTN_OPTS)] + pos + [("hold", "Hold for (ms)", "float", 50, (0, 86400000))]
            elif what == "key":
                f += [("key", "Key", "key", (0x41, 30, 0), None), ("hold", "Hold for (ms)", "float", 50, (0, 86400000))]
            elif what == "move":
                f += pos
            elif what == "scroll":
                f += [("notches", "Scroll (notches, - = down)", "float", -1, (-1000, 1000)),
                      ("dir", "Direction", "choice", "UP / DOWN", ["UP / DOWN", "SIDEWAYS"])] + pos
            r = self.ask("Insert " + what, f, ok="INSERT")
            if not r:
                return
            values = r
        new_steps = [s for s in self.build_insert(what, values) if s]
        if not new_steps:
            return
        if at is None:
            sel = self.ed_sel()
            at = sel[-1] + 1 if sel else len(self.macro.steps)
        steps = list(self.macro.steps)
        steps[at:at] = new_steps
        self.apply_steps(steps, list(range(at, at + len(new_steps))))

    # ---- a small form dialog (the editor and the library use it)
    def aux_body(self, win):
        """The glowing frame every extra window sits in. Returns the frame to put things in."""
        shell = tk.Frame(win, bg=BG)
        shell.pack(fill="both", expand=True)
        GlowBorder(shell, self)
        body = tk.Frame(shell, bg=BG)
        body.grid(row=1, column=1, sticky="nsew")
        return body

    def place_aux(self, win, W, H, slot=0):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        rx, ry, rw = self.root.winfo_x(), self.root.winfo_y(), self.root.winfo_width()
        x = rx + rw + self.dpi * 10
        if x + W > sw:
            x = max(rx - W - self.dpi * 10, 0)
        y = max(min(ry + slot * 30 * self.dpi, sh - H - 60 * self.dpi), 0)
        win.geometry(f"{int(W)}x{int(H)}+{int(x)}+{int(y)}")

    def ask(self, title, fields, ok="OK", note=None, parent=None):
        """Show a form and wait for it. fields = [(key, label, kind, value, extra)]; kind is text / int / float /
        choice / key. Returns {key: value}, or None if it was cancelled."""
        was, self.capturing = self.capturing, True   # your hotkeys sit out while a form is open
        if parent is None:
            try:
                parent = self.root.focus_get().winfo_toplevel()   # sit above whichever window you were in
            except Exception:
                parent = self.root
        try:
            if not parent.winfo_viewable():
                parent = self.root
        except tk.TclError:
            parent = self.root
        out, vals, errs = {"v": None}, {}, {}
        cap = {"on": False}
        self.begin_aux()
        try:
            px = self.px
            dlg = tk.Toplevel(self.root)
            dlg.title(title)
            dlg.configure(bg=BG)
            dlg.resizable(False, False)
            dlg.attributes("-topmost", True)
            try:
                dlg.transient(parent)
            except tk.TclError:
                pass
            self.style_titlebar(dlg)
            body = tk.Frame(self.aux_body(dlg), bg=BG)
            body.pack(padx=px(18), pady=px(14))
            row = 0
            if note:
                tk.Label(body, text=note, font=self.f_body, bg=BG, fg=MUTED, justify="left", wraplength=px(340),
                         anchor="w").grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, px(8)))
                row += 1
            first = None
            reg = self.root.register(lambda p: len(p) <= 80)
            for key, label, kind, value, extra in fields:
                tk.Label(body, text=label, font=self.f_small, bg=BG, fg=MUTED, anchor="w").grid(
                    row=row, column=0, sticky="w", pady=px(4), padx=(0, px(14)))
                if kind in ("text", "int", "float"):
                    var = tk.StringVar(value=f"{value:g}" if kind == "float" else str(value))
                    vc = (reg, "%P") if kind == "text" else (self.vc_signed if kind == "int" else self.vc_sdecimal)
                    e = self.entry(body, var, 24 if kind == "text" else 12, vc)
                    e.grid(row=row, column=1, sticky="w", pady=px(4))
                    first = first or e
                    vals[key] = (kind, var, extra)
                elif kind == "choice":
                    opts = [(o, o) if isinstance(o, str) else o for o in extra]
                    var = tk.StringVar(value=value)
                    fr = tk.Frame(body, bg=BG)
                    fr.grid(row=row, column=1, sticky="w", pady=px(4))
                    labs = []
                    for j, (text, val) in enumerate(opts):
                        lb = tk.Label(fr, text=text, font=self.f_small, bg=FIELD, fg=MUTED, padx=px(9), pady=px(3),
                                      cursor="hand2")
                        lb.pack(side="left", padx=(0, px(2)))
                        lb.bind("<Button-1>", lambda ev, v=val, var=var: var.set(v))
                        labs.append((lb, val))
                    self.tickers.append(lambda p, labs=labs, var=var: [
                        lb.configure(bg=color_at(p + 0.6, True), fg="#000000") if var.get() == val
                        else lb.configure(bg=FIELD, fg=MUTED) for lb, val in labs])
                    vals[key] = (kind, var, extra)
                elif kind == "key":
                    state = {"v": tuple(value)}
                    fr = tk.Frame(body, bg=BG)
                    fr.grid(row=row, column=1, sticky="w", pady=px(4))
                    kl = tk.Label(fr, text=vk_name(state["v"][0]), font=self.f_btn, bg=BG, fg=TEXT, width=14, anchor="w")
                    kl.pack(side="left")

                    def start_cap(kl=kl):
                        cap["on"] = True
                        kl.configure(text="press a key...")
                        dlg.focus_force()

                    Btn(fr, self, "CHANGE", start_cap, font=self.f_small, pady=3, padx=10).pack(side="left")
                    vals[key] = (kind, state, kl)
                row += 1
            msg = tk.Label(body, text="", font=self.f_small, bg=BG, fg="#ff1744", anchor="w")
            msg.grid(row=row, column=0, columnspan=2, sticky="w", pady=(px(4), 0))
            row += 1

            def done():
                res = {}
                for key, label, kind, _v, extra in fields:
                    k, var, ex = vals[key]
                    if k == "text":
                        res[key] = var.get().strip()
                    elif k in ("int", "float"):
                        try:
                            n = float(var.get())
                        except ValueError:
                            msg.configure(text=f"Enter a number for '{label}'")
                            return
                        lo, hi = extra if extra else (-1e12, 1e12)
                        n = min(max(n, lo), hi)
                        res[key] = int(round(n)) if k == "int" else n
                    elif k == "choice":
                        res[key] = var.get()
                    else:
                        res[key] = var["v"]
                out["v"] = res
                dlg.destroy()

            brow = tk.Frame(body, bg=BG)
            brow.grid(row=row, column=0, columnspan=2, sticky="e", pady=(px(10), 0))
            Btn(brow, self, "CANCEL", dlg.destroy, font=self.f_small, pady=5, padx=14).pack(side="left", padx=(0, px(6)))
            Btn(brow, self, ok, done, filled=True, font=self.f_small, pady=5, padx=16).pack(side="left")

            def on_key(e):
                if cap["on"]:
                    vk = e.keycode
                    if vk in WIN_VKS or not 1 <= vk <= 254:
                        for k, (kind, state, kl) in vals.items():
                            if kind == "key":
                                kl.configure(text="not allowed")
                        return "break"
                    for k, (kind, state, kl) in vals.items():
                        if kind == "key" and kl.cget("text") in ("press a key...", "not allowed"):
                            try:
                                scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
                            except Exception:
                                scan = 0
                            state["v"] = (vk, scan, 1 if vk in EXT_VKS else 0)
                            kl.configure(text=vk_name(vk))
                    cap["on"] = False
                    return "break"
                if e.keysym == "Escape":
                    dlg.destroy()
                elif e.keysym == "Return":
                    done()

            dlg.bind("<KeyPress>", on_key)
            self.ask_dialog = dlg
            dlg.update_idletasks()
            w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
            host = parent
            x = host.winfo_rootx() + max((host.winfo_width() - w) // 2, 20)
            y = host.winfo_rooty() + max((host.winfo_height() - h) // 3, 20)
            dlg.geometry(f"{w}x{h}+{x}+{y}")
            if first is not None:
                first.focus_set()
                first.select_range(0, "end")
        finally:
            self.end_aux()
        try:
            dlg.grab_set()
            (first or dlg).focus_force()
            self.root.wait_window(dlg)
        except tk.TclError:
            pass
        finally:
            self.capturing = was
            self.ask_dialog = None
        return out["v"]

    # ---- the step editor window
    EDIT_ROWS_MAX = 100000

    def open_editor(self):
        if self.edit_win and self.edit_win.winfo_exists():
            self.edit_win.deiconify()
            self.edit_win.lift()
            self.refresh_editor()
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.edit_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Step editor")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.minsize(px(600), px(380))
            self.style_titlebar(w)
            self.place_aux(w, px(740), px(560), 0)
            w.bind("<Escape>", lambda e: w.destroy())
            body = self.aux_body(w)
            head = tk.Frame(body, bg=BG)
            head.pack(side="top", fill="x", padx=px(14), pady=(px(12), px(6)))
            self.ed_head = tk.Label(head, text="", font=self.f_btn, bg=BG, fg=TEXT, anchor="w")
            self.ed_head.pack(side="left")
            self.ed_flag = tk.Label(head, text="", font=self.f_small, bg=BG, fg="#ff2d95")
            self.ed_flag.pack(side="left", padx=(px(10), 0))
            tk.Label(body, text=f"{'#':>6}  {'WAIT BEFORE':>12}  ACTION", font=self._f("code"), bg=BG, fg=DIM,
                     anchor="w").pack(side="top", fill="x", padx=px(14))
            tools = tk.Frame(body, bg=BG)
            tools.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), px(12)))
            top = tk.Frame(body, bg=BG)
            top.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), 0))
            mid = tk.Frame(body, bg=BG)
            mid.pack(side="top", fill="both", expand=True, padx=px(14), pady=(px(2), 0))
            lb = self.ed_list = tk.Listbox(
                mid, selectmode="extended", font=self._f("code"), bg=FIELD, fg=TEXT, relief="flat", bd=0,
                highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE, activestyle="none",
                selectforeground="#000000", exportselection=False, takefocus=1)
            MiniScroll(mid, self, lb).pack(side="right", fill="y", padx=(px(6), 0))
            lb.pack(side="left", fill="both", expand=True)
            lb.bind("<Double-Button-1>", lambda e: self.ed_edit())
            lb.bind("<Delete>", lambda e: self.ed_delete())
            w.bind("<Control-z>", lambda e: self.ed_undo())
            self.aux_tickers.append(lambda p: lb.configure(selectbackground=color_at(p + 0.6, True)))
            small = dict(font=self.f_small, pady=5, padx=12)
            for i, (text, cmd) in enumerate([("EDIT", self.ed_edit), ("INSERT", self.ed_insert), ("DELETE", self.ed_delete),
                                              ("UP", lambda: self.ed_move(-1)), ("DOWN", lambda: self.ed_move(1)),
                                              ("UNDO", self.ed_undo)]):
                Btn(top, self, text, cmd, offset=0.5 + i * 0.4, **small).pack(side="left", padx=(0, px(6)))
            tk.Label(tools, text="TOOLS", font=self.f_small, bg=BG, fg=DIM).pack(side="left", padx=(0, px(10)))
            for i, (text, cmd) in enumerate([("REMOVE MOVES", self.ed_remove_moves), ("THIN MOVES", self.ed_thin),
                                              ("CAP DELAYS", self.ed_cap), ("SET DELAYS", self.ed_set_delays)]):
                Btn(tools, self, text, cmd, offset=2.4 + i * 0.4, **small).pack(side="left", padx=(0, px(6)))
            self._ed_select = None
            self.refresh_editor()
        finally:
            self.end_aux()

    def refresh_editor_head(self):
        w = self.edit_win
        if not (w and w.winfo_exists()):
            return
        m = self.macro
        self.ed_head.configure(text=f"{m.name}   ·   {len(m.steps):,} steps   ·   {fmt_len(m.duration())}")
        self.ed_flag.configure(text="UNSAVED" if (m.dirty and m.steps) else "")

    def refresh_editor(self):
        w = self.edit_win
        if not (w and w.winfo_exists()):
            return
        lb, m = self.ed_list, self.macro
        jump = self._ed_select is not None
        sel = self._ed_select if jump else [int(i) for i in lb.curselection()]
        self._ed_select = None
        top = lb.yview()[0]
        lb.delete(0, "end")
        n = min(len(m.steps), self.EDIT_ROWS_MAX)
        if n:
            lb.insert("end", *[f"{i + 1:>6}  {s[0] * 1000:>9.1f} ms  {describe_step(s)}" for i, s in enumerate(m.steps[:n])])
        for i in sel:
            if 0 <= i < n:
                lb.selection_set(i)
        if jump and sel:
            lb.see(min(max(sel[0], 0), max(n - 1, 0)))
        else:
            lb.yview_moveto(top)
        self.refresh_editor_head()

    # ---- the library window
    def open_library(self):
        if self.lib_win and self.lib_win.winfo_exists():
            self.lib_win.deiconify()
            self.lib_win.lift()
            self.refresh_library()
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.lib_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Macro library")
            w.configure(bg=BG)
            w.attributes("-topmost", True)
            w.transient(self.root)
            w.minsize(px(560), px(340))
            self.style_titlebar(w)
            self.place_aux(w, px(640), px(470), 1)
            w.bind("<Escape>", lambda e: w.destroy())
            body = self.aux_body(w)
            tk.Label(body, text="Your saved macros", font=self.f_btn, bg=BG, fg=TEXT, anchor="w").pack(
                side="top", fill="x", padx=px(14), pady=(px(12), px(6)))
            tk.Label(body, text=f"  {'NAME':<26}  {'STEPS':>7}  {'LENGTH':>8}  SAVED", font=self._f("code"), bg=BG,
                     fg=DIM, anchor="w").pack(side="top", fill="x", padx=px(14))
            r2 = tk.Frame(body, bg=BG)
            r2.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), px(12)))
            r1 = tk.Frame(body, bg=BG)
            r1.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), 0))
            mid = tk.Frame(body, bg=BG)
            mid.pack(side="top", fill="both", expand=True, padx=px(14), pady=(px(2), 0))
            lb = self.lib_list = tk.Listbox(
                mid, selectmode="browse", font=self._f("code"), bg=FIELD, fg=TEXT, relief="flat", bd=0,
                highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE, activestyle="none",
                selectforeground="#000000", exportselection=False)
            MiniScroll(mid, self, lb).pack(side="right", fill="y", padx=(px(6), 0))
            lb.pack(side="left", fill="both", expand=True)
            lb.bind("<Double-Button-1>", lambda e: self.lib_do("open"))
            self.aux_tickers.append(lambda p: lb.configure(selectbackground=color_at(p + 0.6, True)))
            small = dict(font=self.f_small, pady=5, padx=12)
            for i, (text, key) in enumerate([("OPEN", "open"), ("NEW", "new"), ("SAVE AS", "saveas"),
                                              ("RENAME", "rename"), ("DUPLICATE", "dup"), ("DELETE", "delete")]):
                Btn(r1, self, text, lambda k=key: self.lib_do(k), filled=(key == "open"), offset=0.5 + i * 0.4,
                    **small).pack(side="left", padx=(0, px(6)))
            for i, (text, key) in enumerate([("IMPORT", "import"), ("EXPORT", "export"), ("OPEN FOLDER", "folder")]):
                Btn(r2, self, text, lambda k=key: self.lib_do(k), offset=2.6 + i * 0.4, **small).pack(
                    side="left", padx=(0, px(6)))
            self.refresh_library()
        finally:
            self.end_aux()

    def lib_selected(self):
        try:
            sel = self.lib_list.curselection()
            return self.lib_files[int(sel[0])] if sel else None
        except Exception:
            return None

    def refresh_library(self):
        w = self.lib_win
        if not (w and w.winfo_exists()):
            return
        lb = self.lib_list
        keep = self.lib_selected()
        lb.delete(0, "end")
        self.lib_files = []
        rows = []
        for fn, mt in list_macros():
            info = macro_info(os.path.join(MACRO_DIR, fn))
            when = time.strftime("%b %d %H:%M", time.localtime(mt))
            mark = "> " if fn == self.macro.linked else "  "
            if info:
                rows.append(f"{mark}{info[0][:26]:<26}  {info[1]:>7,}  {fmt_len(info[2]):>8}  {when}")
            else:
                rows.append(f"{mark}{'(unreadable) ' + fn[:12]:<26}  {'':>7}  {'':>8}  {when}")
            self.lib_files.append(fn)
        if rows:
            lb.insert("end", *rows)
        if keep in self.lib_files:
            lb.selection_set(self.lib_files.index(keep))
        elif self.macro.linked in self.lib_files:
            lb.selection_set(self.lib_files.index(self.macro.linked))

    def lib_do(self, what):
        fn = self.lib_selected()
        win = self.lib_win
        if what == "new":
            self.lib_new()
        elif what == "saveas":
            m = self.macro
            if not m.steps:
                self.say("Nothing to save yet")
                return
            r = self.ask("Save macro as", [("name", "Name", "text", "" if m.name == "Untitled" else m.name, None)],
                         ok="SAVE", parent=win)
            if r and r["name"].strip():
                self.save_as(r["name"])
        elif what == "import":
            try:
                from tkinter import filedialog
                paths = filedialog.askopenfilenames(parent=win, title="Import macros",
                                                    filetypes=[("OverClock macros", "*" + MACRO_EXT), ("All files", "*.*")])
            except Exception:
                paths = ()
            if paths:
                self.lib_import(list(paths))
        elif what == "folder":
            try:
                os.makedirs(MACRO_DIR, exist_ok=True)
                os.startfile(MACRO_DIR)
            except Exception as e:
                log_error(f"couldn't open the macros folder: {e}")
        elif what == "export":
            try:
                from tkinter import filedialog
                name = (macro_info(self.lib_path(fn)) or (self.macro.name,))[0] if fn else self.macro.name
                dest = filedialog.asksaveasfilename(parent=win, title="Export macro", defaultextension=MACRO_EXT,
                                                    initialfile=safe_name(name) + MACRO_EXT,
                                                    filetypes=[("OverClock macros", "*" + MACRO_EXT)])
            except Exception:
                dest = ""
            if dest:
                self.lib_export(fn, dest)
        elif fn is None:
            self.say("Pick a macro in the list first")
        elif what == "open":
            self.lib_open(fn)
        elif what == "rename":
            info = macro_info(self.lib_path(fn))
            r = self.ask("Rename macro", [("name", "Name", "text", info[0] if info else fn, None)], ok="RENAME", parent=win)
            if r and r["name"].strip():
                self.lib_rename(fn, r["name"])
        elif what == "dup":
            self.lib_duplicate(fn)
        elif what == "delete":
            info = macro_info(self.lib_path(fn))
            try:
                from tkinter import messagebox as mb
                yes = mb.askyesno(APP_NAME, f"Delete '{info[0] if info else fn}'?\nThis can't be undone.", parent=win)
            except Exception:
                yes = False
            if yes:
                self.lib_delete(fn)

    def aux_windows(self):
        return [w for w in (self.help_win, self.edit_win, self.lib_win, self.prof_win, self.snip_win, self.stats_win,
                            self.tester_win) if w and w.winfo_exists()]

    def ghost(self, on):
        """While recording or playing back, OverClock stays on top but fades and lets clicks pass through it."""
        try:
            self.root.attributes("-alpha", 0.35 if on else 1.0)
        except tk.TclError:
            pass
        try:
            self.root.update_idletasks()
            get_parent, get_long, set_long = user32.GetParent, user32.GetWindowLongW, user32.SetWindowLongW
            get_parent.restype, get_parent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
            get_long.restype, get_long.argtypes = ctypes.c_long, [ctypes.c_void_p, ctypes.c_int]
            set_long.restype, set_long.argtypes = ctypes.c_long, [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
            hwnd = get_parent(self.root.winfo_id())
            ex = get_long(hwnd, -20)                                       # GWL_EXSTYLE
            ex = (ex | 0x80000 | 0x20) if on else (ex & ~0x20)             # LAYERED + TRANSPARENT (click-through)
            set_long(hwnd, -20, ctypes.c_long(ex).value)
        except Exception:
            pass

    def hide_windows(self):
        self.ghost(True)
        for w in self.aux_windows():
            w.withdraw()

    def show_windows(self):
        self.ghost(False)
        self.root.deiconify()
        for w in self.aux_windows():
            w.deiconify()

    # ---- help window: a clickable list of topics on the left, the explanation on the right
    def open_help(self, topic=None):
        if self.help_win and self.help_win.winfo_exists():
            self.help_win.deiconify()
            self.help_win.lift()
            self.help_win.focus_force()
            if topic:
                self.show_topic(topic)
            return
        self.begin_aux()
        try:
            px = self.px
            w = self.help_win = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} - Help")
            w.configure(bg=BG)
            w.resizable(False, False)
            w.transient(self.root)
            w.attributes("-topmost", True)
            self.style_titlebar(w)
            W, H = px(680), px(580)
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            rx, ry, rw = self.root.winfo_x(), self.root.winfo_y(), self.root.winfo_width()
            x = rx + rw + px(10)
            if x + W > sw:  # no room on the right, try the left
                x = max(rx - W - px(10), 0)
            y = max(min(ry, sh - H - px(60)), 0)
            w.geometry(f"{W}x{H}+{x}+{y}")
            w.bind("<Escape>", lambda e: w.destroy())

            shell = tk.Frame(w, bg=BG)
            shell.pack(fill="both", expand=True)
            GlowBorder(shell, self)
            body = tk.Frame(shell, bg=BG)
            body.grid(row=1, column=1, sticky="nsew")

            # topic list (it scrolls, because there are more topics than fit)
            side = self.help_side = tk.Frame(body, bg=BG, width=px(190))
            side.pack(side="left", fill="y")
            side.pack_propagate(False)
            sc = self.help_canvas = tk.Canvas(side, bg=BG, highlightthickness=0, bd=0, width=1, height=1,
                                              yscrollincrement=px(18))
            MiniScroll(side, self, sc).pack(side="right", fill="y", padx=(0, px(3)), pady=px(6))
            sc.pack(side="left", fill="both", expand=True)
            inner = tk.Frame(sc, bg=BG)
            iw = sc.create_window(0, 0, window=inner, anchor="nw")
            sc.bind("<Configure>", lambda e: sc.itemconfigure(iw, width=e.width))
            inner.bind("<Configure>", lambda e: sc.configure(scrollregion=(0, 0, e.width, e.height)))
            w.bind("<MouseWheel>", self.help_wheel)
            self.topic_labels = {}
            for group, topics in HELP_TOPICS:
                tk.Label(inner, text=group, font=self.f_small, bg=BG, fg=DIM, anchor="w").pack(
                    fill="x", padx=px(14), pady=(px(8), px(1)))
                for key, title, _blocks in topics:
                    lb = tk.Label(inner, text=title, font=self.f_body, bg=BG, fg=MUTED, anchor="w",
                                  padx=px(10), pady=px(2), cursor="hand2")
                    lb.pack(fill="x", padx=px(8))
                    lb.bind("<Button-1>", lambda e, k=key: self.show_topic(k))
                    lb.bind("<Enter>", lambda e, k=key: setattr(self, "_hover_topic", k))
                    lb.bind("<Leave>", lambda e: setattr(self, "_hover_topic", None))
                    self.topic_labels[key] = lb
            tk.Frame(body, bg=EDGE, width=1).pack(side="left", fill="y", pady=px(10))

            # explanation
            right = tk.Frame(body, bg=BG)
            right.pack(side="left", fill="both", expand=True, padx=(px(14), px(8)), pady=px(10))
            txt = self.help_text = tk.Text(
                right, wrap="word", bg=BG, fg=TEXT, font=self._f("help"), relief="flat", bd=0,
                highlightthickness=0, padx=px(2), pady=px(2), cursor="arrow", takefocus=0, state="disabled")
            MiniScroll(right, self, txt).pack(side="right", fill="y", padx=(px(6), 0))
            txt.pack(side="left", fill="both", expand=True)
            txt.tag_configure("title", font=self._f("helpt"), spacing3=px(8))
            txt.tag_configure("h", font=self._f("helph"), foreground=MUTED, spacing1=px(6), spacing3=px(3))
            txt.tag_configure("p", spacing3=px(8))
            hang = lambda f, s: px(6) + max(f.measure(s.replace("#", d)) for d in "123456789")
            txt.tag_configure("li", lmargin1=px(6), lmargin2=hang(self._f("help"), "•  "), spacing3=px(4))
            txt.tag_configure("step", lmargin1=px(6), lmargin2=hang(self._f("helph"), "#.  "), spacing3=px(5))
            txt.tag_configure("stepn", font=self._f("helph"), foreground="#00e5d4")
            txt.tag_configure("tip", foreground=MUTED, lmargin1=px(6), lmargin2=hang(self._f("helph"), "TIP  "),
                              spacing1=px(4), spacing3=px(8))
            txt.tag_configure("tipk", font=self._f("helph"), foreground="#39ff14")
            txt.tag_configure("code", font=self._f("code"), foreground="#00e5d4")
            txt.tag_configure("link", foreground="#00e5d4", underline=True, spacing1=px(2), spacing3=px(8))
            self.aux_tickers.append(self.refresh_help)
            self.show_topic(topic if topic in TOPIC_INDEX else self.topic)
        finally:
            self.end_aux()

    def help_wheel(self, e):
        """Mouse wheel over the topic list scrolls it (the explanation scrolls on its own)."""
        s = self.help_side
        if s.winfo_rootx() <= e.x_root < s.winfo_rootx() + s.winfo_width():
            self.help_canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def reveal_topic(self, key):
        """Scroll the topic list so the chosen topic is in view."""
        lb, sc = self.topic_labels.get(key), self.help_canvas
        try:
            sc.update_idletasks()
            total = max(sc.bbox("all")[3], 1)
            top, height = sc.canvasy(0), sc.winfo_height()
            y0, y1 = lb.winfo_y(), lb.winfo_y() + lb.winfo_height()
            if y0 < top + 6:
                sc.yview_moveto(max(y0 - 24, 0) / total)
            elif y1 > top + height - 6:
                sc.yview_moveto(min(y1 + 24 - height, total) / total)
        except Exception:
            pass

    def refresh_help(self, p):
        c = color_at(p + 0.6, True)
        for key, lb in self.topic_labels.items():
            if key == self.topic:
                lb.configure(bg=c, fg="#000000")
            elif key == self._hover_topic:
                lb.configure(bg=FIELD_HI, fg=TEXT)
            else:
                lb.configure(bg=BG, fg=MUTED)
        self.help_text.tag_configure("title", foreground=color_at(p, True))

    def rich(self, t, text, *tags):
        """Insert text, showing anything between `backticks` as code."""
        for i, part in enumerate(text.split("`")):
            if part:
                t.insert("end", part, tags + (("code",) if i % 2 else ()))

    def open_url(self, url):
        """Open a web link in the default browser (only ordinary http/https links)."""
        if not str(url).lower().startswith(("https://", "http://")):
            return
        try:
            import webbrowser
            opened = bool(webbrowser.open(url))
        except Exception as e:
            log_error(f"open_url failed: {e!r}")
            opened = False
        if not opened:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(url)
            except Exception:
                pass
            self.say("Couldn't open a browser · link copied")
            return
        w = self.help_win  # the help window stays on top of everything, which would hide the browser, so step aside
        try:
            if w and w.winfo_exists():
                w.attributes("-topmost", False)
                w.lower()
                w.bind("<FocusIn>", lambda e, w=w: w.attributes("-topmost", True))
        except Exception:
            pass

    def show_topic(self, key):
        self.topic = key
        title, blocks = TOPIC_INDEX[key]
        t = self.help_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", title + "\n", "title")
        n_links = 0
        for kind, val in blocks:
            if kind == "h":
                t.insert("end", val.upper() + "\n", "h")
            elif kind == "p":
                self.rich(t, val + "\n", "p")
            elif kind == "li":
                for item in val:
                    t.insert("end", "•  ", "li")
                    self.rich(t, item + "\n", "li")
            elif kind == "steps":
                for i, item in enumerate(val, 1):
                    t.insert("end", f"{i}.  ", ("step", "stepn"))
                    self.rich(t, item + "\n", "step")
            elif kind == "tip":
                t.insert("end", "TIP  ", ("tip", "tipk"))
                self.rich(t, val + "\n", "tip")
            elif kind == "link":
                label, url = val
                tag = f"lnk{n_links}"
                n_links += 1
                t.insert("end", label, ("link", tag))
                t.insert("end", "\n", "link")
                t.tag_bind(tag, "<Button-1>", lambda e, u=url: self.open_url(u))
                t.tag_bind(tag, "<Enter>", lambda e, tg=tag: (t.configure(cursor="hand2"),
                                                              t.tag_configure(tg, foreground="#ffffff")))
                t.tag_bind(tag, "<Leave>", lambda e, tg=tag: (t.configure(cursor="arrow"),
                                                              t.tag_configure(tg, foreground="#00e5d4")))
        t.configure(state="disabled")
        t.yview_moveto(0)
        self.reveal_topic(key)

    # ---- settings: saved automatically a moment after any change, and on close
    def load_settings(self):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return
        for k, var in self.v.items():  # each setting loads on its own, so one bad value can't block the rest
            try:
                if k in data:
                    var.set(data[k])
            except Exception:
                pass
        for attr in ("hotkey", "hotkey_rec", "hotkey_play"):
            try:
                setattr(self, attr, (int(data[attr][0]), str(data[attr][1])))
            except Exception:
                pass
        try:
            self.zoom = min(max(float(data["zoom"]), ZOOM_MIN), ZOOM_MAX)
        except Exception:
            pass
        try:
            self.saved_pos = (int(data["pos"][0]), int(data["pos"][1]))
        except Exception:
            pass
        try:
            self.saved_size = (int(data["size"][0]), int(data["size"][1]))
        except Exception:
            pass

    def queue_save(self, *_):
        if self._save_job:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(700, self.save_settings)

    def save_settings(self):
        self._save_job = None
        if self._macro_pending:
            self._macro_pending = False
            self.save_last_macro()
        try:
            os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
            data = {k: v.get() for k, v in self.v.items()}
            data["hotkey"] = list(self.hotkey)
            data["hotkey_rec"] = list(self.hotkey_rec)
            data["hotkey_play"] = list(self.hotkey_play)
            data["zoom"] = round(self.zoom, 3)
            if self.root.state() == "normal":
                data["pos"] = [self.root.winfo_x(), self.root.winfo_y()]
                data["size"] = [self.root.winfo_width(), self.root.winfo_height()]
            with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
        except Exception:
            pass

    def restore_geometry(self):
        """Reopen where (and as wide as) you left it, as long as that spot is still on a screen."""
        if not (self.saved_pos or self.saved_size):
            return
        try:
            self.root.update_idletasks()
            nw, nh = self.nat
            left, top, sw, sh = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
            w = nw
            if self.saved_size:
                w = min(max(self.saved_size[0], nw), max(sw - 40, nw))
            geo = f"{w}x{nh}"
            if self.saved_pos:
                x, y = self.saved_pos
                if left - 20 <= x <= left + sw - 120 and top - 5 <= y <= top + sh - 120:
                    geo += f"+{x}+{y}"
            self.root.geometry(geo)
        except Exception:
            pass

    def on_close(self):
        for t in (self.worker, self.recorder, self.player, self.typer):
            if t:
                t.stop_event.set()
        self.pending = None
        self.flush_stats()
        if self.player:
            self.player.release_all()   # nothing stays held down when OverClock closes
        if self.guard is not None:
            self.guard.disarm()
        for job in (self._save_job, self._cfg_job, self._settle_job):
            if job:
                self.root.after_cancel(job)
        self.save_settings()
        ctypes.windll.winmm.timeEndPeriod(1)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
