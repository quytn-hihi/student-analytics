from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.analysis import stats
from app.gradebook.gradebook import StudentRow
from app.gradebook.grading import KEYS
from app.common.numbers import format_number, format_percent
from app.analysis.saved_course import SavedCourse

WEIGHTS = dict(zip(KEYS, (10, 20, 20, 50)))


def make_course(*scores, weights=WEIGHTS, semester=1, year=2025):
    """Mỗi phần tử là một điểm chung cho mọi cột, hoặc bộ bốn điểm."""
    students = []
    for i, values in enumerate(scores):
        if not isinstance(values, tuple):
            values = (values,) * 4
        decimals = [None if v is None else Decimal(str(v)) for v in values]
        students.append(StudentRow(f"23NS{i:03}", f"SV {i}", dict(zip(KEYS, decimals))))
    return SavedCourse(1, "IT01", "Môn", 3, year, semester, dict(weights), students)


def test_summary_uses_population_variance():
    s = stats.analyze(make_course(2, 4, 4, 4, 5, 5, 7, 9)).summary
    assert (s.count, s.mean, s.median, s.highest, s.lowest) == (8, 5, 4.5, 9, 2)
    assert s.variance == pytest.approx(4)  # ddof = 1 sẽ ra 4,57
    assert s.std == pytest.approx(2)


def test_totals_are_rounded_half_up_before_statistics():
    # 8,45 phải thành 8,5 (A), không phải 8,4
    analysis = stats.analyze(make_course((10, 9, 8, 8.1)))
    assert analysis.frame["total"].tolist() == [8.5]
    assert analysis.frame["letter"].tolist() == ["A"]


def test_distribution_intervals():
    d = stats.score_distribution(pd.Series([0.0, 0.9, 1.0, 8.9, 9.0, 10.0]))
    assert [x.label for x in d][:2] + [d[-1].label] == ["0–1", "1–2", "9–10"]
    assert [x.count for x in d] == [2, 1, 0, 0, 0, 0, 0, 0, 1, 2]
    assert sum(x.percent for x in d) == pytest.approx(100)


def test_high_and_low_thresholds():
    a = stats.analyze(make_course(8.5, 8.4, 5.5, 5.4))
    assert (a.high.count, a.high.percent) == (1, 25)
    assert (a.low.count, a.low.percent) == (1, 25)


def test_letters_and_pass_rate():
    a = stats.analyze(make_course(9, 8.5, 7, 5.5, 4, 3.9, 0, 10))
    assert [(x.label, x.count) for x in a.letters] == [
        ("A", 3), ("B", 1), ("C", 1), ("D", 1), ("F", 2),
    ]
    assert (a.passed.count, a.passed.percent) == (6, 75)
    assert (a.failed.count, a.failed.percent) == (2, 25)


def test_concentration_numbers():
    c = stats.concentration(pd.Series([2.0, 4, 4, 4, 5, 5, 7, 9]))
    assert c.cv == pytest.approx(40)
    assert c.iqr == pytest.approx(5.5 - 4)
    assert c.within_one_std == pytest.approx(75)  # [3; 7]: bỏ 2 và 9
    assert stats.concentration(pd.Series([7.1, 7.1, 7.1])).within_one_std == 100
    assert stats.concentration(pd.Series([0.0, 0.0])).cv is None


def test_component_means_mark_extremes():
    a = stats.analyze(make_course((9, 8, 5, 6), (10, 8, 6, 6)))
    assert [(c.label, c.mean, c.note) for c in a.components] == [
        ("Chuyên cần", 9.5, "Cao nhất"),
        ("Bài tập", 8, ""),
        ("Giữa kỳ", 5.5, "Thấp nhất"),
        ("Cuối kỳ", 6, ""),
    ]


def test_unused_component_is_left_out():
    weights = dict(zip(KEYS, (0, 20, 30, 50)))
    a = stats.analyze(make_course((None, 8, 5, 6), weights=weights))
    assert a.components[0].mean is None
    assert a.gaps == []


def test_equal_components_have_no_note():
    assert {c.note for c in stats.analyze(make_course(7, 8)).components} == {""}


def test_ranking_shares_ties():
    a = stats.analyze(make_course(7, 9, 8, 8, 6))
    assert a.ranking["rank"].tolist() == [1, 2, 2, 4, 5]
    assert a.ranking["total"].tolist() == [9, 8, 8, 7, 6]


def test_top_ten_keeps_everyone_tied_at_tenth():
    # 9 điểm khác nhau rồi 3 người cùng hạng 10, sau đó là hạng 13
    a = stats.analyze(make_course(*[9.9 - i / 10 for i in range(9)], 8, 8, 8, 7))
    assert len(a.top) == 12
    assert a.top["rank"].tolist() == [*range(1, 10), 10, 10, 10]


def test_bottom_ten_keeps_everyone_tied_at_tenth():
    a = stats.analyze(make_course(*[1 + i / 10 for i in range(9)], 5, 5, 5, 7))
    assert len(a.bottom) == 12
    assert a.bottom["total"].iloc[0] == 1
    assert a.bottom["rank"].iloc[0] == 13


def test_small_class_lists_everyone_once():
    a = stats.analyze(make_course(5, 6))
    assert len(a.top) == len(a.bottom) == 2


def test_outliers_need_ten_students():
    assert stats.analyze(make_course(*[7] * 8, 0)).outliers is None
    found = stats.analyze(make_course(*[7] * 9, 0)).outliers
    assert [(o.code, o.kind) for o in found] == [("23NS009", "Thấp bất thường")]
    assert found[0].z == pytest.approx(-3)


def test_outlier_boundary_is_inclusive():
    # Bốn giá trị 7 và một giá trị 2: z của giá trị lệch đúng bằng −2
    found = stats.analyze(make_course(*[7] * 8, 2, 2)).outliers
    assert len(found) == 2
    assert found[0].z == pytest.approx(-2)


def test_no_outliers_when_everyone_is_equal():
    assert stats.analyze(make_course(*[7] * 12)).outliers == []


def test_gap_of_exactly_four_counts():
    a = stats.analyze(make_course((8.3, 5, 5, 4.3), (8.2, 5, 5, 4.3), (9, 2, 5, 5)))
    assert [(g.code, g.highest, g.lowest, g.difference) for g in a.gaps] == [
        ("23NS002", "Chuyên cần 9,0", "Bài tập 2,0", 7),
        ("23NS000", "Chuyên cần 8,3", "Cuối kỳ 4,3", 4),
    ]


@pytest.mark.parametrize("scores", [[], [(8, 8, 8, None)]])
def test_incomplete_course_is_refused(scores):
    course = make_course(*scores)
    assert not course.is_complete
    with pytest.raises(ValueError):
        stats.analyze(course)


def test_missing_lists_columns():
    course = make_course((8, None, 8, None), 7)
    assert [(m.code, m.columns) for m in course.missing] == [("23NS000", ["Bài tập", "Cuối kỳ"])]


def test_missing_ignores_unused_columns():
    weights = dict(zip(KEYS, (0, 20, 30, 50)))
    assert make_course((None, 8, 8, 8), weights=weights).is_complete


# ---- So sánh


def test_compare_previous_term():
    now = stats.analyze(make_course(9, 8, 7, 3))
    before = stats.analyze(make_course(9, 3, 2, 8, 6))
    rows = {r.label: (r.previous, r.current, r.change) for r in stats.compare(now, before)}
    assert rows == {
        "Tổng số sinh viên": ("5", "4", "Giảm 1"),
        "Điểm trung bình": ("5,60", "6,75", "Tăng 1,15"),
        "Điểm trung vị": ("6,00", "7,50", "Tăng 1,50"),
        "Điểm cao nhất": ("9,0", "9,0", "Không đổi"),
        "Điểm thấp nhất": ("2,0", "3,0", "Tăng 1,0"),
        "Tỷ lệ đạt": ("60,0%", "75,0%", "Tăng 15,0%"),
        "Tỷ lệ không đạt": ("40,0%", "25,0%", "Giảm 15,0%"),
        "Số sinh viên đạt A": ("1", "1", "Không đổi"),
        "Số sinh viên đạt F": ("2", "1", "Giảm 1"),
    }


def test_comparison_tells_better_from_worse():
    strong = stats.analyze(make_course(10, 9, 8, 7, 6))
    weak = stats.analyze(make_course(9, 3, 2, 1))

    def trends(now, before):
        return [r.trend for r in stats.compare(now, before)]

    # Kể cả khi "Giảm": tỷ lệ không đạt và số điểm F giảm là tốt
    assert trends(strong, weak) == [1] * 9
    assert trends(weak, strong) == [-1] * 9
    assert trends(weak, weak) == [0] * 9


def test_complete_terms_skips_incomplete_and_empty():
    a, b, c = make_course(7), make_course((7, 7, 7, None)), make_course()
    assert stats.complete_terms([a, b, c, a]) == [a, a]


# ---- Hiển thị số


@pytest.mark.parametrize(
    ("value", "digits", "text"),
    [(7.125, 2, "7,13"), (8.45, 1, "8,5"), (-0.001, 2, "0,00"), (100, 1, "100,0"),
     (np.float64(2.5), 0, "3"), (5, 0, "5")],
)
def test_format_number(value, digits, text):
    assert format_number(value, digits) == text


def test_format_percent():
    assert format_percent(33.3333) == "33,3%"
