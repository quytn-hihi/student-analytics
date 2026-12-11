"""Quy tắc về sinh viên."""

import re
import unicodedata

_CODE = re.compile(r"[0-9]{2}[A-Z]{2}[0-9]{3}")


def normalize_code(text: str) -> str:
    """23ns 083 thành 23NS083."""
    return "".join(text.split()).upper()


def check_code(code: str) -> str | None:
    if not code:
        return "Nhập MSSV."
    if not _CODE.fullmatch(code):
        return "MSSV gồm 2 số, 2 chữ cái, 3 số, ví dụ 23NS083."
    return None


# Thứ tự chữ cái và dấu thanh tiếng Việt. Có thêm f, j, w, z cho tên nước ngoài.
_LETTERS = {letter: i for i, letter in enumerate("aăâbcdđeêfghijklmnoôơpqrstuưvwxyz")}
# Ngang, huyền, hỏi, ngã, sắc, nặng; ngang là 0
_TONES = {mark: i for i, mark in enumerate("̣̀̉̃́", start=1)}

_SyllableKey = tuple[tuple[int, ...], int]


def _syllable_key(syllable: str) -> _SyllableKey:
    """So chữ cái trước, giống hết chữ cái mới so dấu thanh: Ha, Hà, Hả, Hạ, Hân, Hoa."""
    tone, plain = 0, ""
    for char in unicodedata.normalize("NFD", syllable.lower()):
        if char in _TONES:
            tone = _TONES[char]
        else:
            plain += char
    letters = unicodedata.normalize("NFC", plain)
    # Ký tự lạ xếp sau mọi chữ cái
    return tuple(_LETTERS.get(c, len(_LETTERS) + ord(c)) for c in letters), tone


def name_key(name: str) -> tuple[_SyllableKey, ...]:
    """Khóa xếp danh sách A → Z kiểu Việt Nam: tên trước, rồi tới họ và tên đệm."""
    keys = [_syllable_key(syllable) for syllable in name.split()]
    return (*keys[-1:], *keys[:-1])


def check_name(name: str) -> str | None:
    return None if name else "Nhập họ tên."
