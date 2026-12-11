"""Ghi file xuất ra đĩa và đặt tên file."""

import re
from pathlib import Path


class ExportError(Exception):
    """Không ghi được file. Nội dung lỗi hiển thị được cho người dùng."""


def write_file(path: Path, content: bytes) -> None:
    try:
        path.write_bytes(content)
    except PermissionError as error:
        raise ExportError(
            f"Không ghi được {path.name}, có thể file đang mở ở chương trình khác."
            " Hãy đóng lại rồi xuất lần nữa."
        ) from error
    except OSError as error:
        raise ExportError(f"Không ghi được {path.name}: {error.strerror}.") from error


def export_name(kind: str, course_code: str, semester: int, start_year: int, suffix: str) -> str:
    """Ví dụ Bang_diem_INS3064_HK1_2026-2027.xlsx."""
    code = re.sub(r'[\\/:*?"<>|\s]+', "-", course_code)
    return f"{kind}_{code}_HK{semester}_{start_year}-{start_year + 1}{suffix}"
