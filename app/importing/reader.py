"""Đọc file CSV hoặc Excel thành các dòng chữ."""

import csv
import io
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.importing.rules import (
    FileData,
    FileRow,
    ImportFileError,
    build_file_data,
    recognized_count,
)

log = logging.getLogger(__name__)

MAX_ROWS = 20_000
_DELIMITERS = (",", ";", "\t")


def read_file(path: Path) -> FileData:
    suffix = path.suffix.lower()
    if suffix not in (".csv", ".xlsx"):
        raise ImportFileError("Chỉ nhận file .csv hoặc .xlsx.")
    try:
        content = path.read_bytes()
    except PermissionError as error:
        raise ImportFileError(
            "Không mở được file, có thể đang mở ở chương trình khác. Hãy đóng lại rồi thử."
        ) from error
    except OSError as error:
        raise ImportFileError(f"Không mở được file: {error.strerror}.") from error
    return _read_csv(content) if suffix == ".csv" else _read_excel(content)


def _read_csv(content: bytes) -> FileData:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ImportFileError(
            "File CSV không dùng mã hóa UTF-8."
            " Trong Excel, chọn Lưu thành, kiểu CSV UTF-8, rồi nhập lại."
        ) from error

    # Excel tiếng Việt dùng dấu chấm phẩy, vì dấu phẩy là dấu thập phân. Thử từng dấu và
    # lấy cách tách nhận ra nhiều cột nhất.
    options = [_split_csv(text, delimiter) for delimiter in _DELIMITERS]
    return max(options, key=lambda data: (recognized_count(data.header), data.column_count))


def _split_csv(text: str, delimiter: str) -> FileData:
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    try:
        rows = [FileRow(reader.line_num, tuple(cells)) for cells in reader]
    except csv.Error as error:
        raise ImportFileError(f"File CSV bị lỗi ở dòng {reader.line_num}.") from error
    _check_size(len(rows))
    return build_file_data(rows)


def _read_excel(content: bytes) -> FileData:
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as error:  # openpyxl ném nhiều loại lỗi khác nhau với file hỏng
        log.warning("Không đọc được file Excel", exc_info=True)
        raise ImportFileError(
            "Không đọc được file Excel, có thể file bị hỏng hoặc có đặt mật khẩu."
        ) from error

    sheets = []
    for sheet in workbook.worksheets:
        _check_size(sheet.max_row or 0)
        rows = [
            FileRow(number, tuple(_text(value) for value in values))
            for number, values in enumerate(sheet.iter_rows(values_only=True), start=1)
        ]
        try:
            sheets.append(build_file_data(rows))
        except ImportFileError:
            continue  # trang tính trống
    if not sheets:
        raise ImportFileError("File không có dữ liệu.")
    # Trang tính nhận ra nhiều cột nhất; bằng nhau thì lấy trang đứng trước
    return max(sheets, key=lambda data: recognized_count(data.header))


def _check_size(rows: int) -> None:
    if rows > MAX_ROWS:
        raise ImportFileError(f"File có quá nhiều dòng (tối đa {MAX_ROWS:,}).".replace(",", "."))


def _text(value: Any) -> str:
    """Giá trị ô Excel dưới dạng chữ."""
    if value is None:
        return ""
    if isinstance(value, float):
        # Excel lưu 8,3 có thể thành 8.300000000000001
        return format(value, ".10g")
    if isinstance(value, (datetime, date)):
        return value.strftime("%d/%m/%Y")
    return str(value)
