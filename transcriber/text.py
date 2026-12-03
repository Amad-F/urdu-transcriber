"""Urdu text clean-up.

Whisper often mixes Arabic and Urdu code points for letters that look the same
(Arabic yeh vs Farsi/Urdu yeh, Arabic kaf vs keheh, and so on). They render almost
identically but break search, word counts and WER. `normalize_urdu` maps them to the
standard Urdu forms and tidies spacing; `normalize_for_scoring` goes further and is
only used when comparing a transcript against a reference.
"""

import re
import unicodedata

# Arabic-script look-alikes -> standard Urdu code points
CHAR_MAP = {
    "ي": "ی",  # ARABIC YEH -> FARSI YEH (Urdu choti ye)
    "ى": "ی",  # ALEF MAKSURA -> FARSI YEH
    "ك": "ک",  # ARABIC KAF -> KEHEH
    "ه": "ہ",  # ARABIC HEH -> HEH GOAL
    "ة": "ۃ",  # TEH MARBUTA -> TEH MARBUTA GOAL
    "ە": "ہ",  # AE -> HEH GOAL
    "ـ": "",  # TATWEEL (decorative stretching)
    "‏": "",  # RIGHT-TO-LEFT MARK
    "‎": "",  # LEFT-TO-RIGHT MARK
    "﻿": "",  # BOM
}

# Precomposed letters that should stay as single code points after NFKD-style splitting
RECOMPOSE = {
    "آ": "آ",  # alef + madda -> alef with madda
    "یٔ": "ئ",  # yeh + hamza above -> yeh with hamza
    "ؤ": "ؤ",  # waw + hamza above -> waw with hamza
    "ۓ": "ۓ",  # yeh barree + hamza above -> yeh barree with hamza
    "ۂ": "ۂ",  # heh goal + hamza above -> heh goal with hamza
}

# Harakat (short-vowel marks). Rarely written in everyday Urdu, and Whisper adds them inconsistently.
DIACRITICS = re.compile("[ً-ْٰٖ-ٟ]")

URDU_PUNCT = {"،": ",", "۔": ".", "؟": "?", "؛": ";"}
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_SPACE_BEFORE_PUNCT = re.compile(r"\s+([،۔؟؛,.!?:;])")
_MULTI_SPACE = re.compile(r"[ \t ]+")


def normalize_urdu(text: str) -> str:
    """Readable normalisation for transcripts: unify letters, drop tatweel, fix spacing. Keeps punctuation."""
    if not text:
        return ""
    for src, dst in CHAR_MAP.items():
        text = text.replace(src, dst)
    for src, dst in RECOMPOSE.items():
        text = text.replace(src, dst)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _MULTI_SPACE.sub(" ", text)
    return text.strip()


def normalize_for_scoring(text: str) -> str:
    """Aggressive normalisation for WER/CER: also removes diacritics and punctuation and unifies digits.

    Without this, a transcript can be penalised for writing ۔ instead of . or for an optional zabar.
    """
    text = normalize_urdu(text)
    text = DIACRITICS.sub("", text)
    text = text.translate(DIGITS)
    for src, dst in URDU_PUNCT.items():
        text = text.replace(src, dst)
    text = "".join(" " if unicodedata.category(ch).startswith("P") else ch for ch in text)
    return " ".join(text.lower().split())
