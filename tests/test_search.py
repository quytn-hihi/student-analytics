from decimal import Decimal

import pytest

from app.courses.rules import AcademicYear
from app.search.rules import Filters, SearchRow, fold
from app.courses import queries as course_queries
from app.search import queries
from app.common.database import DatabaseError
from app.shared_ui import theme
from app.courses.unsaved_dialog import UnsavedDialog
from tests.helpers import drive, wait_until
from tests.test_course_page import put, store, tab, window  # noqa: F401


def row(code="23NS001", name="Nguyễn Văn Đức", course=7, course_code="IT01", year=2025,
        semester=1, total="7.0"):
    return SearchRow(
        code, name, course, course_code, f"Môn {course_code}", year, semester,
        None if total is None else Decimal(total),
    )


# ---- Quy tắc lọc


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Nguyễn", "nguyen"), ("ĐỨC", "duc"), ("  a   B ", "a b"), ("Nguyễn", "nguyen")],
)
def test_fold(text, expected):
    assert fold(text) == expected


@pytest.mark.parametrize("text", ["duc", "ĐỨC", "văn đức", "23ns", "NS001", "", "  nguyen  van "])
def test_text_matches_code_or_name(text):
    assert Filters(text=text).apply([row()]) == [row()]


@pytest.mark.parametrize("text", ["an nguyen", "23NS002", "xyz"])
def test_text_does_not_match(text):
    assert Filters(text=text).apply([row()]) == []


def test_filters_combine():
    rows = [row(), row(year=2024), row(semester=2), row(course_code="IT02")]
    assert Filters(start_year=2024).apply(rows) == [rows[1]]
    assert Filters(semester=2).apply(rows) == [rows[2]]
    assert Filters(course_code="IT02").apply(rows) == [rows[3]]
    assert Filters(start_year=2025, semester=1, course_code="IT01").apply(rows) == [rows[0]]
    assert Filters().apply(rows) == rows


def test_status():
    assert (row(total="4.0").status, row(total="3.9").status) == ("Đạt", "Không đạt")
    missing = row(total=None)
    assert (missing.status, missing.total_text) == ("Chưa đủ điểm", "")


# ---- Trang Tìm kiếm


ROWS = [
    row("23NS001", "An", total="8.5"),
    row("23NS002", "Bình", total=None),
    row("23NS003", "Chi", course=9, course_code="TO02", year=2024, semester=2, total="3.0"),
]


@pytest.fixture
def results(monkeypatch):
    state = {"rows": list(ROWS), "error": None}

    def load(db, user_id):
        if state["error"]:
            raise state["error"]
        return state["rows"]

    monkeypatch.setattr(queries, "load_all", load)
    return state


@pytest.fixture
def search(qt_app, results, window):  # noqa: F811
    window.sidebar.buttons["search"].click()
    page = window.search_page
    wait_until(qt_app, lambda: page.status.text() not in ("", "Đang tải…"))
    return page


def shown(page):
    return [r[0] for r in page.table.content.rows]


def choose(box, data):
    box.setCurrentIndex(box.findData(data))


def test_columns_and_rows(search):
    assert [c.title for c in search.table.content.columns] == [
        "MSSV", "Họ tên", "Môn", "Kỳ", "Tổng kết", "Trạng thái",
    ]
    assert search.table.content.rows[0] == [
        "23NS001", "An", "IT01 Môn IT01", "Học kỳ 1, 2025–2026", "8,5", "Đạt",
    ]
    assert search.table.content.rows[1][4:] == ["", "Chưa đủ điểm"]
    assert search.status.text().startswith("3 kết quả")


def test_failed_students_stand_out(qt_app, results, search):
    results["rows"] = [
        row(code="23NS001", total=Decimal("3.9")),
        row(code="23NS002", total=Decimal("4.0")),
        row(code="23NS003", total=None),  # chưa đủ điểm
        row(code="24NS004", total=Decimal("0")),
    ]
    search.load()
    content = search.table.content
    wait_until(qt_app, lambda: len(content.rows) == 4)
    assert content.failed == {0, 3}

    def background(r):
        rect = search.table.visualRect(content.index(r, 1))
        image = search.table.viewport().grab().toImage()
        ratio = image.devicePixelRatio()
        x, y = round((rect.right() - 4) * ratio), round((rect.top() + 3) * ratio)
        return image.pixelColor(x, y).name().upper()

    assert background(0) == theme.FAILED_ROW and background(1) != theme.FAILED_ROW
    search.table.selectRow(0)  # dòng đang chọn vẫn màu xanh như bảng điểm
    assert background(0) == theme.SELECTED

    search.search_box.setText("24NS")  # lọc lại thì tô đúng dòng
    wait_until(qt_app, lambda: len(content.rows) == 1)
    assert content.failed == {0}


def test_typing_filters_at_once(search):
    search.search_box.setText("binh")
    assert shown(search) == ["23NS002"]
    search.search_box.setText("không có ai")
    assert shown(search) == [] and search.status.text() == "Không tìm thấy sinh viên nào."


def test_course_choices_follow_the_chosen_term(search):
    choose(search.year_box, 2024)
    assert shown(search) == ["23NS003"]
    assert [search.course_box.itemText(i) for i in range(search.course_box.count())] == [
        "Tất cả môn học", "TO02 Môn TO02",
    ]
    choose(search.course_box, "TO02")
    choose(search.year_box, 2025)  # môn đang chọn không có trong năm này
    assert search.course_box.currentData() is None
    assert shown(search) == ["23NS001", "23NS002"]


def test_filters_survive_coming_back(qt_app, results, search, window):  # noqa: F811
    choose(search.semester_box, 2)
    search.search_box.setText("chi")
    window.sidebar.buttons["account"].click()
    results["rows"] = [*ROWS, row("23NS009", "Chi Hai", course=9, course_code="TO02", semester=2)]
    window.sidebar.buttons["search"].click()
    wait_until(qt_app, lambda: shown(search) == ["23NS003", "23NS009"])


def test_nothing_saved_yet(qt_app, results, search):
    results["rows"] = []
    search.load()
    wait_until(qt_app, lambda: search.status.text().startswith("Chưa có sinh viên nào"))


def test_connection_error(qt_app, results, search):
    results["error"] = DatabaseError("Mất mạng")
    search.load()
    wait_until(qt_app, lambda: search.status.text() == "Mất mạng")
    results["error"] = None
    search.retry_button.click()
    wait_until(qt_app, lambda: search.status.text().startswith("3 kết quả"))


def test_table_fills_width_without_scrolling(search):
    total = sum(search.table.columnWidth(i) for i in range(6))
    assert total <= search.table.viewport().width()


def test_clicking_row_opens_the_course(qt_app, search, window):  # noqa: F811
    old_page = window.courses_section.course_page
    search.table.clicked.emit(search.table.content.index(2, 0))
    page = window.courses_section.course_page
    assert page is not old_page and page.course_id == 9
    assert window.pages.currentWidget() is window.courses_section
    assert window.sidebar.panel.list.open_id == 9
    # 23NS003 được chọn sẵn trong bảng điểm
    wait_until(qt_app, lambda: page.gradebook_tab)
    assert page.gradebook_tab.table.currentIndex().row() == 2


def test_clicking_row_of_open_course_keeps_unsaved_work(search, window, tab):  # noqa: F811
    put(tab, 0, "8")
    search.table.clicked.emit(search.table.content.index(1, 0))  # môn 7 đang mở
    assert window.courses_section.course_page.gradebook_tab is tab
    assert tab.is_dirty
    assert tab.table.currentIndex().row() == 1


def test_opening_another_course_asks_about_unsaved_work(search, window, tab):  # noqa: F811
    put(tab, 0, "8")
    seen = drive(UnsavedDialog, lambda d: d.cancelButton.click())
    search.table.clicked.emit(search.table.content.index(2, 0))
    assert seen and window.courses_section.course_page.course_id == 7
    drive(UnsavedDialog, lambda d: d.discard_button.click())
    search.table.clicked.emit(search.table.content.index(2, 0))
    assert window.courses_section.course_page.course_id == 9


def test_sidebar_jumps_to_the_term_of_the_result(qt_app, results, search, window, monkeypatch):  # noqa: F811
    years = [AcademicYear(1, 2025, {1: 11, 2: 12}), AcademicYear(2, 2024, {1: 21, 2: 22})]
    monkeypatch.setattr(course_queries, "list_years", lambda *a: years)
    search.table.clicked.emit(search.table.content.index(2, 0))  # học kỳ 2, 2024–2025
    panel = window.sidebar.panel
    wait_until(qt_app, lambda: panel.current_year.start_year == 2024 and panel.semester == 2)
    assert window.courses_section.open_id == 9  # không tự mở môn đầu tiên của kỳ đó
