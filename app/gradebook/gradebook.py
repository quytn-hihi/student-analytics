"""Bảng điểm đang soạn của một môn: giữ thay đổi trong bộ nhớ cho tới khi Lưu."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable, NamedTuple

from app.gradebook.grading import (
    KEYS,
    Component,
    Grade,
    ScoreError,
    active_components,
    final_score,
    grade_of,
    parse_score,
)
from app.gradebook.students import check_code, check_name, name_key, normalize_code
from app.common.validation import FormError, normalize_spaces, raise_if_invalid


@dataclass(frozen=True)
class InvalidScore:
    """Ô điểm nhập sai: giữ nguyên chữ đã gõ để giảng viên sửa."""

    text: str
    reason: str


Score = Decimal | None | InvalidScore


@dataclass
class StudentRow:
    code: str
    name: str
    scores: dict[str, Score] = field(default_factory=lambda: dict.fromkeys(KEYS))


class SavedStudent(NamedTuple):
    code: str
    name: str
    scores: tuple[Score, ...]  # theo thứ tự KEYS


class Snapshot(NamedTuple):
    """Nội dung sẽ ghi vào CSDL. So sánh được, để biết có thay đổi hay không."""

    weights: tuple[int, ...]  # theo thứ tự KEYS
    students: tuple[SavedStudent, ...]  # theo thứ tự MSSV

    @property
    def has_scores(self) -> bool:
        return any(score is not None for s in self.students for score in s.scores)


class Result(NamedTuple):
    total: Decimal
    grade: Grade


class Gradebook:
    def __init__(
        self,
        weights: dict[str, int],
        rows: list[StudentRow],
        known_students: dict[str, str] | None = None,
    ):
        """`known_students`: MSSV -> họ tên của sinh viên đang học môn khác của giảng viên."""
        self.weights = dict(weights)
        self.rows = list(rows)  # luôn xếp A → Z theo tên
        self._sort()
        self.known_students = known_students or {}
        self._saved = self.snapshot()

    def copy(self) -> "Gradebook":
        rows = [StudentRow(r.code, r.name, dict(r.scores)) for r in self.rows]
        return Gradebook(self.weights, rows, self.known_students)

    # ---- Trọng số

    @property
    def active(self) -> list[Component]:
        return active_components(self.weights)

    @property
    def weights_locked(self) -> bool:
        """Đã có ít nhất một điểm được lưu thì không đổi trọng số nữa."""
        return self._saved.has_scores

    @property
    def weights_message(self) -> str:
        total = sum(self.weights.values())
        if total < 100:
            return f"Tổng: {total}%, còn thiếu {100 - total}%"
        if total > 100:
            return f"Tổng: {total}%, thừa {total - 100}%"
        return "Tổng: 100%"

    @property
    def weights_valid(self) -> bool:
        return sum(self.weights.values()) == 100

    # ---- Điểm

    def set_score(self, row: int, key: str, text: str) -> None:
        try:
            score = parse_score(text).value
        except ScoreError as error:
            score = InvalidScore(text.strip(), str(error))
        self.rows[row].scores[key] = score

    def result(self, row: int) -> Result | None:
        """Kết quả của một sinh viên; None nếu chưa tính được."""
        scores = self.rows[row].scores
        if not self.weights_valid or any(
            isinstance(scores[c.key], InvalidScore) for c in self.active
        ):
            return None
        total = final_score(scores, self.weights)
        return None if total is None else Result(total, grade_of(total))

    def is_incomplete(self, row: int) -> bool:
        """Còn thiếu điểm ở cột đang dùng, và không có ô nào nhập sai."""
        scores = [self.rows[row].scores[c.key] for c in self.active]
        return (
            self.weights_valid
            and None in scores
            and not any(isinstance(score, InvalidScore) for score in scores)
        )

    @property
    def invalid_count(self) -> int:
        return sum(
            isinstance(row.scores[c.key], InvalidScore) for row in self.rows for c in self.active
        )

    # ---- Sinh viên

    def check_student(self, code: str, name: str, editing: int | None = None) -> tuple[str, str]:
        """Chuẩn hóa và kiểm tra, báo FormError nếu sai. `editing` là dòng đang sửa."""
        code, name = normalize_code(code), normalize_spaces(name)
        raise_if_invalid(code=check_code(code), name=check_name(name))
        for index, row in enumerate(self.rows):
            if row.code == code and index != editing:
                raise FormError({"code": f"MSSV này đã có trong môn (dòng {index + 1})."})
        return code, name

    def locked_name(self, code: str, editing: int | None = None) -> str | None:
        """Họ tên bắt buộc nếu MSSV đã có ở môn khác.

        Sửa một dòng mà giữ nguyên MSSV thì được đổi họ tên; sinh viên đó đổi tên ở mọi môn.
        """
        if editing is not None and self.rows[editing].code == code:
            return None
        return self.known_students.get(code)

    def _sort(self) -> None:
        self.rows.sort(key=lambda row: (name_key(row.name), row.code))

    def add(self, students: list[StudentRow]) -> int:
        """Thêm sinh viên vào đúng thứ tự, trả về dòng đầu tiên trong số vừa thêm."""
        self.rows.extend(students)
        self._sort()
        added = {id(student) for student in students}
        return next((i for i, row in enumerate(self.rows) if id(row) in added), 0)

    def rename(self, row: int, code: str, name: str) -> int:
        """Đổi MSSV, họ tên và xếp lại, trả về vị trí mới của sinh viên."""
        student = self.rows[row]
        student.code, student.name = code, name
        self._sort()
        return next(i for i, other in enumerate(self.rows) if other is student)

    def remove(self, rows: Iterable[int]) -> None:
        for row in sorted(set(rows), reverse=True):
            del self.rows[row]

    # ---- Lưu

    @property
    def problem(self) -> str | None:
        """Lý do chưa được Lưu, hoặc None. Thiếu điểm vẫn được Lưu."""
        if not self.weights_valid:
            return f"Trọng số chưa đúng. {self.weights_message}"
        if count := self.invalid_count:
            return f"Có {count} ô điểm không hợp lệ"
        return None

    def snapshot(self) -> Snapshot:
        """Cột có trọng số 0% được coi là không có điểm."""
        students = (
            SavedStudent(
                row.code,
                row.name,
                tuple(row.scores[key] if self.weights[key] > 0 else None for key in KEYS),
            )
            for row in self.rows
        )
        return Snapshot(
            tuple(self.weights[key] for key in KEYS),
            tuple(sorted(students, key=lambda s: s.code)),
        )

    @property
    def is_dirty(self) -> bool:
        return self.snapshot() != self._saved

    @property
    def all_complete(self) -> bool:
        """Có sinh viên, và mọi sinh viên đều đã có điểm tổng kết."""
        return bool(self.rows) and all(self.result(i) for i in range(len(self.rows)))

    def mark_saved(self, snapshot: Snapshot) -> None:
        self._saved = snapshot
