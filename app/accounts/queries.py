"""Đăng ký, đăng nhập và cập nhật tài khoản trên bảng users."""

from functools import lru_cache

from psycopg.errors import UniqueViolation

from app.accounts.rules import (
    LoginError,
    User,
    check_confirmation,
    check_email,
    check_full_name,
    check_new_password,
    check_username,
    hash_password,
    normalize_username,
    verify_password,
)
from app.common.validation import FormError, normalize_spaces, raise_if_invalid
from app.common.database import Database

_COLUMNS = "id, username, full_name, email, department"


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("khong-phai-mat-khau-that")


def register(
    db: Database,
    full_name: str,
    email: str,
    username: str,
    password: str,
    confirmation: str,
) -> User:
    full_name = normalize_spaces(full_name)
    email = email.strip()
    username = normalize_username(username)
    raise_if_invalid(
        full_name=check_full_name(full_name),
        email=check_email(email),
        username=check_username(username),
        password=check_new_password(password),
        confirmation=check_confirmation(password, confirmation),
    )
    try:
        with db.transaction() as conn:
            row = conn.execute(
                "insert into public.users (username, password_hash, full_name, email)"
                f" values (%s, %s, %s, %s) returning {_COLUMNS}",
                (username, hash_password(password), full_name, email),
            ).fetchone()
    except UniqueViolation as error:
        raise FormError({"username": "Tên đăng nhập này đã có người dùng."}) from error
    return User(**row)


def login(db: Database, username: str, password: str) -> User:
    username = normalize_username(username)
    raise_if_invalid(
        username=None if username else "Nhập tên đăng nhập.",
        password=None if password else "Nhập mật khẩu.",
    )
    with db.transaction() as conn:
        row = conn.execute(
            f"select {_COLUMNS}, password_hash from public.users where username = %s",
            (username,),
        ).fetchone()

    # Không có tài khoản vẫn băm một lần, để thời gian trả lời không tiết lộ
    # tên đăng nhập nào tồn tại.
    password_hash = row.pop("password_hash") if row else _dummy_hash()
    if not verify_password(password_hash, password) or row is None:
        raise LoginError("Tên đăng nhập hoặc mật khẩu không đúng.")
    return User(**row)


def update_profile(
    db: Database, user_id: int, full_name: str, email: str, department: str
) -> User:
    full_name = normalize_spaces(full_name)
    email = email.strip()
    department = normalize_spaces(department)
    raise_if_invalid(full_name=check_full_name(full_name), email=check_email(email))
    with db.transaction() as conn:
        row = conn.execute(
            "update public.users set full_name = %s, email = %s, department = %s"
            f" where id = %s returning {_COLUMNS}",
            (full_name, email, department, user_id),
        ).fetchone()
    return User(**row)


def change_password(
    db: Database, user_id: int, current: str, password: str, confirmation: str
) -> None:
    raise_if_invalid(
        current=None if current else "Nhập mật khẩu hiện tại.",
        password=check_new_password(password),
        confirmation=check_confirmation(password, confirmation),
    )
    with db.transaction() as conn:
        row = conn.execute(
            "select password_hash from public.users where id = %s for update", (user_id,)
        ).fetchone()
        if not verify_password(row["password_hash"], current):
            raise FormError({"current": "Mật khẩu hiện tại không đúng."})
        conn.execute(
            "update public.users set password_hash = %s where id = %s",
            (hash_password(password), user_id),
        )
