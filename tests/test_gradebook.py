from decimal import Decimal

import pytest

from app.gradebook.gradebook import Gradebook, InvalidScore, StudentRow
from app.gradebook.grading import KEYS
from app.gradebook.students import check_code, name_key, normalize_code
from app.common.validation import FormError


@pytest.fixture
def book():
    return Gradebook(
        dict(zip(KEYS, (10, 20, 20, 50))),
        [StudentRow("23NS001", "An"), StudentRow("23NS002", "Bình")],
        {"23NS099": "Đã Học Môn Khác"},
    )


def fill(book, row, *texts):
    for key, text in zip(KEYS, texts):
        book.set_score(row, key, text)


@pytest.mark.parametrize(
    "names",
    [
        # Tên trước, trùng tên mới xét họ rồi tên đệm
        ["Trần Văn An", "Lê Thị Bình", "Bùi Anh Chi"],
        ["Bùi Văn An", "Đỗ Văn An", "Nguyễn Gia An", "Nguyễn Thị An", "Trần Bảo An"],
        ["An", "Lê An", "Lê Bảo An", "Lê Bảo Châu An"],
        # Chữ cái tiếng Việt: a ă â, d đ, e ê, o ô ơ, u ư
        ["An", "Ăn", "Ân", "Bi", "Dung", "Đông", "En", "Ên", "Oa", "Ôn", "Ơn", "Un", "Ưng", "Vi"],
        # Dấu thanh: ngang, huyền, hỏi, ngã, sắc, nặng
        ["Ha", "Hà", "Hả", "Hã", "Há", "Hạ", "Hai", "Hân"],
        # Dấu thanh chỉ xét khi chữ cái giống hết nhau
        ["Hạ", "Hai", "Hàn", "Hòa", "Hoàn", "Hoằng"],
        # Trùng tên thì họ cũng xếp kiểu tiếng Việt
        ["Dương Thị Mai", "Đặng Thị Mai", "Nguyên Thị Mai", "Nguyễn Thị Mai"],
    ],
)
def test_vietnamese_name_order(names):
    assert sorted(reversed(names), key=name_key) == names


def test_name_order_ignores_case_and_unicode_form():
    import unicodedata

    assert name_key("NGUYỄN VĂN ẤN") == name_key("nguyễn văn ấn")
    assert name_key(unicodedata.normalize("NFD", "Nguyễn Ưng Đậu")) == name_key("Nguyễn Ưng Đậu")
    assert name_key("Lê Hoà") == name_key("Lê Hòa")  # hai cách đặt dấu
    assert name_key("") == ()


def test_rows_are_sorted_from_every_source(book):
    def order():
        return [(row.code, row.name) for row in book.rows]

    rows = [StudentRow("23NS002", "Lê An"), StudentRow("23NS003", "Bùi Ân"), StudentRow("23NS001", "Lê An")]
    book = Gradebook(dict(zip(KEYS, (10, 20, 20, 50))), rows)
    # Mở môn; trùng cả họ tên thì xét MSSV
    assert order() == [("23NS001", "Lê An"), ("23NS002", "Lê An"), ("23NS003", "Bùi Ân")]
    # Thêm
    assert book.add([StudentRow("23NS009", "Vũ An"), StudentRow("23NS008", "Đỗ An")]) == 0
    assert [row.code for row in book.rows] == ["23NS008", "23NS001", "23NS002", "23NS009", "23NS003"]
    # Đổi tên: điểm đi theo sinh viên
    fill(book, 1, "8", "7", "6", "5")
    assert book.rename(1, "23NS001", "Lê Yến") == 4
    assert book.rows[4].scores["final"] == Decimal("5.0")


def test_sorting_is_not_an_unsaved_change():
    rows = [StudentRow("23NS001", "Yến"), StudentRow("23NS002", "An")]
    assert not Gradebook(dict(zip(KEYS, (10, 20, 20, 50))), rows).is_dirty


def test_missing_scores_can_still_be_saved(book):
    fill(book, 0, "8", "7", "6,5", "")
    assert book.is_dirty
    assert book.problem is None
    assert book.result(0) is None


@pytest.mark.parametrize(
    ("final", "message"),
    [(40, "Tổng: 90%, còn thiếu 10%"), (60, "Tổng: 110%, thừa 10%"), (50, "Tổng: 100%")],
)
def test_weights_message(book, final, message):
    book.weights["final"] = final
    assert book.weights_message == message
    assert (book.problem is None) == (final == 50)


def test_no_results_while_weights_are_wrong(book):
    fill(book, 0, "8", "7", "6", "7")
    assert book.result(0)
    book.weights["final"] = 40
    assert book.result(0) is None


def test_invalid_score_blocks_saving(book):
    fill(book, 0, "8", "11", "x", "7")
    assert book.rows[0].scores["homework"] == InvalidScore(
        "11", "Giá trị 11 vượt quá thang điểm 10"
    )
    assert book.problem == "Có 2 ô điểm không hợp lệ"
    assert not book.is_incomplete(0) and book.is_incomplete(1)
    assert book.result(0) is None
    fill(book, 0, "8", "10", "9", "7")
    assert book.problem is None


def test_zero_weight_column_is_dropped(book):
    """Cột 0% không được tính, không chặn Lưu và không được ghi vào CSDL."""
    fill(book, 0, "abc", "8", "8", "8")
    book.weights.update(attendance=0, final=60)
    assert [c.key for c in book.active] == ["homework", "midterm", "final"]
    assert book.problem is None
    assert book.result(0).total == Decimal("8.0")
    assert book.snapshot().students[0].scores[0] is None


def test_dirty_compares_content(book):
    assert not book.is_dirty
    book.set_score(0, "final", "8")
    assert book.is_dirty
    book.set_score(0, "final", "")
    assert not book.is_dirty
    book.rows.append(StudentRow("23NS000", "Cường"))
    book.remove([2])
    assert not book.is_dirty


def test_weights_lock_after_first_saved_score(book):
    book.set_score(0, "final", "0")
    assert not book.weights_locked  # mới nhập, chưa lưu
    book.mark_saved(book.snapshot())
    assert book.weights_locked
    assert not book.is_dirty
    book.set_score(0, "final", "")
    book.mark_saved(book.snapshot())
    assert not book.weights_locked


def test_edits_made_while_saving_stay_unsaved(book):
    book.set_score(0, "final", "8")
    sent = book.snapshot()
    book.set_score(1, "final", "9")
    book.mark_saved(sent)
    assert book.is_dirty


def test_remove_several_rows(book):
    book.rows.append(StudentRow("23NS003", "Chi"))
    book.remove([0, 2, 0])
    assert [r.code for r in book.rows] == ["23NS002"]


def test_check_student(book):
    assert book.check_student(" 23ns 010 ", "  Trần   Văn A ") == ("23NS010", "Trần Văn A")
    with pytest.raises(FormError) as error:
        book.check_student("23NS002", "X")
    assert "dòng 2" in error.value.errors["code"]
    assert book.check_student("23NS002", "X", editing=1) == ("23NS002", "X")
    with pytest.raises(FormError) as error:
        book.check_student("", " ")
    assert set(error.value.errors) == {"code", "name"}


def test_locked_name(book):
    assert book.locked_name("23NS099") == "Đã Học Môn Khác"
    assert book.locked_name("23NS098") is None
    book.rows.append(StudentRow("23NS099", "Đã Học Môn Khác"))
    assert book.locked_name("23NS099", editing=2) is None  # sửa tên sinh viên đó
    assert book.locked_name("23NS099", editing=0) == "Đã Học Môn Khác"


@pytest.mark.parametrize("text", ["23NS083", "23ns083", " 23 NS 083 "])
def test_valid_codes(text):
    assert check_code(normalize_code(text)) is None


@pytest.mark.parametrize("text", ["", "23NS83", "2NS083", "23N083", "23NSS083", "23NS0834", "23ĐS083"])
def test_invalid_codes(text):
    assert check_code(normalize_code(text))
