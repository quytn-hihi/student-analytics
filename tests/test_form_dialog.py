import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QPushButton, QWidget

from app.courses import queries as course_queries
from app.courses.course_forms import YearForm
from app.shared_ui.form_dialog import FormDialog
from tests.helpers import wait_until


def test_form_keeps_no_button_of_its_own(qt_app):
    """Nút có sẵn của biểu mẫu từng hiện đè lên tiêu đề hộp thoại."""
    window = QWidget()
    form = YearForm(None, 1, 2026)
    dialog = FormDialog(form, window)
    # Không chạy vòng lặp sự kiện: deleteLater() chưa có hiệu lực, giống lúc mở hộp thoại thật.
    visible = [b for b in form.findChildren(QPushButton) if b.isVisibleTo(form)]
    assert visible == []
    assert dialog.yesButton.text() == "Tạo năm học"
    window.deleteLater()


# ---- Biểu mẫu năm học


def shown(form):
    return form.fields["year"].edit.value(), form.fields["preview"].edit.text()


def test_year_preview_follows_the_arrows(qt_app):
    form = YearForm(None, 1, 2028)
    spin = form.fields["year"].edit
    assert shown(form) == (2028, "2028–2029")
    spin.upButton.click()
    assert shown(form) == (2029, "2029–2030")
    spin.downButton.click()
    spin.downButton.click()
    assert shown(form) == (2027, "2027–2028")
    assert form.fields["preview"].edit.isReadOnly()


def test_year_can_still_be_typed(qt_app):
    form = YearForm(None, 1, 2028)
    spin = form.fields["year"].edit
    spin.selectAll()
    QTest.keyClicks(spin, "2031")
    assert shown(form) == (2031, "2031–2032")


@pytest.mark.parametrize(("start", "button"), [(2000, "downButton"), (2100, "upButton")])
def test_year_stays_in_range(qt_app, start, button):
    form = YearForm(None, 1, start)
    getattr(form.fields["year"].edit, button).click()
    assert shown(form)[0] == start


@pytest.mark.parametrize("year_id", [None, 5])
def test_enter_saves_the_chosen_year(qt_app, monkeypatch, year_id):
    saved = []
    monkeypatch.setattr(course_queries, "add_year", lambda db, user, text: saved.append((None, text)) or 9)
    monkeypatch.setattr(
        course_queries, "update_year", lambda db, user, year, text: saved.append((year, text)) or year
    )
    form = YearForm(None, 1, 2028, year_id)
    done = []
    form.succeeded.connect(done.append)
    form.fields["year"].edit.upButton.click()
    QTest.keyClick(form.fields["year"].edit.lineEdit(), Qt.Key.Key_Return)
    wait_until(qt_app, lambda: done)
    assert saved == [(year_id, "2029–2030")]


def test_wording_tells_adding_from_editing(qt_app):
    window = QWidget()
    adding = FormDialog(YearForm(None, 1, 2028), window)
    editing = FormDialog(YearForm(None, 1, 2028, 5), window)
    assert (adding.yesButton.text(), editing.yesButton.text()) == ("Tạo năm học", "Lưu thay đổi")
    # nút chính nằm ngoài cùng bên phải
    layout = adding.buttonLayout
    assert layout.itemAt(layout.count() - 1).widget() is adding.yesButton
    window.deleteLater()
