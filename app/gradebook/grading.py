"""Quy tắc điểm: đọc điểm nhập vào, tính tổng kết, quy đổi điểm chữ.

Chỉ dùng Decimal với ROUND_HALF_UP. Không dùng float hay round(), vì
round(8.45, 1) ra 8.4 thay vì 8.5.
"""

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Mapping, NamedTuple

MAX_SCORE = Decimal(10)
_ONE_DECIMAL = Decimal("0.1")
_NUMBER = re.compile(r"-?([0-9]+\.?[0-9]*|\.[0-9]+)")

INCOMPLETE = "Chưa đủ điểm"


class Component(NamedTuple):
    """Một cột điểm thành phần."""

    key: str  # tên cột trong bảng enrollments; trọng số là weight_<key> trong courses
    label: str


COMPONENTS = (
    Component("attendance", "Chuyên cần"),
    Component("homework", "Bài tập"),
    Component("midterm", "Giữa kỳ"),
    Component("final", "Cuối kỳ"),
)
KEYS = tuple(c.key for c in COMPONENTS)

Weights = Mapping[str, int]


class ScoreError(ValueError):
    """Điểm nhập vào không hợp lệ."""


class ParsedScore(NamedTuple):
    value: Decimal | None  # None là ô trống
    was_rounded: bool


class Grade(NamedTuple):
    letter: str
    gpa: int
    passed: bool

    @property
    def status(self) -> str:
        return "Đạt" if self.passed else "Không đạt"


# Điểm tối thiểu của từng điểm chữ, xét trên điểm tổng kết đã làm tròn
_GRADES = (
    (Decimal("8.5"), Grade("A", 4, True)),
    (Decimal("7.0"), Grade("B", 3, True)),
    (Decimal("5.5"), Grade("C", 2, True)),
    (Decimal("4.0"), Grade("D", 1, True)),
    (Decimal("0.0"), Grade("F", 0, False)),
)


def round_half_up(value: Decimal) -> Decimal:
    return value.quantize(_ONE_DECIMAL, ROUND_HALF_UP)


def parse_score(text: str) -> ParsedScore:
    """Đọc một ô điểm: nhận dấu chấm hoặc phẩy, làm tròn về 1 chữ số thập phân."""
    text = text.strip()
    if not text:
        return ParsedScore(None, False)
    number = text.replace(",", ".")
    if not _NUMBER.fullmatch(number):
        raise ScoreError(f"Giá trị {text} không phải là số")
    value = Decimal(number)
    if value > MAX_SCORE:
        raise ScoreError(f"Giá trị {text} vượt quá thang điểm 10")
    if value < 0:
        raise ScoreError(f"Giá trị {text} nhỏ hơn 0")
    rounded = abs(round_half_up(value))  # abs: -0 thành 0
    return ParsedScore(rounded, rounded != value)


def format_score(value: Decimal | None) -> str:
    return "" if value is None else str(round_half_up(value)).replace(".", ",")


def active_components(weights: Weights) -> list[Component]:
    return [c for c in COMPONENTS if weights[c.key] > 0]


def final_score(scores: Mapping[str, Decimal | None], weights: Weights) -> Decimal | None:
    """Điểm tổng kết đã làm tròn, hoặc None nếu còn thiếu điểm ở cột đang dùng."""
    total = Decimal(0)
    for component in active_components(weights):
        score = scores[component.key]
        if score is None:
            return None
        total += score * weights[component.key]
    return round_half_up(total / 100)


def grade_of(total: Decimal) -> Grade:
    return next(grade for minimum, grade in _GRADES if total >= minimum)
