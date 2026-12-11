from datetime import date

import pytest

from app.courses import rules
from app.common.validation import FormError


@pytest.mark.parametrize("text", ["2025-2026", "2025–2026", " 2025 — 2026 "])
def test_parse_year(text):
    assert rules.parse_year(text) == 2025


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "Nhập năm học"),
        ("2025", "dạng"),
        ("2025/2026", "dạng"),
        ("25-26", "dạng"),
        ("2025-20261", "dạng"),
        ("2025-2027", "2026"),
        ("2026-2025", "2027"),
        ("1999-2000", "từ 2000"),
        ("2101-2102", "đến 2100"),
    ],
)
def test_parse_year_rejects(text, reason):
    with pytest.raises(FormError) as error:
        rules.parse_year(text)
    assert reason in error.value.errors["year"]


def test_year_name_round_trips():
    assert rules.parse_year(rules.AcademicYear(1, 2025).name) == 2025


def test_suggest_year():
    assert rules.suggest_year([], date(2026, 7, 31)) == 2025
    assert rules.suggest_year([], date(2026, 8, 1)) == 2026
    assert rules.suggest_year([2024, 2026], date(2026, 12, 7)) == 2027
    assert rules.suggest_year([2100], date(2026, 12, 7)) == 2100


def test_normalize_code():
    assert rules.normalize_code("  it  001 ") == "IT 001"


def test_check_code():
    assert rules.check_code("IT001") is None
    assert rules.check_code("")
    assert rules.check_code("A" * 21)


@pytest.mark.parametrize("text", ["1", " 3 ", "20"])
def test_valid_credits(text):
    assert rules.check_credits(text) is None


@pytest.mark.parametrize("text", ["", "0", "21", "-1", "2.5", "ba", "²", "٣", "9999"])
def test_invalid_credits(text):
    assert rules.check_credits(text)
