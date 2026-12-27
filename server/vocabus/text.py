"""Bước 1 của Matching Logic: làm sạch câu nói."""

import re
import unicodedata



FILLERS = (
    "cho bà hỏi", "cho ông hỏi", "cho tôi hỏi", "cho bác hỏi", "cho cô hỏi",
    "cho chú hỏi", "cho cháu hỏi", "cho em hỏi", "cho mình hỏi", "cho hỏi",
    "cháu ơi", "con ơi", "em ơi", "bạn ơi", "cô ơi", "chú ơi",
    "làm ơn", "với ạ", "à", "ờ", "ừ", "ừm", "ơi", "ạ", "nhỉ", "nhé", "thì",
)
_FILLER_RE = re.compile(
    r"\b(?:" + "|".join(sorted(map(re.escape, FILLERS), key=len, reverse=True)) + r")\b"
)


def normalize(text: str) -> str:
    """Chữ thường, bỏ dấu câu, gộp khoảng trắng. Giữ nguyên dấu tiếng Việt."""

    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def strip_accents(text: str) -> str:
    """"giáp bát" -> "giap bat"."""
    decomposed = unicodedata.normalize("NFD", text)
    without = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return without.replace("đ", "d").replace("Đ", "D")


def remove_fillers(text: str) -> str:
    return " ".join(_FILLER_RE.sub(" ", normalize(text)).split())
