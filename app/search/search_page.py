"""Trang Tìm kiếm: lọc theo năm học, học kỳ, môn; tìm theo MSSV và họ tên."""

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout
from qfluentwidgets import ComboBox, PushButton, SearchLineEdit

from app.accounts.rules import User
from app.courses.rules import SEMESTERS, format_year
from app.search.rules import Filters, SearchRow
from app.search import queries
from app.common.database import Database, DatabaseError
from app.shared_ui import theme
from app.shared_ui.page import BasePage
from app.shared_ui.tasks import run_task
from app.shared_ui.form import make_label
from app.shared_ui.grid import LEFT, Column, Grid

COLUMNS = [
    Column("MSSV", 100, LEFT),
    Column("Họ tên", 180, LEFT, stretch=True),
    Column("Môn", 220, LEFT, stretch=True),
    Column("Kỳ", 170, LEFT),
    Column("Tổng kết", 90),
    Column("Trạng thái", 120, status=True),
]
MAX_LABEL = 34  # số ký tự tối đa của tên môn trong ô chọn


class SearchPage(BasePage):
    course_opened = pyqtSignal(object)  # SearchRow

    def __init__(self, db: Database, user: User, parent=None):
        super().__init__("searchPage", "Tìm kiếm", parent)
        self.db, self.user_id = db, user.id
        self.all_rows: list[SearchRow] = []
        self.rows: list[SearchRow] = []
        self._loaded = False
        self._request = 0

        self.search_box = SearchLineEdit(self)
        self.search_box.setPlaceholderText("MSSV hoặc họ tên")
        self.search_box.setAccessibleName("Tìm theo MSSV hoặc họ tên")
        self.search_box.textChanged.connect(self._refresh)
        self.year_box = self._combo("Năm học", self._on_term_changed)
        self.semester_box = self._combo("Học kỳ", self._on_term_changed)
        self.course_box = self._combo("Môn học", self._refresh)
        self._fill(
            self.semester_box,
            [("Tất cả học kỳ", None), *((f"Học kỳ {n}", n) for n in SEMESTERS)],
        )

        filters = QHBoxLayout()
        filters.setSpacing(12)
        for caption, widget, stretch in (
            ("Tìm sinh viên", self.search_box, 3),
            ("Năm học", self.year_box, 2),
            ("Học kỳ", self.semester_box, 2),
            ("Môn học", self.course_box, 3),
        ):
            column = QVBoxLayout()
            column.setSpacing(4)
            label = make_label(caption, theme.SIZE_BODY, theme.INK)
            label.setBuddy(widget)
            column.addWidget(label)
            column.addWidget(widget)
            filters.addLayout(column, stretch)

        self.status = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.retry_button = PushButton("Thử lại", self)
        self.retry_button.clicked.connect(self.load)
        self.retry_button.hide()
        self.table = Grid(self)
        self.table.setAccessibleName("Kết quả tìm kiếm")
        self.table.set_content(COLUMNS, [])
        self.table.setCursor(Qt.CursorShape.PointingHandCursor)
        self.table.clicked.connect(lambda index: self._open(index.row()))
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            shortcut = QShortcut(QKeySequence(key), self.table)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(lambda: self._open(self.table.currentIndex().row()))

        self.body.setAlignment(Qt.AlignmentFlag(0))
        self.body.addLayout(filters)
        self.body.addWidget(self.status)
        self.body.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.table, 1)

    def _combo(self, name: str, on_change) -> ComboBox:
        box = ComboBox(self)
        box.setAccessibleName(name)
        box.currentIndexChanged.connect(lambda _: on_change())
        return box

    @staticmethod
    def _fill(box: ComboBox, options: list[tuple[str, Any]]):
        """Đặt lại danh sách chọn; giữ lựa chọn cũ nếu vẫn còn, không thì chọn mục đầu."""
        selected = box.currentData() if box.count() else None
        blocked = box.blockSignals(True)
        box.clear()
        for text, data in options:
            box.addItem(text if len(text) <= MAX_LABEL else text[: MAX_LABEL - 1] + "…", userData=data)
        box.setCurrentIndex(max(0, box.findData(selected)))
        box.blockSignals(blocked)

    # ---- Tải dữ liệu

    def showEvent(self, e):
        super().showEvent(e)
        self.load()  # bảng điểm có thể vừa đổi
        self.search_box.setFocus()

    def load(self):
        self._request += 1
        request = self._request
        self.retry_button.hide()
        if not self._loaded:
            self.status.setText("Đang tải…")

        def done(rows):
            if request == self._request:
                self._loaded = True
                self.all_rows = rows
                self._fill_years()
                self._fill_courses()
                self._refresh()

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            if request == self._request:
                self.status.setText(str(error))
                self.retry_button.show()

        run_task(self, lambda: queries.load_all(self.db, self.user_id), done, failed)

    def _fill_years(self):
        years = sorted({row.start_year for row in self.all_rows}, reverse=True)
        self._fill(
            self.year_box, [("Tất cả năm học", None), *((format_year(y), y) for y in years)]
        )

    def _fill_courses(self):
        """Chỉ liệt kê các môn có trong năm học và học kỳ đang chọn."""
        filters = self.filters
        courses: dict[str, str] = {}
        for row in self.all_rows:  # kỳ mới nhất đứng đầu, nên lấy tên môn mới nhất
            if filters.matches_course(row):
                courses.setdefault(row.course_code, row.course)
        self._fill(
            self.course_box,
            [("Tất cả môn học", None), *((courses[code], code) for code in sorted(courses))],
        )

    # ---- Lọc

    @property
    def filters(self) -> Filters:
        return Filters(
            self.year_box.currentData(),
            self.semester_box.currentData(),
            self.course_box.currentData(),
            self.search_box.text(),
        )

    def _on_term_changed(self):
        self._fill_courses()
        self._refresh()

    def _refresh(self):
        if not self._loaded:
            return
        self.rows = self.filters.apply(self.all_rows)
        self.table.set_content(
            COLUMNS,
            [
                [r.student_code, r.student_name, r.course, r.term, r.total_text, r.status]
                for r in self.rows
            ],
            failed={i for i, r in enumerate(self.rows) if r.is_failed},
        )
        self.table.scrollToTop()
        if not self.all_rows:
            self.status.setText("Chưa có sinh viên nào. Hãy nhập bảng điểm ở mục Môn học trước.")
        elif not self.rows:
            self.status.setText("Không tìm thấy sinh viên nào.")
        else:
            self.status.setText(f"{len(self.rows)} kết quả. Bấm vào một dòng để mở môn học.")

    def _open(self, row: int):
        if 0 <= row < len(self.rows):
            self.course_opened.emit(self.rows[row])
