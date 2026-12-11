from decimal import Decimal

import pytest

from app.gradebook.grading import (
    KEYS,
    ScoreError,
    final_score,
    format_score,
    grade_of,
    parse_score,
)

WEIGHTS = dict(zip(KEYS, (10, 20, 20, 50)))


def scores(*texts):
    return {key: parse_score(text).value for key, text in zip(KEYS, texts)}


@pytest.mark.parametrize(
    ("texts", "total", "letter", "gpa", "status"),
    [
        # Các ví dụ ở mục 13 của đặc tả
        (("8", "7", "6,5", "7,2"), "7.1", "B", 3, "Đạt"),
        (("9", "8", "7,5", "8,7"), "8.4", "B", 3, "Đạt"),
        (("10", "9", "8", "8,1"), "8.5", "A", 4, "Đạt"),
        (("5", "4", "3", "3,8"), "3.8", "F", 0, "Không đạt"),
        (("0", "0", "0", "0"), "0.0", "F", 0, "Không đạt"),
        (("10", "10", "10", "10"), "10.0", "A", 4, "Đạt"),
    ],
)
def test_final_score(texts, total, letter, gpa, status):
    value = final_score(scores(*texts), WEIGHTS)
    assert value == Decimal(total)
    grade = grade_of(value)
    assert (grade.letter, grade.gpa, grade.status) == (letter, gpa, status)


def test_missing_score_gives_no_total():
    assert final_score(scores("8", "7", "6,5", ""), WEIGHTS) is None


def test_zero_weight_column_is_ignored():
    weights = dict(zip(KEYS, (0, 0, 40, 60)))
    assert final_score(scores("", "", "5", "10"), weights) == Decimal("8.0")


@pytest.mark.parametrize(
    ("total", "letter"),
    [
        ("10.0", "A"), ("8.5", "A"), ("8.4", "B"), ("7.0", "B"), ("6.9", "C"),
        ("5.5", "C"), ("5.4", "D"), ("4.0", "D"), ("3.9", "F"), ("0.0", "F"),
    ],
)
def test_letter_boundaries(total, letter):
    assert grade_of(Decimal(total)).letter == letter


@pytest.mark.parametrize(
    ("text", "value", "was_rounded"),
    [
        ("8.5", "8.5", False),
        ("8,5", "8.5", False),
        (" 7 ", "7.0", False),
        ("7,25", "7.3", True),
        ("8.45", "8.5", True),
        ("8,44", "8.4", True),
        ("9,96", "10.0", True),
        ("8,50", "8.5", False),
        (",5", "0.5", False),
        ("5,", "5.0", False),
        ("-0", "0.0", False),
        ("10", "10.0", False),
    ],
)
def test_parse_score(text, value, was_rounded):
    parsed = parse_score(text)
    assert (str(parsed.value), parsed.was_rounded) == (value, was_rounded)


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_is_null_not_zero(text):
    assert parse_score(text).value is None


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("11.5", "Giá trị 11.5 vượt quá thang điểm 10"),
        ("10,01", "vượt quá"),
        ("-1", "nhỏ hơn 0"),
        ("-0,01", "nhỏ hơn 0"),
        ("abc", "không phải là số"),
        ("8..5", "không phải là số"),
        ("8 5", "không phải là số"),
        ("1e1", "không phải là số"),
        ("NaN", "không phải là số"),
        ("٨", "không phải là số"),
        (".", "không phải là số"),
    ],
)
def test_parse_score_rejects(text, reason):
    with pytest.raises(ScoreError, match=reason):
        parse_score(text)


def test_format_score_uses_comma():
    assert format_score(Decimal("8.5")) == "8,5"
    assert format_score(Decimal(7)) == "7,0"
    assert format_score(None) == ""
