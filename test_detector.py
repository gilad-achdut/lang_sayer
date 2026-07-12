"""Tests for the wrong-language detection logic. Run: python -m pytest -q
(or: python test_detector.py). These run on any OS -- no keyboard/Windows."""

import unittest

from detector import Suggestion, WrongLanguageDetector
from keyboard_layouts import transliterate
from lang_sayer import WrongLanguageApp


class TransliterationTests(unittest.TestCase):
    def test_english_keys_spell_hebrew_word(self):
        # Physical keys a,k,u,o -> Hebrew שלום ("shalom").
        self.assertEqual(transliterate("akuo", "en", "he"), "שלום")

    def test_english_keys_spell_russian_word(self):
        # Physical keys for "ghbdtn" -> Russian привет ("hello").
        self.assertEqual(transliterate("ghbdtn", "en", "ru"), "привет")

    def test_roundtrip_is_identity(self):
        word = "hello"
        there = transliterate(word, "en", "he")
        self.assertEqual(transliterate(there, "he", "en"), word)


class DetectorTests(unittest.TestCase):
    def setUp(self):
        self.det = WrongLanguageDetector()
        if not self.det.enabled:
            self.skipTest("wordfreq not installed")

    def test_flags_hebrew_typed_on_english_layout(self):
        s = self.det.check_word("akuo", "en")
        self.assertIsNotNone(s)
        self.assertEqual(s.target_layout, "he")
        self.assertEqual(s.corrected, "שלום")

    def test_flags_russian_typed_on_english_layout(self):
        s = self.det.check_word("ghbdtn", "en")
        self.assertIsNotNone(s)
        self.assertEqual(s.target_layout, "ru")
        self.assertEqual(s.corrected, "привет")

    def test_flags_english_typed_on_hebrew_layout(self):
        # "hello" typed while Hebrew is active produces gibberish Hebrew.
        typed = transliterate("hello", "en", "he")
        s = self.det.check_word(typed, "he")
        self.assertIsNotNone(s)
        self.assertEqual(s.target_layout, "en")
        self.assertEqual(s.corrected, "hello")

    def test_correct_english_is_not_flagged(self):
        self.assertIsNone(self.det.check_word("hello", "en"))

    def test_correct_hebrew_is_not_flagged(self):
        self.assertIsNone(self.det.check_word("שלום", "he"))

    def test_short_words_are_ignored(self):
        self.assertIsNone(self.det.check_word("a", "en"))


class CorrectionPlanTests(unittest.TestCase):
    def _suggestion(self, typed="akuo", target="he", corrected="שלום"):
        return Suggestion(typed, "en", target, corrected, 5.6)

    def test_plan_replaces_word_and_separator(self):
        plan = WrongLanguageApp.plan_correction("akuo", " ", self._suggestion())
        self.assertIsNotNone(plan)
        self.assertEqual(plan["backspaces"], len("akuo") + 1)  # word + space
        self.assertEqual(plan["text"], "שלום ")
        self.assertEqual(plan["target_layout"], "he")

    def test_no_plan_after_enter(self):
        # Enter may already have submitted the line -- too risky to rewrite.
        self.assertIsNone(
            WrongLanguageApp.plan_correction("akuo", "\n", self._suggestion())
        )

    def test_no_plan_without_suggestion(self):
        self.assertIsNone(WrongLanguageApp.plan_correction("hello", " ", None))


if __name__ == "__main__":
    unittest.main()
