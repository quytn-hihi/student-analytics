"""Thanh bên trái chạy trong cửa sổ chính, với kho dữ liệu giả thay cho PostgreSQL."""

import itertools
import time
from dataclasses import replace

import pytest
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit
from qfluentwidgets import MessageBox

from app.accounts.rules import User
from app.courses.rules import AcademicYear, Course, parse_year
from app.gradebook.gradebook import Gradebook, StudentRow
from app.gradebook.grading import KEYS
from app.common.validation import FormError
from app.courses import queries
from app.gradebook import queries as gradebook_queries
from app.search import queries as search_queries
from app.common.database import DatabaseError, NotFoundError
from app.shared_ui.form_dialog import FormDialog
from app.courses.unsaved_dialog import UnsavedDialog
from app.main_window import MainWindow
from app.sidebar import COLLAPSED_WIDTH, EXPANDED_WIDTH
from tests.helpers import destroy, drive, wait_until


class FakeStore:
    def __init__(self):
        self.ids = itertools.count(1)
        self.years, self.courses = {}, {}
        self.slow = {}  # id học kỳ -> số giây chờ
        self.error = None

    def list_years(self, db, user_id):
        if self.error:
            raise self.error
        return sorted(self.years.values(), key=lambda y: -y.start_year)

    def add_year(self, db, user_id, text):
        start = parse_year(text)
        if any(y.start_year == start for y in self.years.values()):
            raise FormError({"year": "Đã có"})
        year = AcademicYear(next(self.ids), start, {1: next(self.ids), 2: next(self.ids)})
        self.years[year.id] = year
        return year.id

    def update_year(self, db, user_id, year_id, text):
        self.years[year_id] = replace(self.years[year_id], start_year=parse_year(text))
        return year_id

    def year_usage(self, db, user_id, year_id):
        ids = self.years[year_id].semesters.values()
        return queries.Usage(sum(c.semester_id in ids for c in self.courses.values()), 0)

    def delete_year(self, db, user_id, year_id):
        ids = self.years.pop(year_id).semesters.values()
        self.courses = {k: c for k, c in self.courses.items() if c.semester_id not in ids}

    def list_courses(self, db, user_id, semester_id):
        time.sleep(self.slow.get(semester_id, 0))
        return sorted(
            (c for c in self.courses.values() if c.semester_id == semester_id),
            key=lambda c: c.code,
        )

    def save_course(self, db, user_id, course_id, semester_id, code, name, credits):
        course_id = course_id or next(self.ids)
        self.courses[course_id] = Course(course_id, semester_id, code, name, int(credits))
        return course_id

    def course_student_count(self, db, user_id, course_id):
        return 3

    def delete_course(self, db, user_id, course_id):
        del self.courses[course_id]

    # ---- Bảng điểm

    def load(self, db, user_id, course_id):
        course = self.courses.get(course_id)
        if course is None:
            raise NotFoundError()
        year, semester = next(
            (y, n) for y in self.years.values() for n, i in y.semesters.items()
            if i == course.semester_id
        )
        info = gradebook_queries.CourseInfo(
            course.id, course.code, course.name, course.credits, year.start_year, semester
        )
        book = Gradebook(dict(zip(KEYS, (10, 20, 20, 50))), [StudentRow("23NS001", "An")])
        return gradebook_queries.CourseData(info, book)

    def save(self, db, user_id, course_id, snapshot):
        count = len(snapshot.students)
        self.courses[course_id] = replace(self.courses[course_id], student_count=count)

    # ---- Tiện cho kiểm thử

    def year(self, text):
        return self.years[self.add_year(None, 1, text)]

    def course(self, year, semester, code):
        return self.save_course(None, 1, None, year.semesters[semester], code, f"Môn {code}", "3")


def install(monkeypatch, store):
    """Thay các hàm truy vấn thật bằng kho giả."""
    for name in ("list_years", "add_year", "update_year", "year_usage", "delete_year",
                 "list_courses", "save_course", "course_student_count", "delete_course"):
        monkeypatch.setattr(queries, name, getattr(store, name))
    monkeypatch.setattr(gradebook_queries, "load", store.load)
    monkeypatch.setattr(gradebook_queries, "save", store.save)
    monkeypatch.setattr(search_queries, "load_all", lambda *a: [])


@pytest.fixture
def store(monkeypatch):
    store = FakeStore()
    install(monkeypatch, store)
    return store


@pytest.fixture
def start(qt_app, store):
    windows = []

    def start():
        window = MainWindow(None, User(1, "gv01", "A", "a@b.vn"))
        window.show()
        windows.append(window)
        settle(qt_app, window)
        return window

    yield start
    for window in windows:
        destroy(qt_app, window)


@pytest.fixture
def term(store):
    """Năm 2025 có hai môn ở HK1, một môn ở HK2. Trả về id: (A1, A2, B1)."""
    year = store.year("2025-2026")
    return tuple(store.course(year, n, code) for n, code in ((1, "A1"), (1, "A2"), (2, "B1")))


def panel_of(window):
    return window.sidebar.panel


def settle(qt_app, window):
    """Chờ thanh bên và trang môn tải xong."""
    panel, section = panel_of(window), window.courses_section

    def ready():
        page = section.course_page
        return (
            panel._loaded
            and panel.status.text() != "Đang tải…"
            and not panel._busy
            and (page is None or page.gradebook_tab or page.status.text() != "Đang tải…")
        )

    wait_until(qt_app, lambda: ready() or panel.retry_button.isVisible())
    end = time.monotonic() + 0.08
    wait_until(qt_app, lambda: time.monotonic() > end)
    wait_until(qt_app, lambda: ready() or panel.retry_button.isVisible())


def codes(window):
    return [c.code for c in panel_of(window).courses]


def type_score(window, text="8"):
    tab = window.courses_section.course_page.gradebook_tab
    tab.model.setData(tab.model.index(0, 3), text)
    return tab


def submit(**values):
    def action(dialog):
        for name, value in values.items():
            edit = dialog.form.fields[name].edit
            if hasattr(edit, "findData"):
                edit.setCurrentIndex(edit.findData(value))
            elif hasattr(edit, "setValue"):
                edit.setValue(value)
            else:
                edit.setText(value)
        dialog.yesButton.click()

    return action


def click(window, row, at_menu=False):
    courses = panel_of(window).list
    rect = courses.visualItemRect(courses.item(row))
    point = courses.menu_area(row).center() if at_menu else rect.center()
    QTest.mouseClick(courses.viewport(), Qt.MouseButton.LeftButton, pos=point)


# ---- Lúc mới đăng nhập


def test_first_course_opens_at_start(start, term):
    window = start()
    assert codes(window) == ["A1", "A2"]
    assert window.courses_section.open_id == term[0]
    assert panel_of(window).list.open_id == term[0]


def test_newest_year_comes_first(start, store, term):
    newest = store.course(store.year("2026-2027"), 1, "N1")
    assert start().courses_section.open_id == newest


def test_second_semester_when_first_is_empty(start, store):
    course = store.course(store.year("2025-2026"), 2, "B1")
    window = start()
    assert panel_of(window).semester == 2
    assert panel_of(window).semester_switch.currentRouteKey() == "2"
    assert window.courses_section.open_id == course


def test_empty_year_shows_guide_for_first_semester(start, store):
    store.year("2025-2026")
    window = start()
    guide = window.courses_section.guide_page
    assert panel_of(window).semester == 1
    assert guide.heading.text() == "Học kỳ 1 chưa có môn học nào"
    assert guide.note.text() == "Năm học 2025–2026"
    assert guide.button.text() == "Thêm môn học" and guide.button.isVisible()


def test_guide_leads_from_nothing_to_an_open_course(qt_app, start, store):
    window = start()
    guide = window.courses_section.guide_page
    assert guide.heading.text() == "Chưa có năm học nào"
    assert not panel_of(window).add_course_button.isEnabled()

    drive(FormDialog, submit(year=2025))
    guide.button.click()
    settle(qt_app, window)
    assert guide.button.text() == "Thêm môn học"

    drive(FormDialog, submit(code="IT01", name="Lập trình", credits="3"))
    guide.button.click()
    settle(qt_app, window)
    assert codes(window) == ["IT01"]
    assert window.courses_section.open_id == panel_of(window).courses[0].id


# ---- Đổi năm, đổi học kỳ


def test_switching_semester_opens_its_first_course(qt_app, start, term):
    window = start()
    panel_of(window).semester_switch.widget("2").click()
    settle(qt_app, window)
    assert codes(window) == ["B1"] and window.courses_section.open_id == term[2]


def test_switching_year_opens_its_first_course(qt_app, start, store, term):
    older = store.course(store.year("2024-2025"), 1, "C1")
    window = start()
    panel_of(window).year_box.setCurrentIndex(1)
    settle(qt_app, window)
    assert codes(window) == ["C1"] and window.courses_section.open_id == older


def test_browsing_terms_never_asks_about_unsaved_work(qt_app, start, term):
    window = start()
    tab = type_score(window)
    panel_of(window).semester_switch.widget("2").click()
    settle(qt_app, window)
    assert codes(window) == ["B1"]  # danh sách đã đổi
    assert window.courses_section.open_id == term[0] and tab.is_dirty  # môn cũ vẫn mở
    assert not window.findChildren(UnsavedDialog)


def test_browsing_to_empty_term_keeps_unsaved_work(qt_app, start, store):
    course = store.course(store.year("2025-2026"), 1, "A1")
    window = start()
    type_score(window)
    panel_of(window).semester_switch.widget("2").click()
    settle(qt_app, window)
    assert codes(window) == [] and window.courses_section.open_id == course


def test_late_result_does_not_overwrite_newer_one(qt_app, start, store, term):
    """Đổi học kỳ nhanh: kết quả về trễ của học kỳ trước phải bị bỏ."""
    window = start()
    panel = panel_of(window)
    panel.semester_switch.widget("2").click()
    settle(qt_app, window)
    store.slow[panel.current_year.semesters[1]] = 0.3
    panel.semester_switch.widget("1").click()
    panel.semester_switch.widget("2").click()
    end = time.monotonic() + 0.6
    wait_until(qt_app, lambda: time.monotonic() > end)
    assert codes(window) == ["B1"]


# ---- Bấm vào môn


def test_click_opens_course(qt_app, start, term):
    window = start()
    click(window, 1)
    assert window.courses_section.open_id == term[1] == panel_of(window).list.open_id


def test_enter_key_opens_course(start, term):
    window = start()
    courses = panel_of(window).list
    courses.setCurrentRow(1)
    QTest.keyClick(courses, Qt.Key.Key_Return)
    assert window.courses_section.open_id == term[1]


def test_cancel_keeps_highlight_on_the_open_course(start, term):
    window = start()
    type_score(window)
    seen = drive(UnsavedDialog, lambda d: d.cancelButton.click())
    click(window, 1)
    assert seen
    assert window.courses_section.open_id == term[0] == panel_of(window).list.open_id


def test_half_typed_score_is_not_lost_when_browsing(start, term):
    window = start()
    tab = window.courses_section.course_page.gradebook_tab
    tab.table.edit(tab.model.index(0, 3))
    QTest.keyClicks(tab.table.findChildren(QLineEdit)[-1], "8")
    assert window.courses_section.is_dirty


def test_dots_open_the_menu_instead_of_the_course(start, term, monkeypatch):
    window = start()
    panel = panel_of(window)
    shown = []
    monkeypatch.setattr(panel, "_popup", lambda items, _pos: shown.append([i[1] for i in items]))
    click(window, 1, at_menu=True)
    assert shown == [["Sửa môn học", "Xóa môn học"]]
    assert window.courses_section.open_id == term[0]


# ---- Năm học


def test_year_menu_without_years_only_adds(start, store, monkeypatch):
    panel = panel_of(start())
    shown = []
    monkeypatch.setattr(
        panel, "_popup", lambda items, _pos: shown.extend((i[1], i[3]) for i in items)
    )
    panel.year_menu_button.click()
    assert shown == [("Thêm năm học", True), ("Sửa năm học", False), ("Xóa năm học", False)]


def test_duplicate_year_keeps_dialog_open(qt_app, start, store):
    store.year("2025-2026")
    window = start()
    errors = []

    def action(dialog):
        dialog.form.fields["year"].edit.setValue(2025)
        dialog.yesButton.click()

        def check():
            error = dialog.form.fields["year"].error_label.text()
            if error:
                errors.append((error, dialog.isVisible()))
                dialog.cancelButton.click()
            else:
                QTimer.singleShot(10, check)

        check()

    drive(FormDialog, action)
    panel_of(window).add_year()
    assert errors == [("Đã có", True)]
    assert len(store.years) == 1


def test_new_year_is_filled_in_already(start, store):
    """Thường chỉ cần mở hộp thoại rồi bấm Tạo, không phải gõ gì."""
    store.year("2025-2026")
    window = start()
    drive(FormDialog, submit())
    panel_of(window).add_year()
    assert {y.start_year for y in store.years.values()} == {2025, 2026}


def test_year_box_is_self_explanatory(start, term):
    assert panel_of(start()).year_box.currentText() == "Năm học 2025–2026"


def test_close_button_cancels(start, store):
    window = start()
    drive(FormDialog, lambda dialog: dialog.close_button.click())
    panel_of(window).add_year()
    assert store.years == {}


def test_outline_only_for_keyboard(start, term):
    window = start()
    courses = panel_of(window).list
    click(window, 1)
    assert not courses.by_keyboard
    QTest.keyClick(courses, Qt.Key.Key_Up)
    assert courses.by_keyboard


def test_editing_year_updates_the_open_course(qt_app, start, term):
    window = start()
    drive(FormDialog, submit(year=2030))
    panel_of(window).edit_year()
    settle(qt_app, window)
    page = window.courses_section.course_page
    wait_until(qt_app, lambda: "2030–2031" in page.info_label.text())
    assert panel_of(window).current_year.start_year == 2030
    assert window.courses_section.open_id == term[0]


def test_deleting_the_open_year_opens_what_is_left(qt_app, start, store, term):
    older = store.course(store.year("2024-2025"), 1, "C1")
    window = start()
    type_score(window)  # xóa cả năm thì không hỏi lưu nữa
    drive(MessageBox, lambda box: box.yesButton.click())
    panel_of(window).delete_year()
    wait_until(qt_app, lambda: len(store.years) == 1)
    settle(qt_app, window)
    assert codes(window) == ["C1"] and window.courses_section.open_id == older


# ---- Thêm, sửa, xóa môn


def test_editing_open_course_keeps_unsaved_scores(qt_app, start, term):
    window = start()
    tab = type_score(window)
    drive(FormDialog, submit(name="Tên mới", semester=2))
    panel_of(window).edit_course(panel_of(window).courses[0])
    page = window.courses_section.course_page
    wait_until(qt_app, lambda: page.title_label.text() == "A1 Tên mới")
    settle(qt_app, window)
    assert "Học kỳ 2" in page.info_label.text()
    assert page.gradebook_tab is tab and tab.is_dirty
    # danh sách đi theo môn vừa chuyển sang học kỳ 2
    assert panel_of(window).semester == 2 and codes(window) == ["A1", "B1"]


def test_cancelled_delete_keeps_course(qt_app, start, store, term):
    window = start()
    seen = drive(MessageBox, lambda box: box.cancelButton.click())
    panel_of(window).delete_course(panel_of(window).courses[0])
    wait_until(qt_app, lambda: seen and not panel_of(window)._busy)
    assert term[0] in store.courses


def test_deleting_open_course_opens_the_next(qt_app, start, store, term):
    window = start()
    type_score(window)
    drive(MessageBox, lambda box: box.yesButton.click())
    panel_of(window).delete_course(panel_of(window).courses[0])
    wait_until(qt_app, lambda: term[0] not in store.courses)
    settle(qt_app, window)
    assert codes(window) == ["A2"] and window.courses_section.open_id == term[1]
    assert not window.findChildren(UnsavedDialog)


def test_deleting_open_course_from_another_page(qt_app, start, store, term):
    """Đang ở trang Tìm kiếm mà xóa đúng môn đang mở."""
    window = start()
    window.sidebar.buttons["search"].click()
    drive(MessageBox, lambda box: box.yesButton.click())
    panel_of(window).delete_course(panel_of(window).courses[0])
    wait_until(qt_app, lambda: term[0] not in store.courses)
    settle(qt_app, window)
    assert window.courses_section.open_id == term[1]


def test_deleting_another_course_leaves_the_open_one(qt_app, start, store, term):
    window = start()
    tab = type_score(window)
    drive(MessageBox, lambda box: box.yesButton.click())
    panel_of(window).delete_course(panel_of(window).courses[1])
    wait_until(qt_app, lambda: term[1] not in store.courses)
    settle(qt_app, window)
    assert codes(window) == ["A1"]
    assert window.courses_section.course_page.gradebook_tab is tab and tab.is_dirty


def test_saving_updates_student_count(qt_app, start, term):
    window = start()
    tab = type_score(window)
    tab.save_button.click()
    wait_until(qt_app, lambda: panel_of(window).courses[0].student_count == 1)
    assert panel_of(window).list.open_id == term[0]


# ---- Thanh bên và các trang khác


def test_collapsing_gives_room_to_the_page(qt_app, start, term):
    window = start()
    sidebar, wide = window.sidebar, window.pages.width()
    sidebar.toggle_button.click()
    wait_until(qt_app, lambda: window.pages.width() > wide)
    assert sidebar.width() == COLLAPSED_WIDTH and not sidebar.panel.isVisible()
    assert all(b.isVisible() for b in sidebar.buttons.values())
    # dải kéo cửa sổ không che nút ≡
    assert window.titleBar.geometry().left() == COLLAPSED_WIDTH
    sidebar.toggle_button.click()
    assert sidebar.maximumWidth() == EXPANDED_WIDTH and sidebar.panel.isVisible()
    assert window.titleBar.geometry().left() == EXPANDED_WIDTH
    assert codes(window) == ["A1", "A2"]  # không tải lại, không mất danh sách


def test_highlight_follows_the_current_page(start, term):
    window = start()
    window.sidebar.buttons["search"].click()
    assert window.pages.currentWidget() is window.search_page
    assert window.sidebar.buttons["search"].isSelected
    assert panel_of(window).list.open_id is None
    click(window, 0)  # môn vẫn đang mở, chỉ quay lại
    assert window.pages.currentWidget() is window.courses_section
    assert not window.sidebar.buttons["search"].isSelected
    assert panel_of(window).list.open_id == term[0]


def test_connection_error_offers_retry(qt_app, start, store, term):
    store.error = DatabaseError("Mất mạng")
    window = MainWindow(None, User(1, "gv01", "A", "a@b.vn"))
    window.show()
    panel = panel_of(window)
    wait_until(qt_app, lambda: panel.status.text() == "Mất mạng")
    assert panel.retry_button.isVisible()
    store.error = None
    panel.retry_button.click()
    wait_until(qt_app, lambda: window.courses_section.open_id == term[0])
    assert not panel.retry_button.isVisible()
    destroy(qt_app, window)
