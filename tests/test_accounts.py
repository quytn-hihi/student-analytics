import pytest

from app.accounts import rules
from app.common import validation


def test_hash_is_salted_and_verifiable():
    first, second = rules.hash_password("matkhau123"), rules.hash_password("matkhau123")
    assert first != second
    assert "matkhau123" not in first
    assert rules.verify_password(first, "matkhau123")
    assert not rules.verify_password(first, "matkhau124")
    assert not rules.verify_password("khong-phai-hash", "matkhau123")


@pytest.mark.parametrize("text", ["abc", "nguyen.van_a", "gv01", "a" * 30])
def test_valid_usernames(text):
    assert rules.check_username(text) is None


@pytest.mark.parametrize("text", ["", "ab", "a" * 31, "có dấu", "a b c", "abc\n", "a@b.c"])
def test_invalid_usernames(text):
    assert rules.check_username(text)


def test_normalize():
    assert rules.normalize_username("  GV01 ") == "gv01"
    assert validation.normalize_spaces("  Nguyễn   Văn A ") == "Nguyễn Văn A"


@pytest.mark.parametrize("text", ["", "abc", "a@b", "a b@c.vn", "@c.vn"])
def test_invalid_emails(text):
    assert rules.check_email(text)


def test_password_rules():
    assert rules.check_new_password("1234567")
    assert rules.check_new_password("x" * 129)
    assert rules.check_new_password("12345678") is None
    assert rules.check_confirmation("12345678", "12345679")
    assert rules.check_confirmation("12345678", "12345678") is None


def test_form_error_lists_every_field():
    with pytest.raises(validation.FormError) as error:
        validation.raise_if_invalid(a="sai a", b=None, c="sai c")
    assert error.value.errors == {"a": "sai a", "c": "sai c"}
