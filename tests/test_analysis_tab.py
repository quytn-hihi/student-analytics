"""Tab phân tích trên giao diện, dùng chung dữ liệu giả với test_course_page."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel

from app.analysis import queries as history_queries
from app.common.database import DatabaseError
from app.shared_ui import theme
from app.shared_ui.grid import Grid
from tests.helpers import wait_until
from tests.test_course_page import put, store, tab, window  # noqa: F401
from tests.test_stats import make_course


class History:
    def __init__(self):
        self.value = [make_course()]
        self.calls = 0
        self.error = None

    def load(self, db, user_id, course_id):
        self.calls += 1
        if self.error:
            raise self.error
        return self.value


@pytest.fixture
def history(monkeypatch):
    history = History()
    monkeypatch.setattr(history_queries, "load_history", history.load)
    return history


@pytest.fixture
def open_analysis(qt_app, history, window):  # noqa: F811
    page = window.courses_section.course_page

    def open_analysis():
        page.tab_switch.widget("analysis").click()
        wait_until(qt_app, lambda: page.analysis_tab.status.text() != "Đang tải…")
        return page.analysis_tab

    return open_analysis


def texts(analysis):
    return [label.text() for label in analysis.scroll.widget().findChildren(QLabel)]


def tables(analysis):
    return {g.content.columns[0].title: g for g in analysis.scroll.widget().findChildren(Grid)}


def test_nothing_saved_yet(open_analysis):
    analysis = open_analysis()
    assert analysis.status.text() == "Chưa có dữ liệu, hãy lưu bảng điểm."
    assert not analysis.scroll.isVisible()


def test_missing_scores_are_listed(history, open_analysis):
    history.value = [make_course((8, None, 8, None), 7, (None, 7, 7, 7))]
    analysis = open_analysis()
    assert analysis.status.text() == "Còn 2 sinh viên chưa đủ điểm, chưa thể phân tích."
    assert analysis.missing_table.content.rows == [
        ["23NS000", "SV 0", "Bài tập, Cuối kỳ"],
        ["23NS002", "SV 2", "Chuyên cần"],
    ]
    assert analysis.missing_table.isVisible() and not analysis.scroll.isVisible()


def test_complete_class_is_analyzed(history, open_analysis):
    history.value = [make_course(9, 8, 7, 3), make_course(9, 3, year=2024)]
    analysis = open_analysis()
    assert analysis.scroll.isVisible() and not analysis.status.isVisible()
    found = texts(analysis)
    assert "6,75" in found  # trung bình
    assert any("cần ít nhất 10 sinh viên" in t for t in found)
    comparison = tables(analysis)["Chỉ số"].content
    assert [c.title for c in comparison.columns][1:3] == [
        "Học kỳ 1, 2024–2025",
        "Học kỳ 1, 2025–2026 (kỳ này)",
    ]
    assert comparison.rows[0] == ["Tổng số sinh viên", "2", "4", "Tăng 2"]


def test_comparison_colors_only_the_change_column(history, open_analysis):
    history.value = [make_course(9, 8, 7, 3), make_course(9, 3, year=2024)]
    content = tables(open_analysis())["Chỉ số"].content

    def inks(row):
        return [
            content.index(row, column).data(Qt.ItemDataRole.ForegroundRole).name().upper()
            for column in range(4)
        ]

    rows = {row[0]: (row[3], inks(i)) for i, row in enumerate(content.rows)}
    plain = [theme.INK] * 3
    assert rows["Tổng số sinh viên"] == ("Tăng 2", [*plain, theme.GOOD])
    assert rows["Điểm trung bình"] == ("Tăng 0,75", [*plain, theme.GOOD])
    assert rows["Tỷ lệ không đạt"] == ("Giảm 25,0%", [*plain, theme.GOOD])
    assert rows["Điểm thấp nhất"] == ("Không đổi", [*plain, theme.INK])


def test_comparison_skips_incomplete_terms(history, open_analysis):
    history.value = [
        make_course(9, 8),
        make_course((9, 9, 9, None), year=2024),
        make_course(5, year=2023),
    ]
    assert tables(open_analysis())["Chỉ số"].content.columns[1].title == "Học kỳ 1, 2023–2024"


def test_no_earlier_term(history, open_analysis):
    history.value = [make_course(9, 8)]
    analysis = open_analysis()
    assert "Chỉ số" not in tables(analysis)
    assert any(t.startswith("Không có dữ liệu để so sánh") for t in texts(analysis))


def test_reloads_only_after_saving(qt_app, history, window, tab, open_analysis):  # noqa: F811
    page = window.courses_section.course_page
    open_analysis()
    page.tab_switch.widget("gradebook").click()
    open_analysis()
    assert history.calls == 1
    page.tab_switch.widget("gradebook").click()
    put(tab, 0, "8")
    tab.save_button.click()
    wait_until(qt_app, lambda: not tab.saving)
    history.value = [make_course(9)]
    assert open_analysis().scroll.isVisible()
    assert history.calls == 2


def test_unsaved_changes_are_pointed_out(history, tab, open_analysis):  # noqa: F811
    analysis = open_analysis()
    assert not analysis.dirty_note.isVisible()
    put(tab, 0, "8")
    open_analysis()
    assert analysis.dirty_note.isVisible()


def test_connection_error_can_be_retried(qt_app, history, open_analysis):
    history.error = DatabaseError("Mất mạng")
    analysis = open_analysis()
    assert analysis.status.text() == "Mất mạng"
    history.error, history.value = None, [make_course(9)]
    analysis.retry_button.click()
    wait_until(qt_app, lambda: analysis.scroll.isVisible())
