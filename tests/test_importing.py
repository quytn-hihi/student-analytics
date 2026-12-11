from datetime import datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook

from app.gradebook.gradebook import Gradebook, StudentRow
from app.gradebook.grading import KEYS
from app.importing.rules import (
    FileRow,
    ImportFileError,
    build_file_data,
    check_file,
    detect_field,
    guess_columns,
)
from app.importing.reader import read_file

HEADER = ("MSSV", "Họ tên", "Chuyên cần", "Bài tập", "Giữa kỳ", "Cuối kỳ")


@pytest.fixture
def book():
    return Gradebook(
        dict(zip(KEYS, (10, 20, 20, 50))),
        [StudentRow("23NS001", "Đã Có")],
        {"23NS099": "Trần Văn Cũ"},
    )


def check(book, *rows, header=HEADER):
    data = build_file_data([FileRow(i, tuple(r)) for i, r in enumerate((header, *rows), start=1)])
    return check_file(data, guess_columns(data.header), book)


def messages(preview):
    return [(i.number, i.column, i.value, i.reason) for i in preview.issues if i.is_error]


# ---- Nhận diện tiêu đề


@pytest.mark.parametrize(
    ("header", "field"),
    [
        ("MSSV", "code"), ("Mã SV", "code"), ("mã số sinh viên", "code"), ("Mã sinh viên", "code"),
        ("Họ tên", "name"), ("HỌ VÀ TÊN", "name"), ("Họ và tên sinh viên", "name"),
        ("Chuyên cần", "attendance"), ("Điểm CC", "attendance"), ("CC (10%)", "attendance"),
        ("Bài tập", "homework"), ("Điểm BT", "homework"),
        ("Giữa kỳ", "midterm"), ("Giữa kì", "midterm"), ("Điểm thi giữa kỳ", "midterm"),
        ("GK 20%", "midterm"), ("Cuối kỳ\n50%", "final"), ("Điểm CK", "final"),
        ("Họ tên", "name"),  # dấu tổ hợp
        ("STT", None), ("Ghi chú", None), ("", None), ("Điểm", None), ("Lớp", None),
    ],
)
def test_detect_field(header, field):
    assert detect_field(header) == field


def test_header_below_title_rows(book):
    data = build_file_data(
        [
            FileRow(1, ("TRƯỜNG ĐẠI HỌC", "")),
            FileRow(2, ("", "")),
            FileRow(3, ("STT", "Mã SV", "Họ và tên", "GK")),
            FileRow(4, ("1", "23NS010", "An", "8")),
        ]
    )
    assert data.header.number == 3
    preview = check_file(data, guess_columns(data.header), book)
    assert preview.can_import
    assert preview.students[0].scores["midterm"] == Decimal("8.0")


# ---- Kiểm tra dữ liệu


def test_valid_file(book):
    preview = check(book, (" 23ns010 ", "  Lê   Thị  B", "8", "7,5", "6.5", ""))
    assert preview.can_import and preview.issues == []
    student = preview.students[0]
    assert (student.code, student.name) == ("23NS010", "Lê Thị B")
    assert [student.scores[k] for k in KEYS] == [
        Decimal("8.0"), Decimal("7.5"), Decimal("6.5"), None,
    ]


def test_score_columns_are_optional(book):
    preview = check(book, ("23NS010", "B"), header=("MSSV", "Họ tên"))
    assert preview.can_import
    assert set(preview.students[0].scores.values()) == {None}


def test_spec_example_message(book):
    rows = [(f"23NS{i:03}", "B", "", "", "8", "") for i in range(100, 112)]
    preview = check(book, *rows, ("23NS200", "C", "", "", "11.5", ""))
    assert messages(preview) == [
        (14, "Giữa kỳ", "11.5", "Giá trị 11.5 vượt quá thang điểm 10")
    ]


@pytest.mark.parametrize(
    ("row", "column", "reason"),
    [
        (("", "B"), "MSSV", "MSSV trống"),
        (("23N010", "B"), "MSSV", "MSSV phải gồm"),
        (("23NS001", "B"), "MSSV", "đã có trong môn"),
        (("23NS010", "  "), "Họ tên", "Họ tên trống"),
        (("23NS099", "Người Khác"), "Họ tên", "họ tên Trần Văn Cũ"),
        (("23NS010", "B", "abc"), "Chuyên cần", "không phải là số"),
        (("23NS010", "B", "-1"), "Chuyên cần", "nhỏ hơn 0"),
        (("23NS010", "B", "", "", "", "10,1"), "Cuối kỳ", "vượt quá"),
    ],
)
def test_each_error(book, row, column, reason):
    preview = check(book, row)
    assert not preview.can_import
    [(number, got_column, _, got_reason)] = messages(preview)
    assert (number, got_column) == (2, column)
    assert reason in got_reason


def test_duplicate_inside_file(book):
    preview = check(book, ("23NS010", "B"), ("23ns010", "C"))
    assert messages(preview) == [(3, "MSSV", "23ns010", "Trùng MSSV với dòng 2")]


def test_missing_required_columns(book):
    preview = check(book, ("B", "8"), header=("Tên gọi", "GK"))
    assert messages(preview) == [
        (1, "MSSV", "", "Thiếu cột bắt buộc"),
        (1, "Họ tên", "", "Thiếu cột bắt buộc"),
    ]
    assert not preview.can_import


def test_same_column_chosen_twice(book):
    data = build_file_data([FileRow(1, HEADER), FileRow(2, ("23NS010", "B", "8"))])
    columns = guess_columns(data.header) | {"homework": 2}
    assert messages(check_file(data, columns, book))[0][3] == "Cột này đã được chọn cho Chuyên cần"


def test_score_in_zero_weight_column(book):
    book.weights.update(attendance=0, final=60)
    preview = check(book, ("23NS010", "B", "8"), ("23NS011", "C", ""))
    assert messages(preview) == [(2, "Chuyên cần", "8", "Cột Chuyên cần đang có trọng số 0%")]


def test_rounding_is_only_a_warning(book):
    preview = check(book, ("23NS010", "B", "7,25"))
    assert preview.can_import
    [issue] = preview.issues
    assert not issue.is_error and issue.reason == "Sẽ được làm tròn thành 7,3"
    assert preview.students[0].scores["attendance"] == Decimal("7.3")


def test_errors_listed_before_warnings(book):
    preview = check(book, ("23NS010", "B", "7,25"), ("23NS011", "C", "12"))
    assert [i.is_error for i in preview.issues] == [True, False]


def test_known_student_keeps_saved_name(book):
    preview = check(book, ("23NS099", "TRẦN VĂN CŨ"))
    assert preview.can_import
    assert preview.students[0].name == "Trần Văn Cũ"


def test_same_name_in_decomposed_unicode(book):
    preview = check(book, ("23NS099", "Trần Văn Cũ"))
    assert preview.can_import


def test_blank_rows_are_skipped_and_numbers_kept(book):
    preview = check(book, ("23NS010", "B"), ("", " "), ("xx", "C"))
    assert [m[0] for m in messages(preview)] == [4]


def test_header_only_cannot_be_imported(book):
    assert not check(book).can_import


# ---- Đọc file


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_read_csv(tmp_path, book, delimiter, encoding):
    path = tmp_path / "a.CSV"
    text = f"MSSV{delimiter}Họ tên{delimiter}GK\n23NS010{delimiter}Đỗ Á{delimiter}8.5\n"
    path.write_text(text, encoding=encoding)
    data = read_file(path)
    preview = check_file(data, guess_columns(data.header), book)
    assert preview.can_import
    assert preview.students[0].name == "Đỗ Á"
    assert preview.students[0].scores["midterm"] == Decimal("8.5")


def test_semicolon_csv_with_decimal_comma(tmp_path, book):
    path = tmp_path / "a.csv"
    path.write_text("MSSV;Họ tên;CC;BT\n23NS010;B;8,5;7,5\n", encoding="utf-8")
    data = read_file(path)
    assert data.rows[0].cells == ("23NS010", "B", "8,5", "7,5")


@pytest.mark.parametrize("encoding", ["cp1258", "utf-16"])
def test_other_encodings_are_refused(tmp_path, encoding):
    path = tmp_path / "a.csv"
    path.write_bytes("MSSV,Họ tên\n23NS010,Đỗ\n".encode(encoding, errors="replace"))
    with pytest.raises(ImportFileError, match="UTF-8"):
        read_file(path)


def test_read_excel(tmp_path, book):
    workbook = Workbook()
    workbook.active.title = "Ghi chú"
    sheet = workbook.create_sheet("Điểm")
    sheet.append(["Lớp 23NS"])
    sheet.append([])
    sheet.append(["STT", "MSSV", "Họ tên", "CC", "BT", "GK", "CK"])
    sheet.append([1, "23NS010", "An", 8, 7.5, 8.300000000000001, None])
    sheet.append([])
    sheet.append([2, "23NS011", "Bình", 8, datetime(2026, 5, 8), 9, "10"])
    path = tmp_path / "a.xlsx"
    workbook.save(path)

    data = read_file(path)
    assert data.header.number == 3
    preview = check_file(data, guess_columns(data.header), book)
    assert messages(preview) == [
        (6, "Bài tập", "08/05/2026", "Giá trị 08/05/2026 không phải là số")
    ]
    assert preview.students[0].scores["midterm"] == Decimal("8.3")
    assert all(i.is_error for i in preview.issues)  # 8.300000000000001 không bị coi là làm tròn


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        ("a.xls", b"", "Chỉ nhận"),
        ("a.xlsx", b"khong phai excel", "Không đọc được file Excel"),
        ("a.csv", b"", "không có dữ liệu"),
        ("a.csv", b" , \n,,\n", "không có dữ liệu"),
    ],
)
def test_unreadable_files(tmp_path, name, content, reason):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(ImportFileError, match=reason):
        read_file(path)


def test_empty_workbook(tmp_path):
    path = tmp_path / "a.xlsx"
    Workbook().save(path)
    with pytest.raises(ImportFileError, match="không có dữ liệu"):
        read_file(path)


def test_missing_file(tmp_path):
    with pytest.raises(ImportFileError, match="Không mở được"):
        read_file(tmp_path / "khong-co.csv")
