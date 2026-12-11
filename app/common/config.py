"""Đọc cấu hình từ file .env ở thư mục gốc dự án."""

import os
from pathlib import Path

from dotenv import dotenv_values

APP_NAME = "Phân tích kết quả học tập"

ROOT_DIR = Path(__file__).resolve().parents[2]  # app/common/config.py -> thư mục dự án
ENV_FILE = ROOT_DIR / ".env"
# Log để ngoài thư mục dự án, trong thư mục dữ liệu của Windows
_DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / APP_NAME
LOG_FILE = _DATA_DIR / "app.log"


class ConfigError(Exception):
    """Thiếu hoặc sai cấu hình. Nội dung lỗi hiển thị được cho người dùng."""


def get_database_url(env_file: Path = ENV_FILE) -> str:
    """Trả về chuỗi kết nối PostgreSQL, báo ConfigError nếu chưa cấu hình.

    Đọc lại file mỗi lần gọi, nên sửa .env xong không cần mở lại ứng dụng.
    """
    url = dotenv_values(env_file, interpolate=False).get("DATABASE_URL")
    url = (url or os.environ.get("DATABASE_URL", "")).strip()
    if not url:
        raise ConfigError(
            "Chưa có chuỗi kết nối cơ sở dữ liệu. "
            "Hãy tạo file .env ở thư mục dự án, có dòng DATABASE_URL=postgresql://..."
        )
    if not url.startswith(("postgresql://", "postgres://")):
        raise ConfigError("DATABASE_URL trong file .env phải bắt đầu bằng postgresql://")
    if "<" in url or "[YOUR-PASSWORD]" in url:
        raise ConfigError(
            "DATABASE_URL trong file .env còn phần chưa điền. "
            "Hãy thay mã dự án, mật khẩu và máy chủ bằng giá trị thật."
        )
    if ":CHUA_DIEN@" in url:
        raise ConfigError(
            "File .env chưa có mật khẩu cơ sở dữ liệu. Hãy mở file .env, thay CHUA_DIEN"
            " bằng mật khẩu. Ký tự đặc biệt trong mật khẩu phải viết dạng mã hóa,"
            " ví dụ @ thành %40, : thành %3A, / thành %2F, # thành %23, ? thành %3F."
        )
    return url
