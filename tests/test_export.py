import io
from datetime import date

import pytest
from openpyxl import load_workbook
from PyQt6.QtWidgets import QFileDialog

from app.accounts.rules import User
from app.gradebook.gradebook import Gradebook, StudentRow
from app.gradebook.grading import KEYS
from app.gradebook.queries import CourseInfo
from app.export.excel_export import export_gradebook
from app.export.files import ExportError, export_name, write_file
from app.export.pdf_export import export_report, lay_out
from app.export.pdf_layout import BOTTOM, FOOTER_TOP, LEFT, WIDTH, Words, text_height
from app.shared_ui import theme
from tests.helpers import wait_until
from tests.test_analysis_tab import history  # noqa: F401
from tests.test_charts import history as make_history
from tests.test_course_page import put, store, tab, window  # noqa: F401
from tests.test_stats import make_course

INFO = CourseInfo(7, "IT01", "Lập trình", 3, 2025, 1)
TODAY = date(2026, 12, 7)


# ---- Excel


@pytest.fixture
def sheet():
    book = Gradebook(
        dict(zip(KEYS, (0, 20, 30, 50))),
        [StudentRow("23NS001", "An"), StudentRow("23NS002", "=1+1"), StudentRow("23NS003", "=2+1")],
    )
    for row, texts in enumerate((("", "8", "7", "9"), ("", "2", "3", "1"), ("", "8", "7", ""))):
        for key, text in zip(KEYS, texts):
            book.set_score(row, key, text)
    content = export_gradebook(INFO, "Nguyễn Thị Ánh", book)
    return load_workbook(io.BytesIO(content)).active


def values(sheet, row):
    return [c.value for c in sheet[row] if c.value is not None]


def test_excel_heading(sheet):
    found = {sheet.cell(r, 1).value: sheet.cell(r, 3).value for r in range(3, 10)}
    assert found == {
        "Năm học": "2025–2026",
        "Học kỳ": 1,
        "Mã môn": "IT01",
        "Tên môn": "Lập trình",
        "Số tín chỉ": 3,
        "Giảng viên": "Nguyễn Thị Ánh",
        "Trọng số": "Bài tập 20%, Giữa kỳ 30%, Cuối kỳ 50%",
    }


def test_excel_table(sheet):
    assert values(sheet, 11) == [
        "STT", "MSSV", "Họ tên", "Bài tập\n20%", "Giữa kỳ\n30%", "Cuối kỳ\n50%",
        "Tổng kết", "Điểm chữ", "Hệ 4", "Kết quả",
    ]
    assert values(sheet, 12) == [1, "23NS001", "An", 8, 7, 9, 8.2, "B", 3, "Đạt"]
    assert all(c.font.bold for c in sheet[11]) and sheet["D12"].border.left.style == "thin"
    assert sheet["G12"].number_format == "0.0"


def color(cell):
    return cell.fill.fgColor.rgb if cell.fill.fill_type else None


def test_excel_colors_only_failed_students(sheet):
    assert {color(c) for c in sheet[12]} == {None}
    assert len({color(c) for c in sheet[13]}) == 1 and color(sheet["A13"]) is not None
    assert {color(c) for c in sheet[14]} == {None}  # chưa đủ điểm thì không tô
    assert values(sheet, 14) == [3, "23NS003", "=2+1", 8, 7, "Chưa đủ điểm"]


def test_excel_name_is_never_a_formula(sheet):
    assert sheet["C13"].value == "=1+1" and sheet["C13"].data_type != "f"


# ---- PDF


def pages(*history):  # noqa: F811
    return lay_out(list(history), "Nguyễn Thị Ánh", TODAY)


def words(page):
    return [item for item in page if isinstance(item, Words)]


def texts(page):
    return [item.text for item in words(page)]


def big_class(size, **kwargs):
    return make_course(*[i % 100 / 10 for i in range(size)], **kwargs)


@pytest.mark.parametrize("terms", [1, 3])
def test_pdf_contains_every_chart(qt_app, terms):
    content = export_report(make_history(terms), "Nguyễn Thị Ánh", TODAY)
    assert content.startswith(b"%PDF-")
    assert content.count(b"/Subtype /Image") == 12


def test_pdf_text(qt_app):
    result = pages(big_class(40), make_course(5, year=2024))
    found = [text for page in result for text in texts(page)]
    for expected in (
        "Báo cáo phân tích kết quả học tập",
        "IT01 Môn, học kỳ 1, năm học 2025–2026",
        "Nguyễn Thị Ánh",
        "07/12/2026",
        "Chuyên cần 10%, Bài tập 20%, Giữa kỳ 20%, Cuối kỳ 50%",
        "Phân bố theo khoảng điểm",
        "Top 10 điểm cao nhất",
        "Xếp hạng cả lớp",
        "So sánh với lần dạy trước",
        "Biểu đồ xu hướng sĩ số và tỷ lệ đạt qua các kỳ",
        f"Trang 1/{len(result)}",
    ):
        assert expected in found
    for i in range(40):
        assert f"23NS{i:03}" in found


@pytest.mark.parametrize("terms, shown", [(1, 8), (2, 0)])
def test_pdf_chart_subtitle(qt_app, terms, shown):
    found = [text for page in pages(*make_history(terms)) for text in texts(page)]
    assert found.count("Cần ít nhất 2 kỳ để thấy xu hướng") == shown


def test_pdf_keeps_special_characters(qt_app):
    course = make_course(7)
    course.students[0].name = "<b>A & B</b>"
    assert any("<b>A & B</b>" in texts(page) for page in pages(course))


@pytest.mark.parametrize("size", [1, 12, 25, 120])
def test_short_sections_stay_on_one_page(qt_app, size):
    for page in pages(big_class(size), make_course(5, year=2024)):
        found = texts(page)
        assert ("So sánh với lần dạy trước" in found) == ("Số sinh viên đạt F" in found)
        assert ("Điểm trung bình từng thành phần" in found) == ("So với các thành phần khác" in found)


@pytest.mark.parametrize("size", [8, 12, 20, 37, 38, 39, 40, 41, 120])
def test_split_ranking_never_leaves_a_lonely_row(qt_app, size):
    """Bảng cả lớp được chia trang, nhưng không để sót một hai dòng ở trang sau."""
    result = pages(big_class(size), make_course(5, year=2024))
    start = next(i for i, p in enumerate(result) if "Xếp hạng cả lớp" in texts(p))
    found = texts(result[start])
    counts = [sum(t.startswith("23NS") for t in found[found.index("Xếp hạng cả lớp"):])]
    for page in result[start + 1 :]:
        counts.append(sum(t.startswith("23NS") for t in texts(page)))
    counts = [c for c in counts if c]
    assert sum(counts) == size and min(counts) >= 3


def test_long_table_repeats_its_header(qt_app):
    result = pages(big_class(120))
    ranking = [p for p in result if any(t.startswith("23NS") for t in texts(p))]
    assert len(ranking) > 2
    for page in ranking:
        found = texts(page)
        first = next(i for i, text in enumerate(found) if text.startswith("23NS"))
        assert "MSSV" in found[:first]


@pytest.mark.parametrize("size", [1, 12, 120])
def test_pdf_text_stays_inside_the_page(qt_app, size):
    """Chữ không tràn khung, không lấn chân trang, kể cả tên rất dài."""
    if qt_app.platformName() != "windows":
        pytest.skip("offscreen không có phông chữ thật để đo")
    long = "Nguyễn Hoàng Thị Phương Thảo Nguyên Công Tằng Tôn Nữ " * 2
    course = big_class(size)._replace(name="Phương pháp nghiên cứu khoa học và kỹ năng trình bày " * 3)
    for student in course.students[::2]:
        student.name = long.strip()
    for page in lay_out([course, make_course(5, year=2024)], long, TODAY):
        for item in words(page):
            rect = item.rect
            assert LEFT <= rect.left() and rect.right() <= LEFT + WIDTH + 0.01
            footer = rect.top() >= FOOTER_TOP
            assert footer or rect.bottom() <= BOTTOM + 0.01, item.text
            if not footer:
                needed = text_height(item.text, rect.width(), item.size, item.weight)
                assert needed <= rect.height() + 0.01, item.text


def test_pdf_uses_the_same_colors_as_the_app(qt_app):
    result = pages(make_course(9, 8, 7, 3), make_course(9, 3, year=2024))
    colors = {(w.text, w.color) for page in result for w in words(page)}
    assert ("A", theme.GRADE_TEXT["A"]) in colors and ("F", theme.GRADE_TEXT["F"]) in colors
    assert ("Tăng 0,75", theme.GOOD) in colors
    assert ("Không đổi", theme.INK) in colors


# ---- File


def test_export_name():
    assert export_name("Bang_diem", "IT 01/A", 2, 2025, ".xlsx") == "Bang_diem_IT-01-A_HK2_2025-2026.xlsx"


def test_write_to_locked_file(tmp_path, monkeypatch):
    def locked(*_):
        raise PermissionError

    monkeypatch.setattr("pathlib.Path.write_bytes", locked)
    with pytest.raises(ExportError, match="đang mở ở chương trình khác"):
        write_file(tmp_path / "a.xlsx", b"")


def test_write_to_missing_folder(tmp_path):
    with pytest.raises(ExportError, match="Không ghi được"):
        write_file(tmp_path / "khong-co" / "a.pdf", b"")


# ---- Nút xuất trên giao diện


@pytest.fixture
def page(window):  # noqa: F811
    return window.courses_section.course_page


@pytest.fixture
def save_as(monkeypatch):
    asked = []

    def save_as(path):
        def choose(_parent, _title, suggested, _filter):
            asked.append(suggested)
            return (str(path) if path else "", "")

        monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
        return asked

    return save_as


def save(qt_app, tab):  # noqa: F811
    tab.save_button.click()
    wait_until(qt_app, lambda: not tab.saving)


def test_buttons_follow_saved_state(qt_app, page, tab):  # noqa: F811
    assert page.excel_button.isEnabled()  # có sinh viên, đã lưu
    assert not page.pdf_button.isEnabled()  # chưa có điểm
    for row in range(3):
        put(tab, row, "8", "8", "8", "8")
    assert not page.excel_button.isEnabled() and not page.pdf_button.isEnabled()  # chưa lưu
    save(qt_app, tab)
    assert page.excel_button.isEnabled() and page.pdf_button.isEnabled()
    put(tab, 0, "")
    save(qt_app, tab)
    assert page.excel_button.isEnabled() and not page.pdf_button.isEnabled()


def test_export_excel_button(qt_app, page, save_as, tmp_path):
    asked = save_as(tmp_path / "diem")  # người dùng xóa mất đuôi .xlsx
    page.excel_button.click()
    path = tmp_path / "diem.xlsx"
    wait_until(qt_app, lambda: path.exists() and page.excel_button.text() == "Xuất Excel")
    assert asked[0].endswith("Bang_diem_IT01_HK1_2025-2026.xlsx")
    assert load_workbook(path).active["C12"].value == "An"


def test_export_pdf_button(qt_app, history, page, tab, save_as, tmp_path):  # noqa: F811
    for row in range(3):
        put(tab, row, "8", "8", "8", "8")
    save(qt_app, tab)
    history.value = make_history(2)
    path = tmp_path / "a.pdf"
    save_as(path)
    page.pdf_button.click()
    assert not page.pdf_button.isEnabled()
    wait_until(qt_app, lambda: page.pdf_button.isEnabled(), 30)
    assert path.read_bytes().startswith(b"%PDF-")


def test_cancelled_export_writes_nothing(page, save_as):
    save_as(None)
    page.excel_button.click()
    assert page.excel_button.isEnabled()


def test_teacher_name_follows_profile_changes(window, page):  # noqa: F811
    window.account_page.user_updated.emit(User(1, "gv01", "Tên Mới", "a@b.vn"))
    assert page.user.full_name == "Tên Mới"
