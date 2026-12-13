"""Trang môn học chạy với dữ liệu giả thay cho PostgreSQL."""

from decimal import Decimal

import pytest
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit
from qfluentwidgets import MessageBox

from app.accounts.rules import User
from app.courses.rules import AcademicYear, Course
from app.gradebook.gradebook import Gradebook, StudentRow
from app.gradebook.grading import KEYS
from app.courses import queries as course_queries
from app.gradebook import queries
from app.common.database import DatabaseError
from app.shared_ui import theme
from app.shared_ui.confirm import DeleteBox
from app.shared_ui.form_dialog import FormDialog
from app.courses.unsaved_dialog import UnsavedDialog
from app.main_window import MainWindow
from app.gradebook.gradebook_table import (
    DELETE,
    EDIT,
    FIRST_SCORE,
    LETTER,
    NAME,
    STATUS,
    TOTAL,
    GradebookDelegate,
)
from tests.helpers import destroy, drive, wait_until

COURSE = Course(7, 11, "IT01", "Lập trình", 3)


class Store:
    def __init__(self):
        self.weights = (10, 20, 20, 50)
        self.students = [("23NS001", "An"), ("23NS002", "Bình"), ("23NS003", "Chi")]
        self.saved = []
        self.error = None

    def load(self, db, user_id, course_id):
        info = queries.CourseInfo(7, "IT01", "Lập trình", 3, 2025, 1)
        rows = [StudentRow(*s) for s in self.students]
        known = {"23NS099": "Đã Học Môn Khác"}
        return queries.CourseData(info, Gradebook(dict(zip(KEYS, self.weights)), rows, known))

    def save(self, db, user_id, course_id, snapshot):
        if self.error:
            raise self.error
        self.saved.append(snapshot)


@pytest.fixture
def store(monkeypatch):
    store = Store()
    monkeypatch.setattr(queries, "load", store.load)
    monkeypatch.setattr(queries, "save", store.save)
    monkeypatch.setattr(
        course_queries, "list_years", lambda *a: [AcademicYear(1, 2025, {1: 11, 2: 12})]
    )
    monkeypatch.setattr(course_queries, "list_courses", lambda *a: [COURSE])
    return store


@pytest.fixture
def window(qt_app, store):
    window = MainWindow(None, User(1, "gv01", "A", "a@b.vn"))
    window.show()
    section = window.courses_section
    # Môn đầu tiên tự mở
    wait_until(qt_app, lambda: section.course_page and section.course_page.gradebook_tab)
    yield window
    destroy(qt_app, window)


@pytest.fixture
def tab(window):
    return window.courses_section.course_page.gradebook_tab


def cell(tab, row, column):
    return tab.model.index(row, column).data()


def put(tab, row, *texts):
    for offset, text in enumerate(texts):
        tab.model.setData(tab.model.index(row, FIRST_SCORE + offset), text)


def type_at(tab, row, column, text, key=Qt.Key.Key_Return):
    tab.table.setFocus()
    tab.table.setCurrentIndex(tab.model.index(row, column))
    QTest.keyClicks(tab.table.viewport(), text[0])
    editor = tab.table.findChildren(QLineEdit)[-1]
    QTest.keyClicks(editor, text[1:])
    if key:
        QTest.keyClick(editor, key)
    QTest.qWait(20)  # Qt đóng ô nhập ở vòng lặp sự kiện kế tiếp


# ---- Nhập điểm


def test_results_appear_as_scores_are_entered(tab):
    put(tab, 0, "8", "7", "6.5")
    assert cell(tab, 0, TOTAL) == "Chưa đủ điểm"
    assert cell(tab, 0, LETTER) == cell(tab, 0, STATUS) == ""
    put(tab, 0, "10", "9", "8", "8,1")
    assert [cell(tab, 0, c) for c in range(TOTAL, STATUS + 1)] == ["8,5", "A", "4", "Đạt"]


def test_typing_replaces_cell_and_enter_moves_down(qt_app, tab):
    put(tab, 0, "5")
    type_at(tab, 0, FIRST_SCORE, "7.25")
    assert cell(tab, 0, FIRST_SCORE) == "7,3"
    assert tab.table.currentIndex().row() == 1
    assert tab.table.currentIndex().column() == FIRST_SCORE


def test_tab_moves_to_next_score_and_wraps(qt_app, tab):
    last = TOTAL - 1
    type_at(tab, 0, last, "9", Qt.Key.Key_Tab)
    current = tab.table.currentIndex()
    assert (current.row(), current.column()) == (1, FIRST_SCORE)


def test_delete_key_clears_score(qt_app, tab):
    put(tab, 0, "5")
    tab.table.setCurrentIndex(tab.model.index(0, FIRST_SCORE))
    QTest.keyClick(tab.table, Qt.Key.Key_Delete)
    assert cell(tab, 0, FIRST_SCORE) == ""
    assert not tab.is_dirty


def test_invalid_score_keeps_text_and_blocks_saving(tab):
    put(tab, 0, "11,5")
    index = tab.model.index(0, FIRST_SCORE)
    assert index.data() == "11,5"
    assert index.data(Qt.ItemDataRole.ToolTipRole) == "Giá trị 11,5 vượt quá thang điểm 10"
    assert not tab.save_button.isEnabled()
    assert tab.state_label.text() == "Có 1 ô điểm không hợp lệ"
    put(tab, 0, "9")
    assert tab.save_button.isEnabled()


# ---- Trọng số


def test_wrong_weights_block_saving(tab):
    tab.weight_boxes["final"].setValue(40)
    assert tab.weights_label.text() == "Tổng: 90%, còn thiếu 10%"
    assert not tab.save_button.isEnabled()
    tab.weight_boxes["homework"].setValue(30)
    assert tab.save_button.isEnabled()


def test_weight_buttons_step_by_five(tab):
    box = tab.weight_boxes["final"]
    box.downButton.click()
    assert box.value() == tab.gradebook.weights["final"] == 45
    box.upButton.click()
    assert box.value() == tab.gradebook.weights["final"] == 50


def test_weights_row_fits_in_the_smallest_window(qt_app, window, tab):
    if qt_app.platformName() != "windows":
        pytest.skip("offscreen không có phông chữ thật để đo")
    window.resize(window.minimumSize())
    for weights in ((0, 0, 0, 0), (5, 5, 5, 0), (100, 100, 100, 100)):
        for box, value in zip(tab.weight_boxes.values(), weights):
            box.setValue(value)
        qt_app.processEvents()
        assert tab.weights_label.width() >= tab.weights_label.sizeHint().width()
    edit = box.lineEdit()
    inset = 4  # lề trong của ô chữ, mỗi bên
    assert box.fontMetrics().horizontalAdvance("100%") + 2 * inset <= edit.width()
    assert edit.geometry().right() < box.upButton.x()


def test_zero_weight_hides_column(tab):
    tab.weight_boxes["attendance"].setValue(0)
    assert tab.table.isColumnHidden(FIRST_SCORE)
    tab.weight_boxes["attendance"].setValue(10)
    assert not tab.table.isColumnHidden(FIRST_SCORE)


def test_weights_lock_after_saving_a_score(qt_app, store, tab):
    put(tab, 0, "8")
    assert tab.weight_boxes["final"].isEnabled()
    assert tab.weights_row.isVisible() and not tab.locked_label.isVisible()
    tab.save_button.click()
    wait_until(qt_app, lambda: not tab.saving)
    assert store.saved[-1].students[0].scores == (Decimal("8.0"), None, None, None)
    assert not tab.weight_boxes["final"].isEnabled()
    # Các ô trọng số nhường chỗ cho một dòng chữ
    assert not tab.weights_row.isVisible() and tab.locked_label.isVisible()
    assert tab.locked_label.text() == "Trọng số đã khóa vì môn đã có điểm được lưu"
    assert not tab.is_dirty and not tab.save_button.isEnabled()


# ---- Sinh viên


def fill_student(code, name=None, check=None):
    def action(dialog):
        dialog.form.fields["code"].edit.setText(code)
        if check:
            check(dialog.form)
        if name is not None:
            dialog.form.fields["name"].edit.setText(name)
        dialog.yesButton.click()
        if dialog.form.fields["code"].error_label.text():
            check and check(dialog.form)
            dialog.cancelButton.click()

    return action


def test_add_student_normalizes_code(qt_app, tab):
    drive(FormDialog, fill_student(" 23ns 010", "  Đỗ   Văn D "))
    tab.add_button.click()
    assert (tab.gradebook.rows[-1].code, tab.gradebook.rows[-1].name) == ("23NS010", "Đỗ Văn D")
    assert tab.table.currentIndex().row() == 3


def test_new_student_goes_to_the_right_place(qt_app, tab):
    put(tab, 1, "9")  # Bình
    drive(FormDialog, fill_student("23NS010", "Đỗ Văn Ân"))
    tab.add_button.click()
    assert [r.name for r in tab.gradebook.rows] == ["An", "Đỗ Văn Ân", "Bình", "Chi"]
    # Con trỏ ở người vừa thêm, gõ điểm được ngay; điểm của người khác không bị lẫn
    assert tab.table.selected_rows == [1]
    type_at(tab, 1, FIRST_SCORE, "7")
    assert [cell(tab, r, FIRST_SCORE) for r in range(4)] == ["", "7,0", "9,0", ""]


def test_known_student_gets_saved_name(qt_app, tab):
    seen = []

    def check(form):
        name = form.fields["name"].edit
        seen.append((name.text(), name.isReadOnly()))

    drive(FormDialog, fill_student("23ns099", check=check))
    tab.add_button.click()
    assert seen == [("Đã Học Môn Khác", True)]
    assert tab.gradebook.rows[-1].name == "Đã Học Môn Khác"


def test_name_unlocks_when_code_changes(qt_app, tab):
    from app.gradebook.student_form import StudentForm

    form = StudentForm(tab.gradebook)
    form.set_value("code", "23NS099")
    form.set_value("code", "23NS09")
    assert form.value("name") == "" and not form.fields["name"].edit.isReadOnly()


def test_duplicate_code_is_rejected(qt_app, tab):
    errors = []
    drive(
        FormDialog,
        fill_student(
            "23NS002", "Ai đó", lambda f: errors.append(f.fields["code"].error_label.text())
        ),
    )
    tab.add_button.click()
    assert errors[-1] == "MSSV này đã có trong môn (dòng 2)."
    assert len(tab.gradebook.rows) == 3


def click_action(tab, row, column):
    table = tab.table
    cell_rect = table.visualRect(tab.model.index(row, column))
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=cell_rect.center())


def click_trash(tab, row):
    click_action(tab, row, DELETE)


def select_rows(tab, *rows):
    """Chọn nhiều dòng như khi giữ Ctrl rồi bấm chuột."""
    tab.table.clearSelection()
    for row in rows:
        QTest.mouseClick(
            tab.table.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.ControlModifier,
            tab.table.visualRect(tab.model.index(row, NAME)).center(),
        )
    assert tab.table.selected_rows == sorted(rows)


def test_edit_keeps_scores(qt_app, tab):
    put(tab, 1, "8")
    tab.table.selectRow(0)  # đang chọn dòng khác thì vẫn sửa đúng dòng được bấm
    drive(FormDialog, fill_student("23NS022", "Bình Mới"))
    click_action(tab, 1, EDIT)
    wait_until(qt_app, lambda: tab.is_dirty and tab.gradebook.rows[2].name == "Bình Mới")
    # Tên giờ là "Mới" nên xuống cuối bảng, điểm và con trỏ đi theo
    row = tab.gradebook.rows[2]
    assert (row.code, row.name, row.scores["attendance"]) == ("23NS022", "Bình Mới", Decimal("8.0"))
    assert tab.table.selected_rows == [2]


def test_delete_selected_students(qt_app, tab):
    select_rows(tab, 0, 2)
    seen = drive(MessageBox, lambda box: box.yesButton.click())
    click_trash(tab, 2)
    wait_until(qt_app, lambda: len(tab.gradebook.rows) == 1)
    assert seen[0].titleLabel.text() == "Xóa 2 sinh viên khỏi môn?"
    assert [r.code for r in tab.gradebook.rows] == ["23NS002"]


def test_trash_outside_the_selection_deletes_one(qt_app, tab):
    select_rows(tab, 0, 2)
    drive(MessageBox, lambda box: box.yesButton.click())
    click_trash(tab, 1)
    wait_until(qt_app, lambda: len(tab.gradebook.rows) == 2)
    assert [r.code for r in tab.gradebook.rows] == ["23NS001", "23NS003"]


def test_dragging_off_the_trash_cancels(qt_app, tab):
    viewport = tab.table.viewport()
    trash = tab.table.visualRect(tab.model.index(1, DELETE)).center()
    name = tab.table.visualRect(tab.model.index(1, NAME)).center()
    asked = []
    tab.table.delete_requested.connect(asked.append)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=trash)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=name)
    qt_app.processEvents()
    assert asked == [] and tab.table.selected_rows == [1]


def test_clicking_an_action_keeps_the_score_being_typed(qt_app, tab):
    index = tab.model.index(0, FIRST_SCORE)
    tab.table.setCurrentIndex(index)
    tab.table.edit(index)
    QTest.keyClicks(tab.table.viewport().findChild(QLineEdit), "7")
    drive(MessageBox, lambda box: box.cancelButton.click())
    click_trash(tab, 1)
    wait_until(qt_app, lambda: cell(tab, 0, FIRST_SCORE) == "7,0")


def test_trash_deletes_only_its_own_row(qt_app, tab):
    tab.table.selectRow(0)
    seen = drive(MessageBox, lambda box: box.yesButton.click())
    click_trash(tab, 1)
    wait_until(qt_app, lambda: len(tab.gradebook.rows) < 3)
    assert seen[0].titleLabel.text() == "Xóa Bình (23NS002) khỏi môn?"
    assert [r.code for r in tab.gradebook.rows] == ["23NS001", "23NS003"]


def test_trash_can_be_cancelled(qt_app, tab):
    seen = drive(MessageBox, lambda box: box.cancelButton.click())
    click_trash(tab, 1)
    wait_until(qt_app, lambda: seen)
    assert len(tab.gradebook.rows) == 3 and not tab.is_dirty


def choose_delete_all(confirm):
    """Bấm Xóa tất cả ở hộp đầu, rồi Xóa tất cả hoặc Hủy ở hộp hỏi lại. Trả về các tiêu đề."""
    titles = []

    def second(box):
        titles.append(box.titleLabel.text())
        (box.yesButton if confirm else box.cancelButton).click()

    def first(box):
        titles.append(box.titleLabel.text())
        box.all_button.click()

        def poll():
            # Hộp đầu còn mờ dần trên màn hình, nên phải chờ đúng hộp thứ hai
            if not sip.isdeleted(box) and box.isVisible():
                QTimer.singleShot(10, poll)
            else:
                drive(DeleteBox, second)

        QTimer.singleShot(10, poll)

    drive(DeleteBox, first)
    return titles


def test_delete_all_students(qt_app, store, tab):
    put(tab, 0, "8")
    titles = choose_delete_all(confirm=True)
    click_trash(tab, 1)
    wait_until(qt_app, lambda: not tab.gradebook.rows)
    assert titles == ["Xóa Bình (23NS002) khỏi môn?", "Xóa tất cả 3 sinh viên khỏi môn?"]
    assert tab.empty_label.isVisible() and not tab.table.isVisible()
    assert tab.is_dirty and not store.saved  # chưa bấm Lưu thì dữ liệu cũ vẫn còn
    tab.save_button.click()
    wait_until(qt_app, lambda: store.saved)
    assert store.saved[-1].students == ()


def test_delete_all_asks_again_before_deleting(qt_app, tab):
    titles = choose_delete_all(confirm=False)
    click_trash(tab, 1)
    wait_until(qt_app, lambda: len(titles) == 2)
    assert len(tab.gradebook.rows) == 3 and not tab.is_dirty


def test_selecting_everyone_asks_only_once(qt_app, tab):
    tab.table.selectAll()
    seen = drive(DeleteBox, lambda box: box.yesButton.click())
    click_trash(tab, 1)
    wait_until(qt_app, lambda: not tab.gradebook.rows)
    assert seen[0].titleLabel.text() == "Xóa tất cả 3 sinh viên khỏi môn?"
    assert not hasattr(seen[0], "all_button") and not tab.gradebook.rows


def test_last_student_has_no_delete_all_button(qt_app, tab):
    tab.model.remove_students([0, 1])
    seen = drive(DeleteBox, lambda box: box.cancelButton.click())
    click_trash(tab, 0)
    wait_until(qt_app, lambda: seen)
    assert not hasattr(seen[0], "all_button") and len(tab.gradebook.rows) == 1


def test_enter_never_deletes(qt_app, tab):
    seen = drive(DeleteBox, lambda box: QTest.keyClick(box, Qt.Key.Key_Return))
    click_trash(tab, 0)
    wait_until(qt_app, lambda: seen)
    assert len(tab.gradebook.rows) == 3


@pytest.mark.parametrize("rows", [[0], [0, 1]])
def test_delete_buttons_are_not_cut_off(qt_app, tab, rows):
    sizes = []

    def check(box):
        for button in (box.cancelButton, box.all_button, box.yesButton):
            sizes.append((button.width(), button.sizeHint().width()))
        box.cancelButton.click()

    drive(DeleteBox, check)
    tab._confirm_and_delete(rows)
    assert len(sizes) == 3 and all(width >= needed for width, needed in sizes)


# ---- Cách trình bày


def test_only_failed_students_are_marked(tab):
    put(tab, 0, "8", "8", "8", "8")
    put(tab, 1, "3", "3", "3", "3")
    put(tab, 2, "3", "3")  # chưa đủ điểm
    assert [tab.model.is_failed(row) for row in range(3)] == [False, True, False]


def test_editor_covers_the_score_box(qt_app, tab):
    index = tab.model.index(1, FIRST_SCORE)
    tab.table.setCurrentIndex(index)
    tab.table.edit(index)
    editor = tab.table.viewport().findChild(QLineEdit)
    assert editor.geometry() == GradebookDelegate.score_box(tab.table.visualRect(index))


def test_table_fits_in_the_smallest_window(qt_app, window, tab):
    window.resize(window.minimumSize())
    qt_app.processEvents()
    assert tab.table.horizontalScrollBar().maximum() == 0


LETTER_FILLS = (theme.SURFACE, theme.SELECTED)


@pytest.mark.parametrize(
    "ink, fill, ratio",
    # Điểm chữ to và đậm, chỉ cần 3:1; tối hơn nữa thì các màu lại giống nhau
    [(theme.GRADE_TEXT[x], fill, 3) for x in "ABCDF" for fill in LETTER_FILLS]
    + [(theme.GRADE_TEXT["F"], theme.FAILED_ROW, 3)]
    + [(theme.DANGER, fill, 4.5) for fill in (theme.FAILED_ROW, theme.SELECTED)]
    + [("#FFFFFF", theme.ACCENT, 4.5), (theme.INK_MUTED, theme.READ_ONLY, 4.5)]
    + [(ink, theme.SURFACE, 4.5) for ink in (theme.GOOD, theme.BAD)],
)
def test_colored_text_is_readable(ink, fill, ratio):
    def luminance(color):
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                 for c in QColor(color).getRgbF()[:3]]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    dark, light = sorted((luminance(ink), luminance(fill)))
    assert (light + 0.05) / (dark + 0.05) >= ratio


# ---- Lưu và rời đi


def test_save_error_keeps_changes(qt_app, store, tab):
    store.error = DatabaseError("Mất mạng")
    errors = []
    tab.failed.connect(errors.append)
    put(tab, 0, "8")
    tab.save_button.click()
    wait_until(qt_app, lambda: errors)
    assert errors == ["Mất mạng"]
    assert tab.is_dirty and tab.save_button.isEnabled()


def open_other(window):
    window.courses_section.open_course(9, "Môn khác")


def test_leaving_clean_course_does_not_ask(qt_app, window):
    open_other(window)
    assert window.courses_section.open_id == 9


def test_leave_cancel_discard_save(qt_app, store, window, tab):
    section = window.courses_section
    put(tab, 0, "8")

    seen = drive(UnsavedDialog, lambda d: d.cancelButton.click())
    open_other(window)
    assert seen and section.open_id == 7 and tab.is_dirty

    drive(UnsavedDialog, lambda d: d.discard_button.click())
    open_other(window)
    assert section.open_id == 9 and store.saved == []

    wait_until(qt_app, lambda: section.course_page.gradebook_tab)
    put(section.course_page.gradebook_tab, 0, "9")
    drive(UnsavedDialog, lambda d: d.yesButton.click())
    section.open_course(7, "Môn đầu")
    wait_until(qt_app, lambda: section.open_id == 7)
    assert len(store.saved) == 1


def test_save_is_locked_in_dialog_when_invalid(qt_app, window, tab):
    put(tab, 0, "abc")
    states = []

    def action(dialog):
        states.append(dialog.yesButton.isEnabled())
        dialog.cancelButton.click()

    drive(UnsavedDialog, action)
    open_other(window)
    assert states == [False]


def test_failed_save_does_not_leave(qt_app, store, window, tab):
    store.error = DatabaseError("Mất mạng")
    errors = []
    tab.failed.connect(errors.append)
    put(tab, 0, "8")
    drive(UnsavedDialog, lambda d: d.yesButton.click())
    open_other(window)
    wait_until(qt_app, lambda: errors)
    assert window.courses_section.open_id == 7 and tab.is_dirty


def test_closing_window_asks_first(qt_app, window, tab):
    put(tab, 0, "8")
    window.switch_to(window.account_page)
    seen = drive(UnsavedDialog, lambda d: d.cancelButton.click())
    window.close()
    wait_until(qt_app, lambda: seen and not seen[0].isVisible())
    assert window.isVisible()
    assert window.pages.currentWidget() is window.courses_section

    drive(UnsavedDialog, lambda d: d.discard_button.click())
    window.close()
    wait_until(qt_app, lambda: not window.isVisible())


def test_logout_asks_first(qt_app, store, window, tab):
    logged_out = []
    window.logout_requested.connect(lambda: logged_out.append(len(store.saved)))
    put(tab, 0, "8")
    drive(UnsavedDialog, lambda d: d.cancelButton.click())
    window.sidebar.buttons["logout"].click()
    assert logged_out == []
    drive(UnsavedDialog, lambda d: d.yesButton.click())
    window.sidebar.buttons["logout"].click()
    wait_until(qt_app, lambda: logged_out)
    assert logged_out == [1]  # đã lưu xong mới đăng xuất


def test_half_typed_score_counts_as_unsaved(qt_app, window, tab):
    """Đang gõ dở trong ô mà rời đi thì vẫn phải hỏi."""
    type_at(tab, 0, FIRST_SCORE, "8", key=None)
    assert not tab.is_dirty
    seen = drive(UnsavedDialog, lambda d: d.cancelButton.click())
    open_other(window)
    assert seen and cell(tab, 0, FIRST_SCORE) == "8,0"
