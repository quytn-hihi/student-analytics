"""Biểu mẫu năm học và môn học, dùng trong FormDialog."""

from PyQt6.QtCore import pyqtSignal

from app.courses.rules import (
    MAX_YEAR,
    MIN_YEAR,
    SEMESTERS,
    AcademicYear,
    Course,
    format_year,
)
from app.courses import queries as course_queries
from app.common.database import Database
from app.shared_ui.form import Form


class YearForm(Form):
    succeeded = pyqtSignal(object)  # id năm học

    def __init__(self, db: Database, user_id: int, start_year: int, year_id: int | None = None):
        """`year_id` là None thì thêm mới; `start_year` là năm điền sẵn."""
        adding = year_id is None
        super().__init__(
            "Thêm năm học mới" if adding else "Sửa năm học",
            "Tạo năm học" if adding else "Lưu thay đổi",
            "Đang lưu…",
        )
        self.db, self.user_id, self.year_id = db, user_id, year_id
        spin = self.add_spin("year", "Năm bắt đầu *", MIN_YEAR, MAX_YEAR, start_year).edit
        preview = self.add_read_only(
            "preview",
            "Năm học được tạo (tự sinh Học kỳ 1 và Học kỳ 2)" if adding else "Năm học sau khi sửa",
        ).edit
        spin.valueChanged.connect(lambda value: preview.setText(format_year(value)))
        preview.setText(format_year(start_year))

    def submit(self):
        text = format_year(self.value("year"))
        if self.year_id is None:
            work = lambda: course_queries.add_year(self.db, self.user_id, text)  # noqa: E731
        else:
            work = lambda: course_queries.update_year(  # noqa: E731
                self.db, self.user_id, self.year_id, text
            )
        self.start(work, self.succeeded.emit)


class CourseForm(Form):
    succeeded = pyqtSignal(object)  # (id môn, id năm học, số học kỳ)

    def __init__(
        self,
        db: Database,
        user_id: int,
        years: list[AcademicYear],
        year: AcademicYear,
        semester: int,
        course: Course | None = None,
    ):
        """`course` là None thì thêm mới; năm và học kỳ chọn sẵn theo trang."""
        super().__init__(
            "Sửa môn học" if course else "Thêm môn học",
            "Lưu thay đổi" if course else "Thêm môn học",
            "Đang lưu…",
        )
        self.db, self.user_id = db, user_id
        self.years = {y.id: y for y in years}
        self.course_id = course.id if course else None

        row = self.add_row()
        self.add_field("code", "Mã môn học", row=row)
        self.add_field("credits", "Số tín chỉ", row=row)
        self.add_field("name", "Tên môn học")
        row = self.add_row()
        self.add_combo("year", "Năm học", [(y.name, y.id) for y in years], year.id, row)
        self.add_combo(
            "semester", "Học kỳ", [(f"Học kỳ {n}", n) for n in SEMESTERS], semester, row
        )
        if course:
            self.set_value("code", course.code)
            self.set_value("name", course.name)
            self.set_value("credits", str(course.credits))

    def submit(self):
        year_id, semester = self.value("year"), self.value("semester")
        semester_id = self.years[year_id].semesters[semester]
        code, name, credits = (self.value(n) for n in ("code", "name", "credits"))
        self.start(
            lambda: course_queries.save_course(
                self.db, self.user_id, self.course_id, semester_id, code, name, credits
            ),
            lambda course_id: self.succeeded.emit((course_id, year_id, semester)),
        )
