"""Tìm kiếm và lọc sinh viên trên mọi môn của giảng viên."""

import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from functools import cached_property

from app.courses.rules import format_year
from app.gradebook.grading import INCOMPLETE, format_score, grade_of


def fold(text: str) -> str:
    """Bỏ dấu và chữ hoa, để gõ 'nguyen' tìm được 'Nguyễn'."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


@dataclass(frozen=True)
class SearchRow:
    """Một sinh viên trong một môn."""

    student_code: str
    student_name: str
    course_id: int
    course_code: str
    course_name: str
    start_year: int
    semester: int
    total: Decimal | None  # None khi chưa đủ điểm

    @property
    def course(self) -> str:
        return f"{self.course_code} {self.course_name}"

    @property
    def term(self) -> str:
        return f"Học kỳ {self.semester}, {format_year(self.start_year)}"

    @property
    def total_text(self) -> str:
        return format_score(self.total)

    @property
    def status(self) -> str:
        return INCOMPLETE if self.total is None else grade_of(self.total).status

    @property
    def is_failed(self) -> bool:
        return self.total is not None and not grade_of(self.total).passed

    @cached_property
    def folded(self) -> str:
        return fold(f"{self.student_code} {self.student_name}")


@dataclass(frozen=True)
class Filters:
    """None hoặc chuỗi rỗng là không lọc."""

    start_year: int | None = None
    semester: int | None = None
    course_code: str | None = None
    text: str = ""

    def matches_course(self, row: SearchRow) -> bool:
        """Chỉ xét năm học và học kỳ, dùng để liệt kê các môn chọn được."""
        return self.start_year in (None, row.start_year) and self.semester in (None, row.semester)

    def apply(self, rows: list[SearchRow]) -> list[SearchRow]:
        text = fold(self.text)
        return [
            row
            for row in rows
            if self.matches_course(row)
            and self.course_code in (None, row.course_code)
            and text in row.folded
        ]
