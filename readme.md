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
supported out of the box; add more in `keyboard_layouts.py`.

## Requirements

- Python 3.8+
- `wordfreq` (all platforms)
- `keyboard` and `pywin32` (Windows only, for the live keyboard hook and speech)

```
pip install -r requirements.txt
```

## Usage

**Windows (live):**

```
python lang_sayer.py
```

Type normally. When a word looks like the wrong language you'll hear
*"Wrong language. Did you mean Hebrew?"*. Press `Ctrl+C` to quit.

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

- `--simulate` — read words from stdin instead of hooking the keyboard.
- `--active en|he|ru` — active layout used in simulation mode.
- `--layouts en,he,ru` — which layouts you have installed.
- `--debug` — verbose logging.

Detection tuning (word length, confidence gap) lives in
`WrongLanguageDetector` in `detector.py`.

## Project layout

- `keyboard_layouts.py` — position-based layout maps and transliteration.
- `detector.py` — OS-independent detection engine.
- `lang_sayer.py` — the runnable app (Windows hook + cross-platform simulation).
- `test_detector.py` — tests (`python -m unittest test_detector`).

## License

MIT.
