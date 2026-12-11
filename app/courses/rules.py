"""Quy tắc về năm học, học kỳ và môn học."""

import re
from dataclasses import dataclass, field
from datetime import date

from app.common.validation import FormError

MIN_YEAR, MAX_YEAR = 2000, 2100
MIN_CREDITS, MAX_CREDITS = 1, 20
MAX_CODE = 20

SEMESTERS = (1, 2)

# Nhận cả gạch nối trên bàn phím lẫn gạch ngang –, —
_YEAR = re.compile(r"(\d{4})\s*[-–—]\s*(\d{4})", re.ASCII)


def format_year(start_year: int) -> str:
    return f"{start_year}–{start_year + 1}"


@dataclass(frozen=True)
class AcademicYear:
    id: int
    start_year: int
    semesters: dict[int, int] = field(default_factory=dict)  # số học kỳ -> id

    @property
    def name(self) -> str:
        return format_year(self.start_year)


@dataclass(frozen=True)
class Course:
    id: int
    semester_id: int
    code: str
    name: str
    credits: int
    student_count: int = 0


def parse_year(text: str) -> int:
    """Đổi '2025-2026' thành 2025, báo FormError ở trường 'year' nếu sai."""

    def fail(reason: str):
        raise FormError({"year": reason})

    text = text.strip()
    if not text:
        fail("Nhập năm học, ví dụ 2025–2026.")
    match = _YEAR.fullmatch(text)
    if not match:
        fail("Năm học phải có dạng 2025–2026.")
    start, end = int(match[1]), int(match[2])
    if end != start + 1:
        fail(f"Năm kết thúc phải là {start + 1}.")
    if not MIN_YEAR <= start <= MAX_YEAR:
        fail(f"Năm bắt đầu phải từ {MIN_YEAR} đến {MAX_YEAR}.")
    return start


def suggest_year(existing: list[int], today: date) -> int:
    """Năm tiếp theo năm mới nhất, hoặc năm học hiện tại (bắt đầu từ tháng 8)."""
    if existing:
        return min(max(existing) + 1, MAX_YEAR)
    return today.year if today.month >= 8 else today.year - 1


def normalize_code(text: str) -> str:
    return " ".join(text.split()).upper()


def check_code(code: str) -> str | None:
    if not code:
        return "Nhập mã môn học."
    if len(code) > MAX_CODE:
        return f"Mã môn dài tối đa {MAX_CODE} ký tự."
    return None


def check_name(name: str) -> str | None:
    return None if name else "Nhập tên môn học."


def check_credits(text: str) -> str | None:
    text = text.strip()
    if not text:
        return "Nhập số tín chỉ."
    if not re.fullmatch(r"[0-9]{1,3}", text) or not MIN_CREDITS <= int(text) <= MAX_CREDITS:
        return f"Nhập số nguyên từ {MIN_CREDITS} đến {MAX_CREDITS}."
    return None
