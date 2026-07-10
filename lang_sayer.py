"""Language Sayer -- warns you when you're typing in the wrong keyboard layout.

On Windows it hooks the keyboard, watches the words you type, checks each one
against the currently active layout, and speaks a warning (via the Windows
Speech API) when it looks like you meant to type in another installed language.

On any OS you can try the detection logic without hooking the keyboard:

    python lang_sayer.py --simulate            # interactive
    echo akuo | python lang_sayer.py --simulate --active en
"""

import argparse
import logging
import platform
import sys
import threading
import time

from detector import WrongLanguageDetector
from keyboard_layouts import WINDOWS_LANG_IDS

logger = logging.getLogger("lang_sayer")

# Word-ending characters.
WORD_SEPARATORS = set(" \t\n\r.,;:!?)('\"")

# Don't repeat the same spoken warning more often than this (seconds).
COOLDOWN_DURATION = 8.0


class Speaker:
    """Speaks text on Windows via SAPI; prints elsewhere."""

    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()
        self._pythoncom = None
        if platform.system() == "Windows":
            try:
                import pythoncom
                from win32com.client import Dispatch

                pythoncom.CoInitialize()
                self._pythoncom = pythoncom
                self._engine = Dispatch("SAPI.SpVoice")
            except Exception as exc:  # pragma: no cover - Windows only
                logger.error("Could not start the speech engine: %s", exc)

    def say(self, text):
        print(text)
        if self._engine is None:
            return
        try:  # pragma: no cover - Windows only
            with self._lock:
                self._engine.Speak(text)
        except Exception as exc:  # pragma: no cover - Windows only
            logger.error("Error while speaking: %s", exc)


class WrongLanguageApp:
    def __init__(self, detector, speaker):
        self.detector = detector
        self.speaker = speaker
        self._word = []
        self._last_warning = ("", 0.0)

    def get_active_layout(self):
        """Return the active layout key ('en'/'he'/'ru') on Windows, else None."""
        if platform.system() != "Windows":
            return None
        import ctypes  # pragma: no cover - Windows only

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        thread_id = user32.GetWindowThreadProcessId(hwnd, 0)
        layout_id = user32.GetKeyboardLayout(thread_id) & 0xFFFF
        return WINDOWS_LANG_IDS.get(layout_id)

    def handle_word(self, word, active_layout):
        """Check one finished word and warn if it looks like the wrong language."""
        if not word or active_layout is None:
            return None
        suggestion = self.detector.check_word(word, active_layout)
        if suggestion is None:
            return None

        now = time.time()
        last_msg, last_time = self._last_warning
        message = suggestion.message()
        if message == last_msg and now - last_time < COOLDOWN_DURATION:
            return suggestion
        self._last_warning = (message, now)

        logger.info(message)
        # Speak a short, spoken-friendly cue rather than the full sentence.
        self.speaker.say(f"Wrong language. Did you mean {suggestion.target_language}?")
        return suggestion

    # --- Windows keyboard hook -------------------------------------------------

    def _on_key(self, event):  # pragma: no cover - Windows only
        import keyboard

        if event.event_type != keyboard.KEY_DOWN:
            return
        name = event.name
        if name is None:
            return
        if len(name) == 1 and name not in WORD_SEPARATORS:
            self._word.append(name)
        elif name in ("space", "enter", "tab") or (len(name) == 1 and name in WORD_SEPARATORS):
            word = "".join(self._word)
            self._word.clear()
            if word:
                self.handle_word(word, self.get_active_layout())
        elif name == "backspace":
            if self._word:
                self._word.pop()

    def run_hook(self):  # pragma: no cover - Windows only
        import keyboard

        logger.info("Language Sayer is running. Type normally; press Ctrl+C to quit.")
        keyboard.hook(self._on_key)
        keyboard.wait()

    # --- Cross-platform simulation --------------------------------------------

    def run_simulation(self, active_layout, stream=None):
        """Read words from *stream* (default stdin) and check each one."""
        stream = stream if stream is not None else sys.stdin
        interactive = stream is sys.stdin and sys.stdin.isatty()
        if interactive:
            print(
                f"Simulation mode (active layout: {active_layout}). "
                "Type words as they'd appear on screen; Ctrl+C to quit."
            )
        for line in stream:
            for word in line.split():
                suggestion = self.handle_word(word, active_layout)
                if suggestion is None and (interactive or word.strip()):
                    print(f"'{word}' looks fine as {active_layout}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Warn when typing in the wrong language.")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging.")
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Run cross-platform: read words from stdin instead of hooking the keyboard.",
    )
    parser.add_argument(
        "--active",
        default="en",
        help="Active layout for --simulate (en, he, ru). Default: en.",
    )
    parser.add_argument(
        "--layouts",
        default="en,he,ru",
        help="Comma-separated installed layouts. Default: en,he,ru.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    layouts = tuple(x.strip() for x in args.layouts.split(",") if x.strip())
    detector = WrongLanguageDetector(installed_layouts=layouts)
    app = WrongLanguageApp(detector, Speaker())

    if args.simulate or platform.system() != "Windows":
        if not args.simulate:
            logger.warning(
                "Keyboard hooking is Windows-only; running in --simulate mode instead."
            )
        app.run_simulation(args.active)
    else:  # pragma: no cover - Windows only
        app.run_hook()


if __name__ == "__main__":
    main()
