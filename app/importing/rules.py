"""Nhập sinh viên từ file: nhận diện cột, kiểm tra từng dòng, liệt kê lỗi.

Phần đọc file nằm ở app/importing/reader.py.
"""

import re
import unicodedata
from typing import Mapping, NamedTuple

from app.gradebook.gradebook import Gradebook, StudentRow
from app.gradebook.grading import COMPONENTS, KEYS, ScoreError, format_score, parse_score
from app.gradebook.students import check_code, normalize_code
from app.common.validation import normalize_spaces

CODE, NAME = "code", "name"
REQUIRED = (CODE, NAME)
FIELDS = {CODE: "MSSV", NAME: "Họ tên", **{c.key: c.label for c in COMPONENTS}}

# Tên cột thường gặp, đã bỏ dấu và khoảng trắng, bỏ chữ "điểm" ở đầu
_ALIASES = {
    CODE: ("mssv", "msv", "masv", "maso", "masosv", "masinhvien", "masosinhvien", "studentid"),
    NAME: ("hoten", "hovaten", "hotensv", "hotensinhvien", "hovatensinhvien", "tensinhvien",
           "fullname"),
    "attendance": ("chuyencan", "cc"),
    "homework": ("baitap", "bt"),
    "midterm": ("giuaky", "giuaki", "gk", "thigiuaky", "thigiuaki", "kiemtragiuaky"),
    "final": ("cuoiky", "cuoiki", "ck", "thicuoiky", "thicuoiki"),
}
_FIELD_OF = {alias: field for field, aliases in _ALIASES.items() for alias in aliases}

# Dòng tiêu đề có thể nằm dưới vài dòng tên trường, tên lớp
_HEADER_SEARCH_ROWS = 20

ColumnMap = Mapping[str, int | None]  # tên trường -> vị trí cột trong file


class ImportFileError(Exception):
    """Không đọc được file. Nội dung lỗi hiển thị được cho người dùng."""


class FileRow(NamedTuple):
    number: int  # số dòng trong file, đếm từ 1
    cells: tuple[str, ...]

    def cell(self, column: int | None) -> str:
        if column is None or column >= len(self.cells):
            return ""
        return self.cells[column].strip()


class FileData(NamedTuple):
    header: FileRow
    rows: list[FileRow]  # các dòng dữ liệu, đã bỏ dòng trống

    @property
    def column_count(self) -> int:
        return max(len(row.cells) for row in (self.header, *self.rows))


class Issue(NamedTuple):
    number: int
    field: str
    value: str
    reason: str
    is_error: bool = True  # False là cảnh báo, vẫn nhập được

    @property
    def column(self) -> str:
        return FIELDS[self.field]


class Preview(NamedTuple):
    """Kết quả kiểm tra một file. Chỉ được nhập khi không có lỗi."""

    issues: list[Issue]  # lỗi trước, cảnh báo sau
    students: list[StudentRow]

    @property
    def error_count(self) -> int:
        return sum(issue.is_error for issue in self.issues)

    @property
    def can_import(self) -> bool:
        return bool(self.students) and not self.error_count


# ---- Nhận diện cột


def detect_field(header: str) -> str | None:
    """Tên trường ứng với một tiêu đề cột, ví dụ 'Điểm giữa kỳ (20%)' -> 'midterm'."""
    text = re.sub(r"\(.*?\)", "", header.lower().replace("đ", "d"))
    text = unicodedata.normalize("NFD", text)
    text = re.sub(r"[^a-z]", "", "".join(c for c in text if not unicodedata.combining(c)))
    return _FIELD_OF.get(text) or _FIELD_OF.get(text.removeprefix("diem"))


def guess_columns(header: FileRow) -> dict[str, int | None]:
    found: dict[str, int | None] = dict.fromkeys(FIELDS)
    for column, text in enumerate(header.cells):
        field = detect_field(text)
        if field and found[field] is None:
            found[field] = column
    return found


def recognized_count(header: FileRow) -> int:
    return sum(column is not None for column in guess_columns(header).values())


def build_file_data(rows: list[FileRow]) -> FileData:
    """Bỏ dòng trống và tìm dòng tiêu đề."""
    rows = [row for row in rows if any(cell.strip() for cell in row.cells)]
    if not rows:
        raise ImportFileError("File không có dữ liệu.")
    # Nhiều tên cột được nhận ra nhất; không nhận ra gì thì lấy dòng đầu
    position = max(
        range(min(len(rows), _HEADER_SEARCH_ROWS)), key=lambda i: recognized_count(rows[i])
    )
    return FileData(rows[position], rows[position + 1 :])


# ---- Kiểm tra dữ liệu


def check_file(data: FileData, columns: ColumnMap, gradebook: Gradebook) -> Preview:
    issues = _check_columns(data, columns)
    students: list[StudentRow] = []
    first_seen: dict[str, int] = {}
    existing = {row.code for row in gradebook.rows}
    has_code, has_name = columns[CODE] is not None, columns[NAME] is not None

    for row in data.rows:

        def report(field: str, reason: str, is_error: bool = True):
            issues.append(Issue(row.number, field, row.cell(columns[field]), reason, is_error))

        code = normalize_code(row.cell(columns[CODE]))
        name = normalize_spaces(row.cell(columns[NAME]))

        if has_code:
            if not code:
                report(CODE, "MSSV trống")
            elif check_code(code):
                report(CODE, "MSSV phải gồm 2 số, 2 chữ cái, 3 số, ví dụ 23NS083")
            elif code in first_seen:
                report(CODE, f"Trùng MSSV với dòng {first_seen[code]}")
            elif code in existing:
                report(CODE, "Sinh viên này đã có trong môn")
            first_seen.setdefault(code, row.number)

        known_name = gradebook.known_students.get(code)
        if has_name:
            if not name:
                report(NAME, "Họ tên trống")
            elif known_name and known_name.casefold() != name.casefold():
                report(NAME, f"MSSV này đã có ở môn khác với họ tên {known_name}")

        student = StudentRow(code, known_name or name)
        for key in KEYS:
            text = row.cell(columns[key])
            try:
                score = parse_score(text)
            except ScoreError as error:
                report(key, str(error))
                continue
            if score.value is not None and gradebook.weights[key] == 0:
                report(key, f"Cột {FIELDS[key]} đang có trọng số 0%")
            elif score.was_rounded:
                report(key, f"Sẽ được làm tròn thành {format_score(score.value)}", False)
            student.scores[key] = score.value
        students.append(student)

    issues.sort(key=lambda issue: not issue.is_error)  # sắp xếp ổn định: giữ thứ tự dòng
    return Preview(issues, students)


def _check_columns(data: FileData, columns: ColumnMap) -> list[Issue]:
    issues = []
    used: dict[int, str] = {}
    for field, column in columns.items():
        if column is None:
            if field in REQUIRED:
                issues.append(Issue(data.header.number, field, "", "Thiếu cột bắt buộc"))
        elif column in used:
            issues.append(
                Issue(
                    data.header.number,
                    field,
                    data.header.cell(column),
                    f"Cột này đã được chọn cho {FIELDS[used[column]]}",
                )
            )
        else:
            used[column] = field
    return issues
