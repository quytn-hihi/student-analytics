"""Quy tắc về tài khoản: chuẩn hóa, kiểm tra dữ liệu nhập và băm mật khẩu."""

import re
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD = 8
MAX_PASSWORD = 128

_USERNAME = re.compile(r"[a-z0-9._]{3,30}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

_hasher = PasswordHasher()


@dataclass(frozen=True)
class User:
    id: int
    username: str
    full_name: str
    email: str
    department: str = ""


class LoginError(Exception):
    """Sai tên đăng nhập hoặc mật khẩu."""


def normalize_username(text: str) -> str:
    return text.strip().lower()


def check_username(username: str) -> str | None:
    if not username:
        return "Nhập tên đăng nhập."
    if not _USERNAME.fullmatch(username):
        return "Dùng 3–30 ký tự: chữ không dấu, số, dấu . hoặc _"
    return None


def check_full_name(full_name: str) -> str | None:
    return None if full_name else "Nhập họ tên."


def check_email(email: str) -> str | None:
    if not email:
        return "Nhập email."
    if not _EMAIL.fullmatch(email):
        return "Email không đúng định dạng, ví dụ: ten@truong.edu.vn."
    return None


def check_new_password(password: str) -> str | None:
    if not password:
        return "Nhập mật khẩu."
    if len(password) < MIN_PASSWORD:
        return f"Mật khẩu cần ít nhất {MIN_PASSWORD} ký tự."
    if len(password) > MAX_PASSWORD:
        return f"Mật khẩu dài tối đa {MAX_PASSWORD} ký tự."
    return None


def check_confirmation(password: str, confirmation: str) -> str | None:
    if not confirmation:
        return "Nhập lại mật khẩu."
    return None if password == confirmation else "Hai mật khẩu không giống nhau."


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
