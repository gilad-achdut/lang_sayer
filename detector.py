"""Wrong-language detection engine (OS-independent, fully testable).

Given a word that was typed while a particular keyboard layout was active, this
decides whether the user most likely *meant* to type in a different installed
language -- the classic "I forgot to switch the layout" mistake.

The word is re-interpreted through every other installed layout (see
``keyboard_layouts.transliterate``) and each candidate is scored with word
frequencies. If another layout yields a genuine word while the text is
gibberish in the active layout, that layout is reported as a suggestion.
"""

import logging

from keyboard_layouts import transliterate, language_name

logger = logging.getLogger("lang_sayer.detector")

try:
    from wordfreq import zipf_frequency

    _HAVE_WORDFREQ = True
except ImportError:  # pragma: no cover - exercised only without the dependency
    _HAVE_WORDFREQ = False

    def zipf_frequency(word, lang):
        return 0.0


class Suggestion:
    """A single "you may have meant..." result."""

    def __init__(self, typed, active_layout, target_layout, corrected, score):
        self.typed = typed
        self.active_layout = active_layout
        self.target_layout = target_layout
        self.corrected = corrected
        self.score = score

    @property
    def target_language(self):
        return language_name(self.target_layout)

    @property
    def active_language(self):
        return language_name(self.active_layout)

    def message(self):
        return (
            f"Wrong language? You typed '{self.typed}' on the "
            f"{self.active_language} layout, but that looks like "
            f"{self.target_language}: '{self.corrected}'."
        )

    def __repr__(self):
        return f"<Suggestion {self.typed!r} -> {self.target_layout}:{self.corrected!r}>"


class WrongLanguageDetector:
    def __init__(
        self,
        installed_layouts=("en", "he", "ru"),
        min_length=2,
        min_gap=1.5,
        max_active_score=2.5,
    ):
        """
        installed_layouts: layout keys the user actually has installed.
        min_length:        ignore words shorter than this (too little signal).
        min_gap:           a candidate must beat the active word's score by at
                           least this much (in zipf units) to be reported.
        max_active_score:  only warn when the active word itself is unlikely
                           (i.e. it already looks like gibberish).
        """
        self.installed_layouts = tuple(installed_layouts)
        self.min_length = min_length
        self.min_gap = min_gap
        self.max_active_score = max_active_score
        if not _HAVE_WORDFREQ:
            logger.warning(
                "wordfreq is not installed; wrong-language detection is disabled. "
                "Install it with: pip install wordfreq"
            )

    @property
    def enabled(self):
        return _HAVE_WORDFREQ

    def _score(self, word, layout):
        return zipf_frequency(word.lower(), layout)

    def check_word(self, word, active_layout):
        """Return the best :class:`Suggestion` for *word*, or ``None``.

        A suggestion is returned only when another installed layout turns the
        text into a clearly more plausible word than the active layout does.
        """
        if not _HAVE_WORDFREQ:
            return None
        if active_layout not in self.installed_layouts:
            return None

        cleaned = "".join(ch for ch in word if ch.isalpha())
        if len(cleaned) < self.min_length:
            return None

        active_score = self._score(word, active_layout)
        if active_score > self.max_active_score:
            return None  # the text is a real word as typed -- nothing to warn about

        best = None
        for layout in self.installed_layouts:
            if layout == active_layout:
                continue
            corrected = transliterate(word, active_layout, layout)
            score = self._score(corrected, layout)
            if score - active_score < self.min_gap:
                continue
            if best is None or score > best.score:
                best = Suggestion(word, active_layout, layout, corrected, score)
        return best
