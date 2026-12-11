"""Thanh bên trái: chọn năm, học kỳ, môn; và các trang khác ghim phía dưới."""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import FluentIcon, NavigationPushButton, TransparentToolButton

from app.common.config import APP_NAME
from app.accounts.rules import User
from app.common.database import Database
from app.shared_ui import theme
from app.courses.course_panel import CoursePanel
from app.shared_ui.form import make_label

EXPANDED_WIDTH = 240
COLLAPSED_WIDTH = 52
_MARGIN = 6

SEARCH, ACCOUNT, LOGOUT = "search", "account", "logout"


class Sidebar(QWidget):
    item_clicked = pyqtSignal(str)  # SEARCH, ACCOUNT hoặc LOGOUT
    width_changed = pyqtSignal()

    def __init__(self, db: Database, user: User, parent=None):
        super().__init__(parent)
        self.is_collapsed = False
        self.toggle_button = TransparentToolButton(FluentIcon.MENU, self)
        self.toggle_button.setFixedSize(40, 36)
        self.toggle_button.clicked.connect(lambda: self.set_collapsed(not self.is_collapsed))
        self.title = make_label(APP_NAME, 13, theme.INK, QFont.Weight.DemiBold)
        self.panel = CoursePanel(db, user, self)
        self._filler = QWidget(self)  # giữ các mục cuối ở đáy khi phần chọn môn ẩn đi
        line = QFrame(self)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.LINE};")

        top = QHBoxLayout()
        top.setSpacing(4)
        top.addWidget(self.toggle_button)
        top.addWidget(self.title, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(_MARGIN, 6, _MARGIN, 8)
        layout.setSpacing(4)
        layout.addLayout(top)
        layout.addSpacing(8)
        layout.addWidget(self.panel, 1)
        layout.addWidget(self._filler, 1)
        layout.addWidget(line)
        layout.addSpacing(2)

        self.buttons: dict[str, NavigationPushButton] = {}
        for key, icon, text in (
            (SEARCH, FluentIcon.SEARCH, "Tìm kiếm"),
            (ACCOUNT, FluentIcon.PEOPLE, "Tài khoản"),
            (LOGOUT, FluentIcon.POWER_BUTTON, "Đăng xuất"),
        ):
            button = NavigationPushButton(icon, text, key != LOGOUT, self)
            button.EXPAND_WIDTH = EXPANDED_WIDTH - 2 * _MARGIN
            button.setAccessibleName(text)
            button.clicked.connect(lambda _, key=key: self.item_clicked.emit(key))
            layout.addWidget(button)
            self.buttons[key] = button
        self.set_collapsed(False)

    def set_collapsed(self, collapsed: bool) -> None:
        self.is_collapsed = collapsed
        self.title.setVisible(not collapsed)
        self.panel.setVisible(not collapsed)
        self._filler.setVisible(collapsed)
        for button in self.buttons.values():
            button.setCompacted(collapsed)
            button.setToolTip(button.text() if collapsed else "")
        hint = "Hiện thanh bên" if collapsed else "Ẩn thanh bên"
        self.toggle_button.setToolTip(hint)
        self.toggle_button.setAccessibleName(hint)
        self.setFixedWidth(COLLAPSED_WIDTH if collapsed else EXPANDED_WIDTH)
        self.width_changed.emit()

    def set_selected(self, key: str | None) -> None:
        """Làm sáng một mục cuối thanh; None nếu đang xem môn học."""
        for name, button in self.buttons.items():
            button.setSelected(name == key)
