"""Kiểu lỗi và hàm chuẩn hóa dùng chung cho mọi biểu mẫu."""

import unicodedata


class FormError(Exception):
    """Dữ liệu nhập không hợp lệ. `errors` là từ điển {tên trường: lý do}."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(errors.values()))
        self.errors = errors


def normalize_spaces(text: str) -> str:
    """Bỏ khoảng trắng thừa, và đưa chữ có dấu về một cách mã hóa duy nhất."""
    return unicodedata.normalize("NFC", " ".join(text.split()))


def raise_if_invalid(**checks: str | None) -> None:
    errors = {field: reason for field, reason in checks.items() if reason}
    if errors:
        raise FormError(errors)
