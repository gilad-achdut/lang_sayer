# Language Sayer

Warns you when you're **typing in the wrong keyboard layout** — the classic
mistake in a multi-language Windows setup where you meant to type Hebrew or
Russian but the English layout was still active (so you get gibberish like
`akuo` instead of `שלום`), or vice-versa.

## How it works

When you finish a word, Language Sayer takes the characters you typed, recovers
which *physical keys* were pressed, and re-interprets them through every other
layout you have installed. If those same keys spell a real word in another
language — while the text is gibberish in the active layout — it concludes you
picked the wrong layout and warns you (spoken aloud on Windows via the Speech
API, and printed everywhere).

Word plausibility is scored with [`wordfreq`](https://pypi.org/project/wordfreq/),
so no hand-maintained dictionaries are needed. English, Hebrew, and Russian are
supported out of the box; add more in `keyboard_layouts.py`. On Windows the
layouts you actually have installed are detected automatically.

With `--fix` it goes a step further: it deletes the mistyped word, retypes the
correct one, and switches the keyboard layout — so `akuo` becomes `שלום` and you
carry on typing Hebrew. (To stay safe it only rewrites when a word is ended by a
space or tab, never Enter, since Enter has often already sent the line.)

## Requirements

- Python 3.8+
- `wordfreq` (all platforms)
- `keyboard` and `pywin32` (Windows only, for the live keyboard hook and speech)

```
pip install -r requirements.txt
```

## Usage

**Windows — always-on background (recommended):**

```
python lang_sayer.py --install     # start silently at every login
python lang_sayer.py --tray        # start it now, in the system tray
```

`--install` registers it under your user account (no admin needed) to launch
without a console window at login. `--tray` puts an icon in the system tray with
**Pause**, **Auto-fix text**, and **Quit** — it watches typing in every app until
you quit. `python lang_sayer.py --uninstall` removes it from startup.

To have it auto-correct from the start, add `--fix` (e.g. `--tray --fix`, or edit
the installed command). You can also toggle **Auto-fix text** from the tray menu.

**Windows — foreground (a console window, quit with Ctrl+C):**

```
python lang_sayer.py
```

Either way: type normally, and when a word looks like the wrong language you'll
hear *"Wrong language. Did you mean Hebrew?"*.

**Any OS (try the detection without hooking the keyboard):**

```
python lang_sayer.py --simulate --active en
```

Then type words as they appear on screen. For example, with the English layout
active, typing `akuo` (the keys for Hebrew `שלום`) triggers a warning. You can
also pipe input:

```
echo akuo | python lang_sayer.py --simulate --active en
```

## Options

- `--fix` — Windows: rewrite wrong-language words in place and switch the layout.
- `--tray` — Windows: run in the background with a system-tray icon (pause/quit/auto-fix).
- `--install` / `--uninstall` — Windows: add/remove start-at-login registration.
- `--simulate` — read words from stdin instead of hooking the keyboard.
- `--active en|he|ru` — active layout used in simulation mode.
- `--layouts en,he,ru` — which layouts you have installed (auto-detected on Windows).
- `--debug` — verbose logging.

> Note: the `keyboard` global hook may need the terminal to be run **as
> Administrator** to see keystrokes in elevated apps.

Detection tuning (word length, confidence gap) lives in
`WrongLanguageDetector` in `detector.py`.

## Project layout

- `keyboard_layouts.py` — position-based layout maps and transliteration.
- `detector.py` — OS-independent detection engine.
- `lang_sayer.py` — the runnable app (Windows hook / tray + cross-platform simulation).
- `autostart.py` — start-at-login registration (`--install` / `--uninstall`).
- `test_detector.py` — tests (`python -m unittest test_detector`).

## License

MIT.
