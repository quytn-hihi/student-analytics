"""Phần nội dung của mục môn học: môn đang mở, hoặc lời hướng dẫn khi chưa có môn nào."""

from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QStackedWidget
from qfluentwidgets import PrimaryPushButton

from app.accounts.rules import User
from app.courses.rules import Course
from app.common.database import Database
from app.shared_ui.page import BasePage
from app.courses.course_page import CoursePage
from app.courses.course_panel import Guide


class GuidePage(BasePage):
    def __init__(self, parent=None):
        super().__init__("guidePage", "Môn học", parent)
        self.note = self.add_note("")
        self.button = PrimaryPushButton("", self)
        self.button.clicked.connect(lambda: self._action())
        self.body.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)
        self._action: Callable[[], None] = lambda: None
        self.button.hide()

    def show_guide(self, guide: Guide):
        self.note.setText(guide.text)
        self.button.setText(guide.button)
        self._action = guide.action
        self.button.show()


class CoursesSection(QStackedWidget):
    course_changed = pyqtSignal()  # mở môn khác, hoặc không còn môn nào mở
    saved = pyqtSignal()  # vừa lưu bảng điểm

    def __init__(self, db: Database, user: User, parent=None):
        super().__init__(parent)
        self.db, self.user = db, user
        self.course_page: CoursePage | None = None
        self.guide_page = GuidePage(self)
        self.addWidget(self.guide_page)

    @property
    def open_id(self) -> int | None:
        return self.course_page.course_id if self.course_page else None

    @property
    def is_dirty(self) -> bool:
        """Môn đang mở có thay đổi chưa lưu, hoặc đang lưu dở."""
        tab = self.course_page.gradebook_tab if self.course_page else None
        if tab is None:
            return False
        tab.commit_editor()
        return tab.is_dirty or tab.saving

    def set_user(self, user: User):
        self.user = user
        if self.course_page is not None:
            self.course_page.user = user

    # ---- Mở và đóng môn

    def open_course(
        self,
        course_id: int,
        title: str,
        student_code: str = "",
        then: Callable[[], None] | None = None,
    ) -> None:
        """Mở một môn, chọn sẵn một sinh viên nếu có; hỏi lưu nếu môn cũ có thay đổi.

        `then` được gọi sau khi môn đã mở, bỏ qua nếu giảng viên bấm Hủy.
        """
        page = self.course_page
        if page is not None and page.course_id == course_id:
            if student_code and page.gradebook_tab:
                page.tab_switch.widget("gradebook").click()
                page.gradebook_tab.select_student(student_code)
            if then:
                then()
            return

        def replace():
            self._close()
            self._open(course_id, title, student_code)
            if then:
                then()

        self.leave(replace)

    def suggest(self, course: Course | None, guide: Guide) -> bool:
        """Mở môn gợi ý, hoặc hiện hướng dẫn nếu kỳ chưa có môn.

        Đang có thay đổi chưa lưu thì không làm gì, để xem lướt các kỳ không bị hỏi.
        """
        if self.is_dirty:
            return False
        if course is not None:
            self.open_course(course.id, f"{course.code} {course.name}")
        else:
            self._close()
            self.guide_page.show_guide(guide)
            self.course_changed.emit()
        return True

    def forget_course(self, course_id: int):
        """Môn vừa bị xóa: đóng luôn, không hỏi lưu."""
        if self.open_id == course_id:
            self._close()
            self.course_changed.emit()

    def forget_year(self, start_year: int):
        info = self.course_page.info if self.course_page else None
        if info and info.start_year == start_year:
            self._close()
            self.course_changed.emit()

    def refresh_info(self):
        """Tên môn, năm học hoặc học kỳ vừa được sửa."""
        if self.course_page is not None:
            self.course_page.refresh_info()

    def leave(self, then: Callable[[], None]) -> None:
        """Gọi `then` khi không còn gì phải lưu (hoặc giảng viên chọn bỏ thay đổi)."""
        if self.course_page is None:
            then()
        else:
            self.course_page.leave(then)

    def _open(self, course_id: int, title: str, student_code: str):
        self.course_page = CoursePage(self.db, self.user, course_id, title, student_code, self)
        self.course_page.saved.connect(self.saved)
        self.addWidget(self.course_page)
        self.setCurrentWidget(self.course_page)
        self.course_changed.emit()

    def _close(self):
        page, self.course_page = self.course_page, None
        self.setCurrentWidget(self.guide_page)
        if page is not None:
            self.removeWidget(page)
            page.deleteLater()
