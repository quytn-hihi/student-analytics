"""Nhập từ file trên giao diện, dùng chung dữ liệu giả với test_course_page."""

import pytest
from openpyxl import Workbook
from PyQt6.QtWidgets import QFileDialog

from app.gradebook.gradebook import Gradebook
from app.gradebook.grading import KEYS
from app.importing.reader import read_file
from app.shared_ui import theme
from app.importing.import_dialog import ImportDialog, column_letter
from app.gradebook.gradebook_table import NAME, NUMBER
from tests.helpers import drive, wait_until
from tests.test_course_page import store, tab, window  # noqa: F401

GIVEN_NAMES = ("Yến", "Đức", "Dũng", "Ánh", "Ân", "An", "Ước", "Uyên", "Hạ", "Hà")


@pytest.fixture
def good_file(tmp_path):
    """File Excel hợp lệ: 40 sinh viên xếp lộn xộn, tiêu đề nằm dưới tên lớp."""
    book = Workbook()
    sheet = book.active
    sheet.append(["Danh sách sinh viên"])
    sheet.append([])
    sheet.append(["STT", "Mã SV", "Họ và tên", "Chuyên cần", "Bài tập", "Giữa kỳ", "Cuối kỳ"])
    for i in range(40):
        name = f"{('Trần', 'Lê', 'Đỗ', 'Nguyễn')[i // 10]} Văn {GIVEN_NAMES[i % 10]}"
        sheet.append([i + 1, f"24KT{i:03}", name, 8, 7.5, 6, 9])
    path = tmp_path / "hop_le.xlsx"
    book.save(path)
    return path


@pytest.fixture
def bad_file(tmp_path):
    """File CSV có 7 lỗi và 1 cảnh báo."""
    return write(
        tmp_path / "co_loi.csv",
        "MSSV;Họ tên;Chuyên cần;Bài tập;Giữa kỳ;Cuối kỳ\n"
        "24KT001;Nguyễn Văn Đúng;9;8;7,5;8\n"
        "24KT002;Trần Thị Vượt;9;8;11,5;7\n"  # quá 10
        "24KT02;Lê Sai Mã;8;7;6;7\n"
        "24kt001;Phạm Văn Trùng;8;7;6;7\n"
        ";Hoàng Không Mã;8;7;6;7\n"
        "24KT006;;8;7;6;7\n"  # thiếu họ tên
        "24KT007;Vũ Điểm Chữ;tám;7;6;7\n"
        "24KT008;Đỗ Điểm Âm;8;-1;6;7\n"
        "24KT009;Bùi Cần Làm Tròn;8;7,25;6;7\n",  # cảnh báo
    )


@pytest.fixture
def choose(monkeypatch):
    """Giả lập hộp chọn file: lần lượt trả về các đường dẫn đã cho."""

    def choose(*paths):
        remaining = [str(p) for p in paths]
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", lambda *a: (remaining.pop(0) if remaining else "", "")
        )

    return choose


def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_column_letters():
    assert [column_letter(i) for i in (0, 25, 26, 701, 702)] == ["A", "Z", "AA", "ZZ", "AAA"]


def test_import_goes_to_draft_not_database(qt_app, store, tab, choose, good_file):  # noqa: F811
    choose(good_file)
    drive(ImportDialog, lambda d: d.yesButton.click())
    messages = []
    tab.succeeded.connect(messages.append)
    tab.import_button.click()
    # 3 sinh viên có sẵn + 40 trong file, không trùng MSSV
    wait_until(qt_app, lambda: len(tab.gradebook.rows) == 43)
    assert store.saved == []
    assert tab.is_dirty and tab.save_button.isEnabled()
    # Con trỏ đứng ở người đầu tiên trong số vừa thêm; "An" có sẵn đứng trước "Đỗ Văn An"
    assert tab.gradebook.rows[0].code == "23NS001"
    assert tab.table.currentIndex().row() == 1
    assert messages == ["Đã thêm 40 sinh viên, bấm Lưu để ghi lại"]

    tab.save_button.click()
    wait_until(qt_app, lambda: store.saved)
    assert len(store.saved[0].students) == 43


def test_imported_students_are_sorted_with_existing_ones(qt_app, tab, choose, good_file):  # noqa: F811
    choose(good_file)
    drive(ImportDialog, lambda d: d.yesButton.click())
    tab.import_button.click()
    wait_until(qt_app, lambda: len(tab.gradebook.rows) == 43)
    shown = [tab.model.index(row, NAME).data() for row in range(43)]
    assert shown[:6] == ["An", "Đỗ Văn An", "Lê Văn An", "Nguyễn Văn An", "Trần Văn An", "Đỗ Văn Ánh"]
    given = [name.split()[-1] for name in shown]
    assert list(dict.fromkeys(given)) == [
        "An", "Ánh", "Ân", "Bình", "Chi", "Dũng", "Đức", "Hà", "Hạ", "Uyên", "Ước", "Yến",
    ]
    # Điểm đi theo đúng sinh viên, số thứ tự luôn liền mạch
    assert [tab.model.index(row, NUMBER).data() for row in range(43)] == [str(i) for i in range(1, 44)]
    assert all((r.scores["final"] is None) == r.code.startswith("23NS") for r in tab.gradebook.rows)


def test_file_with_errors_cannot_be_imported(qt_app, tab, choose, bad_file):  # noqa: F811
    choose(bad_file)
    seen = []

    def action(dialog):
        seen.append((dialog.yesButton.isEnabled(), dialog.preview.error_count))
        colors = set(dialog.table.content.colors.values())
        assert colors == {theme.CELL_ERROR, theme.CELL_WARNING}
        dialog.yesButton.click()  # nút bị khóa, không có tác dụng
        dialog.cancelButton.click()

    drive(ImportDialog, action)
    tab.import_button.click()
    wait_until(qt_app, lambda: seen)
    assert seen == [(False, 7)]
    assert len(tab.gradebook.rows) == 3 and not tab.is_dirty


def test_choose_other_file(qt_app, tab, choose, bad_file, tmp_path):  # noqa: F811
    good = write(tmp_path / "b.csv", "MSSV,Họ tên\n24KT050,B\n")
    choose(bad_file, good)
    steps = []

    def action(dialog):
        steps.append(dialog.preview.can_import)
        if dialog.preview.can_import:
            dialog.yesButton.click()
        else:
            # Chờ cửa sổ cũ đóng hẳn rồi mới tìm cửa sổ mới
            dialog.finished.connect(lambda _: drive(ImportDialog, action))
            dialog.other_button.click()

    drive(ImportDialog, action)
    tab.import_button.click()
    wait_until(qt_app, lambda: len(tab.gradebook.rows) == 4)
    assert steps == [False, True]


def test_unreadable_file_shows_reason(qt_app, tab, choose, tmp_path):  # noqa: F811
    path = tmp_path / "x.csv"
    path.write_bytes("MSSV,Họ tên".encode("utf-16"))
    choose(path)
    errors = []
    tab.failed.connect(errors.append)
    tab.import_button.click()
    wait_until(qt_app, lambda: errors)
    assert errors[0].startswith("x.csv: File CSV không dùng mã hóa UTF-8.")


def test_cancelled_file_choice_does_nothing(qt_app, tab, choose):  # noqa: F811
    choose()
    tab.import_button.click()
    assert not tab.is_dirty


def test_columns_can_be_corrected_by_hand(qt_app, window, tmp_path):  # noqa: F811
    data = read_file(write(tmp_path / "a.csv", "Mã,Tên gọi,Lần 1\n24KT050,B,8\n"))
    book = Gradebook(dict(zip(KEYS, (10, 20, 20, 50))), [])
    dialog = ImportDialog("a.csv", data, book, window)
    assert dialog.preview.error_count == 2 and not dialog.yesButton.isEnabled()
    assert dialog.summary.text() == "Chưa rõ cột nào là MSSV và Họ tên. Hãy chọn ở hàng trên."
    for field, column in (("code", 0), ("name", 1), ("midterm", 2)):
        box = dialog.column_boxes[field]
        box.setCurrentIndex(box.findData(column))
    assert dialog.yesButton.isEnabled()
    assert dialog.yesButton.text() == "Nhập 1 sinh viên"
    assert str(dialog.preview.students[0].scores["midterm"]) == "8.0"


def test_selecting_issue_jumps_to_cell(qt_app, window, bad_file):  # noqa: F811
    book = Gradebook(dict(zip(KEYS, (10, 20, 20, 50))), [])
    dialog = ImportDialog("a.csv", read_file(bad_file), book, window)
    issue = next(i for i in dialog.preview.issues if i.field == "midterm")
    dialog.issue_table.selectRow(dialog.preview.issues.index(issue))
    index = dialog.table.currentIndex()
    assert index.data() == issue.value == "11,5"
