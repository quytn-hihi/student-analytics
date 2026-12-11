"""Xuất bảng điểm một môn ra Excel."""

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.cell import Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.gradebook.gradebook import Gradebook
from app.gradebook.grading import INCOMPLETE
from app.gradebook.queries import CourseInfo

_FONT = "Segoe UI"
_LINE = Side(style="thin", color="B8C4C7")
_BORDER = Border(left=_LINE, right=_LINE, top=_LINE, bottom=_LINE)
_HEADER_FILL = PatternFill("solid", fgColor="E1EDEF")
_FAILED_FILL = PatternFill("solid", fgColor="F8D3CF")


def export_gradebook(info: CourseInfo, teacher: str, gradebook: Gradebook) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Bảng điểm"

    _put(sheet.cell(1, 1), "Bảng điểm môn học", bold=True, size=16)
    weights = ", ".join(f"{c.label} {gradebook.weights[c.key]}%" for c in gradebook.active)
    row = 3
    for label, value in (
        ("Năm học", info.year_name),
        ("Học kỳ", info.semester),
        ("Mã môn", info.code),
        ("Tên môn", info.name),
        ("Số tín chỉ", info.credits),
        ("Giảng viên", teacher),
        ("Trọng số", weights),
    ):
        _put(sheet.cell(row, 1), label, bold=True)
        _put(sheet.cell(row, 3), value, align="left")
        row += 1

    header_row = row + 1
    headers = ["STT", "MSSV", "Họ tên"]
    headers += [f"{c.label}\n{gradebook.weights[c.key]}%" for c in gradebook.active]
    headers += ["Tổng kết", "Điểm chữ", "Hệ 4", "Kết quả"]
    for column, text in enumerate(headers, start=1):
        cell = sheet.cell(header_row, column)
        _put(cell, text, bold=True, align="left" if column in (2, 3) else "center", wrap=True)
        cell.fill, cell.border = _HEADER_FILL, _BORDER
    sheet.row_dimensions[header_row].height = 34

    has_failed = False
    for index, student in enumerate(gradebook.rows):
        result = gradebook.result(index)
        values: list[Any] = [index + 1, student.code, student.name]
        values += [student.scores[c.key] for c in gradebook.active]
        if result is None:
            values += [INCOMPLETE, None, None, None]
        else:
            grade = result.grade
            values += [result.total, grade.letter, grade.gpa, grade.status]
        failed = result is not None and not result.grade.passed
        has_failed = has_failed or failed
        first_score, total = 4, 4 + len(gradebook.active)
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(header_row + 1 + index, column)
            _put(cell, value, align="left" if column in (2, 3) else "center")
            cell.border = _BORDER
            if first_score <= column <= total and not isinstance(value, str):
                cell.number_format = "0.0"
            if failed:
                cell.fill = _FAILED_FILL

    if has_failed:
        note_row = header_row + len(gradebook.rows) + 2
        _put(sheet.cell(note_row, 1), "Dòng tô màu là sinh viên không đạt.")

    widths = [6, 12, 30] + [12] * len(gradebook.active) + [15, 10, 8, 13]
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = sheet.cell(header_row + 1, 4)
    sheet.print_title_rows = f"{header_row}:{header_row}"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _put(cell: Cell, value: Any, bold=False, size=11, align=None, wrap=False):
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # tên bắt đầu bằng dấu = không được hiểu thành công thức
    cell.font = Font(name=_FONT, size=size, bold=bold)
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)
