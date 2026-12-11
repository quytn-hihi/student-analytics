"""Cửa sổ chính: thanh bên trái và vùng nội dung."""

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget
from qfluentwidgets import FluentWidget

from app.common.config import APP_NAME
from app.accounts.rules import User
from app.courses.rules import Course
from app.search.rules import SearchRow
from app.common.database import Database
from app.shared_ui import theme
from app.accounts.account_page import AccountPage
from app.shared_ui.page import notify, notify_error
from app.courses.courses_section import CoursesSection
from app.search.search_page import SearchPage
from app.sidebar import ACCOUNT, LOGOUT, SEARCH, Sidebar
from app.shared_ui.window_size import set_initial_size


class MainWindow(FluentWidget):
    logout_requested = pyqtSignal()
    user_updated = pyqtSignal(object)  # User

    def __init__(self, db: Database, user: User):
        super().__init__()
        self._may_close = False
        self.setWindowTitle(APP_NAME)
        self.setMicaEffectEnabled(False)
        self.setCustomBackgroundColor(theme.CHROME, theme.CHROME)

        self.courses_section = CoursesSection(db, user)
        self.search_page = SearchPage(db, user)
        self.account_page = AccountPage(db, user)
        self.pages = QStackedWidget(self)
        for page in (self.courses_section, self.search_page, self.account_page):
            self.pages.addWidget(page)
        self.sidebar = Sidebar(db, user, self)

        self._init_layout()
        set_initial_size(self)
        self._connect()

    def _init_layout(self):
        """Nền trắng kéo lên sát mép trên; chỉ chừa một dải cho các nút của cửa sổ."""
        surface = QFrame(self)
        surface.setObjectName("surface")
        surface.setStyleSheet(
            f"#surface {{ background: {theme.SURFACE}; border-left: 1px solid {theme.LINE}; }}"
        )
        inner = QVBoxLayout(surface)
        inner.setContentsMargins(0, self.titleBar.height(), 0, 0)
        inner.addWidget(self.pages)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.sidebar)
        root.addWidget(surface, 1)

        # Tên ứng dụng đã có ở đầu thanh bên
        self.titleBar.titleLabel.hide()
        self.titleBar.iconLabel.hide()
        self.titleBar.raise_()

    def _connect(self):
        panel, section = self.sidebar.panel, self.courses_section
        self.sidebar.item_clicked.connect(self._on_item_clicked)
        self.sidebar.width_changed.connect(self._place_title_bar)
        panel.course_chosen.connect(self._open_course)
        panel.course_suggested.connect(self._on_suggested)
        panel.course_edited.connect(lambda _: section.refresh_info())
        panel.year_edited.connect(lambda _: section.refresh_info())
        panel.course_deleted.connect(section.forget_course)
        panel.year_deleted.connect(lambda year: section.forget_year(year.start_year))
        panel.notified.connect(lambda text: notify(self.pages, text))
        panel.failed.connect(lambda text: notify_error(self.pages, text))
        section.course_changed.connect(self._update_highlight)
        section.saved.connect(panel.refresh)
        self.search_page.course_opened.connect(self._open_search_result)
        self.account_page.user_updated.connect(section.set_user)
        self.account_page.user_updated.connect(self.user_updated)

    # ---- Chuyển trang

    def switch_to(self, page: QWidget):
        self.pages.setCurrentWidget(page)
        self._update_highlight()

    def _update_highlight(self):
        page = self.pages.currentWidget()
        self.sidebar.set_selected(
            {self.search_page: SEARCH, self.account_page: ACCOUNT}.get(page)
        )
        self.sidebar.panel.set_open(self.courses_section.open_id, page is self.courses_section)

    def _on_item_clicked(self, key: str):
        if key == SEARCH:
            self.switch_to(self.search_page)
        elif key == ACCOUNT:
            self.switch_to(self.account_page)
        elif key == LOGOUT:
            self._logout()

    def _open_course(self, course: Course):
        self.switch_to(self.courses_section)
        self.courses_section.open_course(course.id, f"{course.code} {course.name}")

    def _on_suggested(self, course: Course | None):
        if self.courses_section.suggest(course, self.sidebar.panel.guide):
            self.switch_to(self.courses_section)

    def _open_search_result(self, row: SearchRow):
        self.switch_to(self.courses_section)
        self.courses_section.open_course(
            row.course_id,
            row.course,
            row.student_code,
            lambda: self.sidebar.panel.go_to(row.start_year, row.semester),
        )

    # ---- Đăng xuất và đóng

    def _logout(self):
        def leave():
            self._may_close = True
            self.logout_requested.emit()

        self._show_open_course()
        self.courses_section.leave(leave)

    def closeEvent(self, e):
        if self._may_close:
            super().closeEvent(e)
            return
        e.ignore()
        # Hỏi sau khi sự kiện đóng xử lý xong, không mở hộp thoại ngay trong đó.
        QTimer.singleShot(0, self._ask_then_close)

    def _ask_then_close(self):
        def leave():
            self._may_close = True
            self.close()

        self._show_open_course()
        self.courses_section.leave(leave)

    def _show_open_course(self):
        """Có thay đổi chưa lưu thì đưa môn đó lên trước khi hỏi."""
        if self.courses_section.is_dirty:
            self.switch_to(self.courses_section)

    # ---- Thanh tiêu đề

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_title_bar()

    def _place_title_bar(self):
        """Dải kéo cửa sổ bắt đầu sau thanh bên, để không che nút ẩn thanh."""
        # Trên Windows, resizeEvent() tới trước khi __init__() chạy xong
        if not hasattr(self, "sidebar"):
            return
        left = self.sidebar.maximumWidth()
        self.titleBar.setGeometry(left, 0, self.width() - left, self.titleBar.height())
