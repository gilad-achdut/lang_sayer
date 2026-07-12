"""Position-based keyboard layout maps.

Every layout is described by the character each *physical* key produces, using
the US-QWERTY key positions as the reference. This lets us take a word that was
typed on one layout, recover the physical keys that were pressed, and see what
those same keys would have produced on another layout.

Only the alphabetic keys matter for language detection, but the surrounding
punctuation keys are included so transliteration is lossless.
"""

# Reference physical keys (US-QWERTY, unshifted), read left-to-right, top-to-bottom.
PHYSICAL = "qwertyuiop[]asdfghjkl;'zxcvbnm,./"

# What each physical key produces on each layout. Each string is aligned
# character-for-character with PHYSICAL above.
LAYOUT_CHARS = {
    "en": "qwertyuiop[]asdfghjkl;'zxcvbnm,./",
    "he": "/'קראטוןםפ][שדגכעיחלךף,זסבהנמצתץ.",
    "ru": "йцукенгшщзхъфывапролджэячсмитьбю.",
}

# Human-readable names, spoken/printed to the user.
LANGUAGE_NAMES = {
    "en": "English",
    "he": "Hebrew",
    "ru": "Russian",
}

# Windows keyboard-layout IDs (low word of GetKeyboardLayout) -> our layout keys.
WINDOWS_LANG_IDS = {
    0x0409: "en",   # English - United States
    0x040D: "he",   # Hebrew
    0x0419: "ru",   # Russian
    0x0809: "en",   # English - United Kingdom
}

# Primary language IDs (low 10 bits of a lang id) -> our layout keys. Used to
# match any regional variant (e.g. every flavour of English) to one of ours.
WINDOWS_PRIMARY_IDS = {
    0x09: "en",
    0x0D: "he",
    0x19: "ru",
}


def windows_layout_key(lang_id):
    """Map a Windows layout id (low word of an HKL) to a layout key, or None."""
    return WINDOWS_LANG_IDS.get(lang_id) or WINDOWS_PRIMARY_IDS.get(lang_id & 0x3FF)


def primary_language_id(layout_key):
    """Representative primary language id for a layout key (for HKL matching)."""
    for pid, key in WINDOWS_PRIMARY_IDS.items():
        if key == layout_key:
            return pid
    return None


# Build char -> physical-key-index tables once, per layout.
_CHAR_TO_INDEX = {
    layout: {ch: i for i, ch in enumerate(chars)}
    for layout, chars in LAYOUT_CHARS.items()
}


def transliterate(word, source_layout, target_layout):
    """Re-interpret *word* (typed on ``source_layout``) as if the same physical
    keys had been pressed on ``target_layout``.

    Characters that don't belong to the source layout (digits, spaces, unknown
    symbols) are passed through unchanged.
    """
    source = _CHAR_TO_INDEX[source_layout]
    target = LAYOUT_CHARS[target_layout]
    out = []
    for ch in word:
        idx = source.get(ch)
        if idx is None and ch.isalpha():
            idx = source.get(ch.lower())
        out.append(target[idx] if idx is not None else ch)
    return "".join(out)


def language_name(layout):
    return LANGUAGE_NAMES.get(layout, layout)
