"""Language Sayer -- warns you when you're typing in the wrong keyboard layout.

On Windows it hooks the keyboard, watches the words you type, checks each one
against the currently active layout, and speaks a warning (via the Windows
Speech API) when it looks like you meant to type in another installed language.
With --fix it also rewrites the mistyped word in place and switches the layout.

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
from keyboard_layouts import primary_language_id, windows_layout_key

logger = logging.getLogger("lang_sayer")

# Word-ending characters.
WORD_SEPARATORS = set(" \t\n\r.,;:!?)('\"")

# Separators after which we won't rewrite text -- Enter often already submitted
# the line (chat, search), so editing it would be too late or wrong.
FIXABLE_SEPARATORS = {" ", "\t"}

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
    def __init__(self, detector, speaker, fix_enabled=False):
        self.detector = detector
        self.speaker = speaker
        self.fix_enabled = fix_enabled
        self._word = []
        self._last_warning = ("", 0.0)
        self.paused = False
        self._suppress = False  # ignore our own synthetic keystrokes while fixing

    def get_active_layout(self):
        """Return the active layout key ('en'/'he'/'ru') on Windows, else None."""
        if platform.system() != "Windows":
            return None
        import ctypes  # pragma: no cover - Windows only

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        thread_id = user32.GetWindowThreadProcessId(hwnd, 0)
        layout_id = user32.GetKeyboardLayout(thread_id) & 0xFFFF
        return windows_layout_key(layout_id)

    @staticmethod
    def plan_correction(typed_word, separator, suggestion):
        """Compute how to rewrite *typed_word* in place, or None if we shouldn't.

        Returns a dict describing the edit: how many characters to delete and
        what text to type in their place. Independent of any OS so it can be
        unit-tested.
        """
        if suggestion is None or separator not in FIXABLE_SEPARATORS:
            return None
        return {
            "backspaces": len(typed_word) + len(separator),  # word + its separator
            "text": suggestion.corrected + separator,
            "target_layout": suggestion.target_layout,
        }

    def handle_word(self, word, active_layout, separator=" "):
        """Check one finished word; warn, and optionally rewrite it in place."""
        if not word or active_layout is None:
            return None
        suggestion = self.detector.check_word(word, active_layout)
        if suggestion is None:
            return None

        now = time.time()
        last_msg, last_time = self._last_warning
        message = suggestion.message()
        throttled = message == last_msg and now - last_time < COOLDOWN_DURATION
        if not throttled:
            self._last_warning = (message, now)
            logger.info(message)
            # Speak a short, spoken-friendly cue rather than the full sentence.
            self.speaker.say(
                f"Wrong language. Did you mean {suggestion.target_language}?"
            )

        if self.fix_enabled:
            plan = self.plan_correction(word, separator, suggestion)
            if plan is not None:
                self.apply_correction(plan)
        return suggestion

    def apply_correction(self, plan):
        """Rewrite the text on screen. On non-Windows, just report the intent."""
        if platform.system() != "Windows":
            print(f"[would fix -> '{plan['text'].strip()}']")
            return
        # Run off the hook thread to avoid re-entrancy with the keyboard library.
        threading.Thread(target=self._apply_correction_windows, args=(plan,),
                         daemon=True).start()

    def _apply_correction_windows(self, plan):  # pragma: no cover - Windows only
        import keyboard

        self._suppress = True
        try:
            for _ in range(plan["backspaces"]):
                keyboard.send("backspace")
            keyboard.write(plan["text"])
            self._switch_layout(plan["target_layout"])
        except Exception as exc:
            logger.error("Could not apply correction: %s", exc)
        finally:
            self._suppress = False

    def _switch_layout(self, layout_key):  # pragma: no cover - Windows only
        """Switch the foreground window's keyboard layout to *layout_key*."""
        import ctypes

        primary = primary_language_id(layout_key)
        if primary is None:
            return False
        user32 = ctypes.windll.user32
        count = user32.GetKeyboardLayoutList(0, None)
        layouts = (ctypes.c_void_p * count)()
        user32.GetKeyboardLayoutList(count, layouts)
        WM_INPUTLANGCHANGEREQUEST = 0x0050
        for hkl in layouts:
            if hkl is not None and (hkl & 0x3FF) == primary:
                hwnd = user32.GetForegroundWindow()
                user32.PostMessageW(hwnd, WM_INPUTLANGCHANGEREQUEST, 0, hkl)
                return True
        return False

    # --- Windows keyboard hook -------------------------------------------------

    def _on_key(self, event):  # pragma: no cover - Windows only
        import keyboard

        if self.paused or self._suppress or event.event_type != keyboard.KEY_DOWN:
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
                separator = {"space": " ", "tab": "\t", "enter": "\n"}.get(name, name)
                self.handle_word(word, self.get_active_layout(), separator)
        elif name == "backspace":
            if self._word:
                self._word.pop()

    def _install_hook(self):  # pragma: no cover - Windows only
        import keyboard

        keyboard.hook(self._on_key)

    def run_hook(self):  # pragma: no cover - Windows only
        import keyboard

        logger.info("Language Sayer is running. Type normally; press Ctrl+C to quit.")
        self._install_hook()
        keyboard.wait()

    def run_tray(self):  # pragma: no cover - Windows only
        """Install the keyboard hook and sit in the system tray with a menu."""
        import pystray
        from PIL import Image, ImageDraw

        def make_icon():
            img = Image.new("RGB", (64, 64), "white")
            draw = ImageDraw.Draw(img)
            draw.rectangle((0, 0, 63, 31), fill=(0, 90, 200))    # top: language A
            draw.rectangle((0, 32, 63, 63), fill=(200, 60, 40))  # bottom: language B
            draw.text((20, 8), "A", fill="white")
            draw.text((36, 36), "ש", fill="white")           # Hebrew shin
            return img

        def toggle_pause(icon, item):
            self.paused = not self.paused

        def toggle_fix(icon, item):
            self.fix_enabled = not self.fix_enabled

        def quit_app(icon, item):
            import keyboard

            keyboard.unhook_all()
            icon.stop()

        menu = pystray.Menu(
            pystray.MenuItem(
                "Pause", toggle_pause, checked=lambda item: self.paused
            ),
            pystray.MenuItem(
                "Auto-fix text", toggle_fix, checked=lambda item: self.fix_enabled
            ),
            pystray.MenuItem("Quit", quit_app),
        )
        self._install_hook()
        logger.info("Language Sayer is running in the system tray.")
        pystray.Icon("LanguageSayer", make_icon(), "Language Sayer", menu).run()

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
                suggestion = self.handle_word(word, active_layout, separator=" ")
                if suggestion is None and (interactive or word.strip()):
                    print(f"'{word}' looks fine as {active_layout}.")


def detect_installed_layouts():
    """Return the layout keys installed on this Windows machine, or None."""
    if platform.system() != "Windows":
        return None
    import ctypes  # pragma: no cover - Windows only

    user32 = ctypes.windll.user32
    count = user32.GetKeyboardLayoutList(0, None)
    layouts = (ctypes.c_void_p * count)()
    user32.GetKeyboardLayoutList(count, layouts)
    keys = []
    for hkl in layouts:
        if hkl is None:
            continue
        key = windows_layout_key(hkl & 0xFFFF)
        if key and key not in keys:
            keys.append(key)
    return keys or None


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
        default=None,
        help="Comma-separated installed layouts. Default: auto-detect on Windows, "
        "else en,he,ru.",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Windows: rewrite wrong-language words in place and switch the layout.",
    )
    parser.add_argument(
        "--tray",
        action="store_true",
        help="Windows: run in the background with a system-tray icon (pause/quit).",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help="Windows: register to start silently at login, then exit.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Windows: remove the start-at-login registration, then exit.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    if args.install or args.uninstall:
        import autostart

        try:
            if args.install:
                cmd = autostart.install()
                print(f"Installed. Language Sayer will start at login:\n  {cmd}")
            else:
                removed = autostart.uninstall()
                print("Removed from startup." if removed else "Was not registered.")
        except RuntimeError as exc:
            print(exc)
        return

    if args.layouts:
        layouts = tuple(x.strip() for x in args.layouts.split(",") if x.strip())
    else:
        layouts = tuple(detect_installed_layouts() or ("en", "he", "ru"))
    logger.info("Watching layouts: %s", ", ".join(layouts))
    detector = WrongLanguageDetector(installed_layouts=layouts)
    app = WrongLanguageApp(detector, Speaker(), fix_enabled=args.fix)

    if args.simulate or platform.system() != "Windows":
        if not args.simulate:
            logger.warning(
                "Keyboard hooking is Windows-only; running in --simulate mode instead."
            )
        app.run_simulation(args.active)
    elif args.tray:  # pragma: no cover - Windows only
        app.run_tray()
    else:  # pragma: no cover - Windows only
        app.run_hook()


if __name__ == "__main__":
    main()
