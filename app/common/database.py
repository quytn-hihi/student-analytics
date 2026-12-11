"""Kết nối PostgreSQL qua connection pool."""

import logging
import threading
from contextlib import contextmanager
from typing import Callable

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

from app.common.config import ConfigError, get_database_url

log = logging.getLogger(__name__)

CONNECT_TIMEOUT = 10  # giây


class DatabaseError(Exception):
    """Lỗi kết nối. Nội dung lỗi hiển thị được cho người dùng."""


class NotFoundError(DatabaseError):
    """Dòng cần sửa không còn, hoặc không thuộc giảng viên đang đăng nhập."""

    def __init__(self):
        super().__init__("Dữ liệu này không còn nữa, có thể đã bị xóa ở máy khác.")


def explain(error: Exception) -> str:
    """Đổi lỗi kết nối của psycopg thành câu tiếng Việt có cách xử lý."""
    text = str(error).lower()
    if "password authentication failed" in text:
        return "Sai mật khẩu cơ sở dữ liệu. Hãy kiểm tra DATABASE_URL trong file .env."
    if "tenant or user not found" in text or "tenant/user" in text:
        return "Không tìm thấy dự án Supabase. Hãy kiểm tra mã dự án và máy chủ trong file .env."
    if "resolve" in text or "getaddrinfo" in text or "translate host" in text:
        return (
            "Không tìm thấy máy chủ cơ sở dữ liệu. "
            "Hãy kiểm tra mạng và địa chỉ máy chủ trong file .env."
        )
    return "Không kết nối được cơ sở dữ liệu. Hãy kiểm tra mạng rồi thử lại."


def connection_options(url: str) -> dict:
    options = {
        "row_factory": dict_row,
        "connect_timeout": CONNECT_TIMEOUT,
        # Pooler của Supabase ở cổng 6543 không hỗ trợ prepared statement.
        "prepare_threshold": None,
    }
    if "sslmode" not in conninfo_to_dict(url):
        options["sslmode"] = "require"
    return options


class Database:
    def __init__(self, get_url: Callable[[], str] = get_database_url):
        self._get_url = get_url
        self._pool: ConnectionPool | None = None
        self._lock = threading.Lock()

    def open(self) -> None:
        """Mở kết nối. Gọi lại khi đã mở thì không làm gì."""
        with self._lock:
            if self._pool is not None:
                return
            url = self._read_url()
            options = self._options(url)

            # Thử một kết nối riêng trước: pool chỉ báo hết giờ, không cho biết lý do.
            try:
                with psycopg.connect(url, **options) as conn:
                    row = conn.execute(
                        "select to_regclass('public.users') is not null as ready"
                    ).fetchone()
            except psycopg.Error as error:
                log.error("Không kết nối được cơ sở dữ liệu: %s", error)
                raise DatabaseError(explain(error)) from error

            if not row["ready"]:
                raise DatabaseError(
                    "Cơ sở dữ liệu chưa có bảng. Hãy chạy: python -m app.common.database_setup"
                )

            self._pool = ConnectionPool(
                url,
                kwargs=options,
                min_size=1,
                max_size=4,
                timeout=CONNECT_TIMEOUT,
                check=ConnectionPool.check_connection,
                open=True,
            )

    @contextmanager
    def transaction(self):
        """Mượn một kết nối; commit khi xong, rollback khi có lỗi."""
        self.open()
        try:
            with self._pool.connection() as conn:
                yield conn
        except (psycopg.OperationalError, PoolTimeout) as error:
            log.error("Mất kết nối cơ sở dữ liệu: %s", error)
            raise DatabaseError(explain(error)) from error

    def close(self) -> None:
        with self._lock:
            if self._pool is not None:
                self._pool.close(timeout=2)
                self._pool = None

    def _read_url(self) -> str:
        try:
            return self._get_url()
        except ConfigError as error:
            raise DatabaseError(str(error)) from error

    @staticmethod
    def _options(url: str) -> dict:
        try:
            return connection_options(url)
        except psycopg.ProgrammingError as error:
            raise DatabaseError(
                "DATABASE_URL trong file .env sai định dạng. "
                "Nếu mật khẩu có ký tự đặc biệt thì phải mã hóa URL, ví dụ @ thành %40."
            ) from error
