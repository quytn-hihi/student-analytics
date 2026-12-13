"""Phần chọn năm học, học kỳ và môn trên thanh bên trái."""

from datetime import date
from typing import Any, Callable, NamedTuple

from PyQt6.QtCore import QPoint, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QAbstractItemView, QHBoxLayout, QListWidgetItem, QVBoxLayout, QWidget
from qfluentwidgets import (
    Action,
    ComboBox,
    FluentIcon,
    ListWidget,
    MenuAnimationType,
    PushButton,
    RoundMenu,
    SegmentedWidget,
    TableItemDelegate,
    TransparentToolButton,
    getFont,
)

from app.accounts.rules import User
from app.courses.rules import SEMESTERS, AcademicYear, Course, suggest_year
from app.courses import queries
from app.common.database import Database, DatabaseError
from app.shared_ui import theme
from app.shared_ui.confirm import confirm_delete
from app.courses.course_forms import CourseForm, YearForm
from app.shared_ui.form_dialog import FormDialog
from app.shared_ui.tasks import run_task
from app.shared_ui.form import make_label

NO_UNDO = "Thao tác này không hoàn tác được."
ITEM_HEIGHT = 52
MENU_WIDTH = 32  # vùng bấm của dấu ⋯ ở cuối mỗi môn

Then = Callable[[], None] | None


class Guide(NamedTuple):
    """Hướng dẫn hiện bên phải khi học kỳ chưa có gì để mở."""

    title: str
    note: str
    button: str
    action: Callable[[], None]


class CourseDelegate(TableItemDelegate):
    """Mỗi môn hai dòng: tên môn; mã môn và số sinh viên. Dấu ⋯ hiện ở môn đang mở hoặc rê chuột."""

    def sizeHint(self, option, index):
        return QSize(0, ITEM_HEIGHT)

    def paint(self, painter: QPainter, option, index):
        view = self.parent()
        course = view.courses[index.row()]
        is_open = course.id == view.open_id
        is_hovered = self.hoverRow == index.row()
        is_focused = view.by_keyboard and view.hasFocus() and view.currentRow() == index.row()
        rect = option.rect.adjusted(0, 1, 0, -1)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if is_open or is_hovered:
            painter.setBrush(QColor(0, 0, 0, 14 if is_open else 8))
            painter.drawRoundedRect(rect, 5, 5)
        if is_open:
            painter.setBrush(QColor(theme.ACCENT))
            painter.drawRoundedRect(QRect(rect.left(), rect.top() + 14, 3, rect.height() - 28), 1.5, 1.5)
        if is_focused:
            painter.setPen(QColor(theme.ACCENT))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)

        area = rect.adjusted(12, 6, -MENU_WIDTH, -6)
        half = area.height() // 2
        weight = QFont.Weight.DemiBold if is_open else QFont.Weight.Normal
        self._draw_line(painter, area.adjusted(0, 0, 0, -half), course.name, 14, theme.INK, weight)
        details = f"{course.code}, {course.student_count} sinh viên"
        self._draw_line(painter, area.adjusted(0, half, 0, 0), details, 12, theme.INK_MUTED)
        if is_open or is_hovered:
            icon = QRectF(rect.right() - 24, rect.center().y() - 7, 16, 16)
            FluentIcon.MORE.render(painter, icon)
        painter.restore()

    @staticmethod
    def _draw_line(painter, area, text, size, color, weight=QFont.Weight.Normal):
        painter.setFont(getFont(size, weight))
        painter.setPen(QColor(color))
        text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, area.width())
        painter.drawText(area, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)


class CourseList(ListWidget):
    """Danh sách môn. Dòng sáng theo môn đang mở thật (`open_id`), không theo dòng vừa bấm."""

    chosen = pyqtSignal(int)  # số dòng
    menu_requested = pyqtSignal(int, QPoint)  # số dòng, vị trí trên màn hình

    def __init__(self, parent=None):
        super().__init__(parent)
        self.courses: list[Course] = []
        self.open_id: int | None = None
        self.by_keyboard = False  # đang chọn bằng bàn phím thì mới viền dòng hiện tại
        self._pressed_at = QPoint()
        self.setItemDelegate(CourseDelegate(self))
        self.setAccessibleName("Môn học")
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.clicked.connect(lambda index: self._on_clicked(index.row()))

    def set_courses(self, courses: list[Course]):
        self.courses = courses
        self.clear()
        for course in courses:
            item = QListWidgetItem(course.name)
            item.setToolTip(f"{course.code} {course.name}")
            self.addItem(item)

    def set_open(self, course_id: int | None):
        self.open_id = course_id
        for row, course in enumerate(self.courses):
            if course.id == course_id:
                self.scrollToItem(self.item(row))
        self.viewport().update()

    def menu_area(self, row: int) -> QRect:
        rect = self.visualItemRect(self.item(row))
        return QRect(rect.right() - MENU_WIDTH, rect.top(), MENU_WIDTH, rect.height())

    def mousePressEvent(self, e):
        self._pressed_at = e.pos()
        self.by_keyboard = False
        super().mousePressEvent(e)

    def focusInEvent(self, e):
        self.by_keyboard = e.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
        )
        super().focusInEvent(e)

    def _on_clicked(self, row: int):
        area = self.menu_area(row)
        if area.contains(self._pressed_at):
            self.menu_requested.emit(row, self.viewport().mapToGlobal(area.bottomLeft()))
        else:
            self.chosen.emit(row)

    def keyPressEvent(self, e):
        self.by_keyboard = True
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentRow() >= 0:
            self.chosen.emit(self.currentRow())
        else:
            super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        index = self.indexAt(e.pos())
        if index.isValid():
            self.menu_requested.emit(index.row(), e.globalPos())


class CoursePanel(QWidget):
    course_chosen = pyqtSignal(object)  # Course: giảng viên bấm vào môn
    course_suggested = pyqtSignal(object)  # Course hoặc None: môn đầu tiên của kỳ vừa chọn
    course_edited = pyqtSignal(int)  # id môn
    course_deleted = pyqtSignal(int)  # id môn
    year_edited = pyqtSignal(object)  # AcademicYear, trước khi sửa
    year_deleted = pyqtSignal(object)  # AcademicYear
    notified = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, db: Database, user: User, parent=None):
        super().__init__(parent)
        self.db, self.user_id = db, user.id
        self.years: list[AcademicYear] = []
        self.semester = SEMESTERS[0]
        self._opened_id: int | None = None
        self._loaded = False
        self._busy = False
        self._request = 0

        self.year_box = ComboBox(self)
        self.year_box.setAccessibleName("Năm học")
        self.year_box.setPlaceholderText("Chưa có năm học")
        self.year_box.currentIndexChanged.connect(lambda _: self._load_courses(self._suggest_first))
        self.year_menu_button = self._tool(FluentIcon.MORE, "Thêm, sửa, xóa năm học")
        self.year_menu_button.clicked.connect(self._show_year_menu)

        self.semester_switch = SegmentedWidget(self)
        for number in SEMESTERS:
            self.semester_switch.addItem(str(number), f"Học kỳ {number}")
        self.semester_switch.setCurrentItem(str(self.semester))
        self.semester_switch.currentItemChanged.connect(self._on_semester_changed)

        self.add_course_button = self._tool(FluentIcon.ADD, "Thêm môn học")
        self.add_course_button.clicked.connect(lambda: self.add_course())
        self.list = CourseList(self)
        self.list.chosen.connect(lambda row: self.course_chosen.emit(self.courses[row]))
        self.list.menu_requested.connect(self._show_course_menu)

        self.status = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.status.setWordWrap(True)
        self.retry_button = PushButton("Thử lại", self)
        self.retry_button.clicked.connect(lambda: self.reload(then=self._suggest_first))

        year_row = QHBoxLayout()
        year_row.setSpacing(4)
        year_row.addWidget(self.year_box, 1)
        year_row.addWidget(self.year_menu_button)
        heading = QHBoxLayout()
        heading.addWidget(make_label("Môn học", theme.SIZE_BODY, theme.INK, QFont.Weight.DemiBold))
        heading.addStretch()
        heading.addWidget(self.add_course_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(8)
        layout.addLayout(year_row)
        layout.addWidget(self.semester_switch)
        layout.addSpacing(4)
        layout.addLayout(heading)
        layout.addWidget(self.status)
        layout.addWidget(self.retry_button)
        layout.addWidget(self.list, 1)
        self._show_status("")
        self._update_buttons()

    def _tool(self, icon: FluentIcon, name: str) -> TransparentToolButton:
        button = TransparentToolButton(icon, self)
        button.setToolTip(name)
        button.setAccessibleName(name)
        return button

    # ---- Trạng thái

    @property
    def courses(self) -> list[Course]:
        return self.list.courses

    @property
    def current_year(self) -> AcademicYear | None:
        position = self.year_box.currentIndex()
        return self.years[position] if 0 <= position < len(self.years) else None

    @property
    def guide(self) -> Guide:
        year = self.current_year
        if year is None:
            return Guide(
                "Chưa có năm học nào",
                "Thêm năm học trước, sau đó thêm môn vào từng học kỳ.",
                "Thêm năm học",
                self.add_year,
            )
        return Guide(
            f"Học kỳ {self.semester} chưa có môn học nào",
            f"Năm học {year.name}",
            "Thêm môn học",
            self.add_course,
        )

    def set_open(self, course_id: int | None, is_shown: bool):
        """Làm sáng môn đang mở. `is_shown` là False khi đang xem trang khác, như Tìm kiếm."""
        self._opened_id = course_id
        self.list.set_open(course_id if is_shown else None)

    def _update_buttons(self):
        has_year = self.current_year is not None
        self.year_menu_button.setEnabled(self._loaded)
        self.year_box.setEnabled(has_year)
        self.semester_switch.setEnabled(has_year)
        self.add_course_button.setEnabled(has_year)

    def _show_status(self, text: str, retry: bool = False):
        self.status.setText(text)
        self.status.setVisible(bool(text))
        self.retry_button.setVisible(retry)

    # ---- Tải dữ liệu

    def showEvent(self, e):
        super().showEvent(e)
        if self._request == 0:
            self.reload(then=self._suggest_at_start)

    def reload(
        self,
        year_id: int | None = None,
        semester: int | None = None,
        start_year: int | None = None,
        then: Then = None,
    ):
        """Tải lại năm học và môn. Chọn năm theo id hoặc năm bắt đầu; bỏ trống thì giữ nguyên.

        `then` được gọi khi danh sách môn đã hiện.
        """
        if year_id is None and start_year is None and self.current_year:
            year_id = self.current_year.id
        if not self._loaded:
            self._show_status("Đang tải…")

        def done(years: list[AcademicYear]):
            self._loaded = True
            if semester is not None:
                self._set_semester(semester)
            self._show_years(years, year_id, start_year)
            self._load_courses(then)

        self._load(lambda: queries.list_years(self.db, self.user_id), done)

    def go_to(self, start_year: int, semester: int):
        """Chuyển danh sách tới một học kỳ mà không mở môn nào."""
        self.reload(start_year=start_year, semester=semester)

    def refresh(self):
        """Cập nhật số sinh viên sau khi lưu bảng điểm."""
        self._load_courses(quiet=True)

    def _show_years(self, years: list[AcademicYear], year_id: int | None, start_year: int | None):
        self.years = years

        def fill():
            self.year_box.clear()
            for year in years:
                self.year_box.addItem(f"Năm học {year.name}")
            found = [
                i for i, y in enumerate(years) if y.id == year_id or y.start_year == start_year
            ]
            self.year_box.setCurrentIndex(found[0] if found else (0 if years else -1))

        self._quietly(self.year_box, fill)

    def _set_semester(self, semester: int):
        self.semester = semester
        self._quietly(
            self.semester_switch, lambda: self.semester_switch.setCurrentItem(str(semester))
        )

    def _load_courses(self, then: Then = None, quiet: bool = False):
        """`quiet`: giữ danh sách cũ trong lúc tải."""
        year = self.current_year
        if not quiet:
            self.list.set_courses([])
        self._update_buttons()
        if year is None:
            self._request += 1  # bỏ kết quả của lần tải đang dở
            self._show_status("")
            if then:
                then()
            return

        if not quiet:
            self._show_status("Đang tải…")
        semester_id = year.semesters[self.semester]

        def done(courses: list[Course]):
            self.list.set_courses(courses)
            self.list.set_open(self.list.open_id)
            self._show_status("" if courses else "Chưa có môn nào")
            if then:
                then()

        self._load(lambda: queries.list_courses(self.db, self.user_id, semester_id), done)

    def _load(self, work: Callable[[], Any], on_done: Callable[[Any], None]):
        """Tải ở luồng phụ; chỉ nhận kết quả của lần tải mới nhất."""
        self._request += 1
        request = self._request

        def done(result):
            if request == self._request:
                on_done(result)

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            if request == self._request:
                self._show_status(str(error), retry=True)

        run_task(self, work, done, failed)

    @staticmethod
    def _quietly(widget: QWidget, change: Callable[[], None]):
        """Đổi lựa chọn bằng code mà không kích hoạt tải lại."""
        blocked = widget.blockSignals(True)
        change()
        widget.blockSignals(blocked)

    def _on_semester_changed(self, key: str):
        if int(key) != self.semester:
            self.semester = int(key)
            self._load_courses(self._suggest_first)

    # ---- Mở môn

    def _suggest_first(self):
        self.course_suggested.emit(self.courses[0] if self.courses else None)

    def _suggest_at_start(self):
        """Lúc mới đăng nhập: Học kỳ 1 trống thì thử Học kỳ 2."""
        if self.courses or self.current_year is None:
            self._suggest_first()
            return

        def if_still_empty():
            if self.courses:
                self._suggest_first()
            else:
                self._set_semester(SEMESTERS[0])
                self._load_courses(self._suggest_first)

        self._set_semester(SEMESTERS[1])
        self._load_courses(if_still_empty)

    def _choose(self, course_id: int):
        for course in self.courses:
            if course.id == course_id:
                self.course_chosen.emit(course)

    # ---- Năm học

    def _show_year_menu(self):
        has_year = self.current_year is not None
        self._popup(
            [
                (FluentIcon.ADD, "Thêm năm học", self.add_year, True),
                (FluentIcon.EDIT, "Sửa năm học", self.edit_year, has_year),
                (FluentIcon.DELETE, "Xóa năm học", self.delete_year, has_year),
            ],
            self.year_menu_button.mapToGlobal(QPoint(0, self.year_menu_button.height())),
        )

    def add_year(self):
        start = suggest_year([y.start_year for y in self.years], date.today())
        year_id = FormDialog(YearForm(self.db, self.user_id, start), self).run()
        if year_id is not None:
            self.notified.emit("Đã thêm năm học")
            self.reload(year_id, SEMESTERS[0], then=self._suggest_first)

    def edit_year(self):
        year = self.current_year
        form = YearForm(self.db, self.user_id, year.start_year, year.id)
        if FormDialog(form, self).run() is not None:
            self.notified.emit("Đã lưu năm học")
            self.year_edited.emit(year)
            self.reload(year.id)

    def delete_year(self):
        year = self.current_year

        def ask(usage: queries.Usage):
            if usage.courses:
                loss = (
                    f"Năm học này có {usage.courses} môn và {usage.students} sinh viên."
                    " Các học kỳ, môn, sinh viên và điểm trong năm sẽ bị xóa theo."
                )
            else:
                loss = "Năm học này chưa có môn nào."
            if confirm_delete(
                self, f"Xóa năm học {year.name}?", f"{loss} {NO_UNDO}", "Xóa năm học"
            ):
                self._act(lambda: queries.delete_year(self.db, self.user_id, year.id), done)

        def done(_):
            self.notified.emit(f"Đã xóa năm học {year.name}")
            self.year_deleted.emit(year)
            self.reload(then=self._suggest_first)

        self._act(lambda: queries.year_usage(self.db, self.user_id, year.id), ask)

    # ---- Môn học

    def _show_course_menu(self, row: int, position: QPoint):
        course = self.courses[row]
        self._popup(
            [
                (FluentIcon.EDIT, "Sửa môn học", lambda: self.edit_course(course), True),
                (FluentIcon.DELETE, "Xóa môn học", lambda: self.delete_course(course), True),
            ],
            position,
        )

    def add_course(self):
        result = self._run_course_form(None)
        if result is not None:
            course_id, year_id, semester = result
            self.notified.emit("Đã thêm môn học")
            self.reload(year_id, semester, then=lambda: self._choose(course_id))

    def edit_course(self, course: Course):
        result = self._run_course_form(course)
        if result is not None:
            course_id, year_id, semester = result
            self.notified.emit("Đã lưu môn học")
            self.course_edited.emit(course_id)
            self.reload(year_id, semester)

    def _run_course_form(self, course: Course | None):
        form = CourseForm(
            self.db, self.user_id, self.years, self.current_year, self.semester, course
        )
        return FormDialog(form, self).run()

    def delete_course(self, course: Course):
        was_open = course.id == self._opened_id

        def ask(students: int):
            loss = (
                f"Môn này có {students} sinh viên. Danh sách sinh viên và điểm của môn"
                " sẽ bị xóa theo."
                if students
                else "Môn này chưa có sinh viên."
            )
            if confirm_delete(
                self,
                f"Xóa môn {course.code} {course.name}?",
                f"{loss} {NO_UNDO}",
                "Xóa môn học",
            ):
                self._act(lambda: queries.delete_course(self.db, self.user_id, course.id), done)

        def done(_):
            self.notified.emit(f"Đã xóa môn {course.code}")
            self.course_deleted.emit(course.id)
            self.reload(then=self._suggest_first if was_open else None)

        self._act(
            lambda: queries.course_student_count(self.db, self.user_id, course.id), ask
        )

    def _act(self, work: Callable[[], Any], on_done: Callable[[Any], None]):
        """Chạy một thao tác; bấm lại khi chưa xong thì bỏ qua."""
        if self._busy:
            return
        self._busy = True

        def done(result):
            self._busy = False
            on_done(result)

        def failed(error):
            self._busy = False
            if not isinstance(error, DatabaseError):
                raise error
            self.failed.emit(str(error))

        run_task(self, work, done, failed)

    def _popup(self, items, position: QPoint):
        menu = RoundMenu(parent=self)
        for icon, text, handler, enabled in items:
            action = Action(icon, text, menu)
            action.triggered.connect(lambda _=False, handler=handler: handler())
            action.setEnabled(enabled)
            menu.addAction(action)
        menu.exec(position, aniType=MenuAnimationType.NONE)
