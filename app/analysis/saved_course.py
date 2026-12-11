"""Một môn học đúng như đang lưu trong CSDL, dùng cho phân tích và biểu đồ."""

from typing import NamedTuple

from app.courses.rules import format_year
from app.gradebook.grading import Component, active_components
from app.gradebook.gradebook import StudentRow


class MissingScores(NamedTuple):
    code: str
    name: str
    columns: list[str]  # tên các cột còn thiếu điểm


class SavedCourse(NamedTuple):
    id: int
    code: str
    name: str
    credits: int
    start_year: int
    semester: int
    weights: dict[str, int]
    students: list[StudentRow]

    @property
    def term(self) -> str:
        return f"Học kỳ {self.semester}, {format_year(self.start_year)}"

    @property
    def active(self) -> list[Component]:
        return active_components(self.weights)

    @property
    def missing(self) -> list[MissingScores]:
        """Sinh viên chưa đủ điểm ở các cột đang dùng."""
        result = []
        for student in self.students:
            columns = [c.label for c in self.active if student.scores[c.key] is None]
            if columns:
                result.append(MissingScores(student.code, student.name, columns))
        return result

    @property
    def is_complete(self) -> bool:
        """Có sinh viên, và mọi sinh viên đều đủ điểm."""
        return bool(self.students) and not self.missing
