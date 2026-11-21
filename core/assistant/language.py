"""Which language Saathi replies in: the user's profile language, unless they write in Devanagari (then Hindi,
or Marathi when the text has Marathi markers or the profile is Marathi, as both share the script). Hinglish
profiles get English replies (Latin script)."""

from __future__ import annotations

import re
from typing import Final

REPLY_LANGUAGE_OF_PROFILE: Final = {"en": "en", "hi": "hi", "mr": "mr", "hinglish": "en"}
LANGUAGE_NAMES: Final = {"en": "English", "hi": "Hindi", "mr": "Marathi"}

_DEVANAGARI_CHAR: Final = re.compile(r"[\u0900-\u097F]")
_LATIN_LETTER: Final = re.compile(r"[A-Za-z]")
# Words common in Marathi and absent from Hindi (from v1's services/api/src/assistant/language.ts).
_MARATHI_MARKERS: Final = re.compile(r"(आहे|आहेत|माझ[ाेी]|मला|आणि|नाही|काय|झाल[ाेी]|करू|पाहिजे|आम्ही|तुम्ही|कसे|किती|मध्ये|आता)")


def is_devanagari_text(text: str) -> bool:
    """Mostly Devanagari: at least two Devanagari characters and at least 30% of the letters."""
    devanagari = len(_DEVANAGARI_CHAR.findall(text))
    latin = len(_LATIN_LETTER.findall(text))
    return devanagari >= 2 and devanagari * 10 >= (devanagari + latin) * 3


def reply_language(text: str, profile_language: str | None) -> str:
    if is_devanagari_text(text):
        return "mr" if profile_language == "mr" or _MARATHI_MARKERS.search(text) else "hi"
    return REPLY_LANGUAGE_OF_PROFILE.get(profile_language or "en", "en")
