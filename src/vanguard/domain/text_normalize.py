"""Text normalization for Arabic and English alias search. Pure domain."""

from __future__ import annotations

import re
import unicodedata

# Arabic diacritics (harakat) and tatweel
_AR_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_WHITESPACE = re.compile(r"\s+")

_AR_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ة": "ه",
        "ى": "ي",
        "ؤ": "و",
        "ئ": "ي",
    }
)


def normalize_search_text(text: str) -> str:
    """Normalize English and Arabic text for case/diacritic-insensitive matching."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text)
    s = _AR_DIACRITICS.sub("", s)
    s = s.translate(_AR_MAP)
    s = s.casefold().strip()
    return _WHITESPACE.sub(" ", s)
