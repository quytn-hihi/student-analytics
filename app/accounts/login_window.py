"""Cửa sổ đăng nhập và đăng ký: giới thiệu bên trái, biểu mẫu bên phải."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget
from qfluentwidgets import FluentWidget, HyperlinkButton, setCustomStyleSheet, setFont

from app.common.config import APP_NAME
from app.accounts import queries as account_queries
from app.common.database import Database, DatabaseError
from app.shared_ui import theme
from app.shared_ui.tasks import run_task
from app.shared_ui.form import Form, make_label
from app.accounts.welcome_panel import WelcomePanel
from app.shared_ui.window_size import set_initial_size

FORM_WIDTH = 380

# Ô nhập chỉ có đường kẻ dưới
_UNDERLINED = f"""
LineEdit, LineEdit:hover, LineEdit:focus, LineEdit:disabled {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {theme.LINE_STRONG};
    border-radius: 0;
    padding: 0;
}}
"""

_TAB_OFF = "#7F8E93"  # chữ tab đang không chọn

_TAB = f"""
QPushButton {{
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 0 0 6px 0;
    color: {_TAB_OFF};
}}
QPushButton:hover {{ color: {theme.INK}; }}
QPushButton:focus {{ border-bottom: 2px solid {theme.LINE_STRONG}; }}
QPushButton:checked {{ color: {theme.INK}; border-bottom: 2px solid {theme.ACCENT}; }}
"""


class _AccountForm(Form):
    succeeded = pyqtSignal(object)  # User
    switch_requested = pyqtSignal()

    def __init__(self, db: Database, title: str, busy: str, switch_text: str):
        super().__init__(title, title, busy)
        self.db = db
        self.take_title().hide()  # hai chữ Đăng nhập, Đăng ký ở trên đã là tiêu đề

        self.button.setMinimumSize(140, 40)
        self.switch_button = HyperlinkButton(self)
        self.switch_button.setText(switch_text)
        self.switch_button.clicked.connect(self.switch_requested)
        self.root.removeWidget(self.button)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self.button)
        row.addWidget(self.switch_button)
        row.addStretch()
        self.root.addLayout(row)

    def add_line(self, name: str, label: str, placeholder: str, password: bool = False):
        edit = self.add_field(name, label, password).edit
        edit.setPlaceholderText(placeholder)
        setCustomStyleSheet(edit, _UNDERLINED, _UNDERLINED)


class LoginForm(_AccountForm):
    def __init__(self, db: Database):
        super().__init__(db, "Đăng nhập", "Đang đăng nhập…", "Tôi chưa có tài khoản")
        self.add_line("username", "Tên đăng nhập", "Nhập tên đăng nhập")
        self.add_line("password", "Mật khẩu", "Nhập mật khẩu", password=True)

    def submit(self):
        username, password = self.value("username"), self.value("password")
        self.start(
            lambda: account_queries.login(self.db, username, password), self.succeeded.emit
        )


class RegisterForm(_AccountForm):
    def __init__(self, db: Database):
        super().__init__(db, "Đăng ký", "Đang tạo tài khoản…", "Tôi đã có tài khoản")
        self.add_line("full_name", "Họ tên", "Ví dụ: Nguyễn Văn An")
        self.add_line("email", "Email", "Ví dụ: ten@truong.edu.vn")
        self.add_line("username", "Tên đăng nhập", "3–30 ký tự, không dấu")
        self.add_line("password", "Mật khẩu", "Ít nhất 8 ký tự", password=True)
        self.add_line("confirmation", "Nhập lại mật khẩu", "Gõ lại mật khẩu ở trên", password=True)

    def submit(self):
        values = {name: self.value(name) for name in self.fields}
        self.start(lambda: account_queries.register(self.db, **values), self.succeeded.emit)


class LoginWindow(FluentWidget):
    logged_in = pyqtSignal(object)  # User

    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.setWindowTitle(APP_NAME)
        self.setMicaEffectEnabled(False)
        self.setCustomBackgroundColor(theme.SURFACE, theme.SURFACE)

        self.login_form = LoginForm(db)
        self.register_form = RegisterForm(db)
        self.stack = QStackedWidget(self)
        for form in (self.login_form, self.register_form):
            form.succeeded.connect(self.logged_in)
            self.stack.addWidget(self._at_top(form))
        self.login_form.switch_requested.connect(lambda: self.show_form(self.register_form))
        self.register_form.switch_requested.connect(lambda: self.show_form(self.login_form))

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(WelcomePanel(self), 1)
        root.addWidget(self._build_right(), 1)
        # Nửa trái chỉ có hình minh họa, không có chữ
        self.titleBar.titleLabel.hide()
        self.titleBar.iconLabel.hide()
        self.titleBar.raise_()

        set_initial_size(self)
        self.show_form(self.login_form)

    def _build_right(self) -> QWidget:
        column = QWidget(self)
        column.setFixedWidth(FORM_WIDTH)
        inner = QVBoxLayout(column)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(28)
        inner.addLayout(self._build_tabs())
        inner.addWidget(self.stack)

        right = QWidget(self)
        layout = QVBoxLayout(right)
        layout.setContentsMargins(0, self.titleBar.height(), 0, 16)
        layout.addStretch(1)
        layout.addWidget(column, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        return right

    def _build_tabs(self) -> QHBoxLayout:
        self.login_tab = self._tab("Đăng nhập", self.login_form)
        self.register_tab = self._tab("Đăng ký", self.register_form)
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self.login_tab)
        row.addWidget(make_label("hoặc", theme.SIZE_BODY, theme.INK_MUTED))
        row.addWidget(self.register_tab)
        row.addStretch()
        return row

    def _tab(self, text: str, form: Form) -> QPushButton:
        tab = QPushButton(text, self)
        tab.setCheckable(True)
        tab.setAutoExclusive(True)
        tab.setCursor(Qt.CursorShape.PointingHandCursor)
        setFont(tab, theme.SIZE_TITLE, QFont.Weight.DemiBold)
        tab.setStyleSheet(_TAB)
        tab.clicked.connect(lambda: self.show_form(form))
        return tab

    @staticmethod
    def _at_top(form: Form) -> QWidget:
        """Hai biểu mẫu cao khác nhau: giữ ở đỉnh, để đổi qua lại tiêu đề không nhảy chỗ."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(form)
        layout.addStretch()
        return page

    @property
    def current_form(self) -> Form:
        is_login = self.stack.currentWidget() is self.login_form.parentWidget()
        return self.login_form if is_login else self.register_form

    def show_form(self, form: Form) -> None:
        if form is not self.current_form:  # bấm lại tab đang mở thì giữ chữ đã gõ
            form.clear()
        self.stack.setCurrentWidget(form.parentWidget())
        (self.login_tab if form is self.login_form else self.register_tab).setChecked(True)
        next(iter(form.fields.values())).edit.setFocus()

    def check_connection(self) -> None:
        """Mở kết nối ngay khi vào ứng dụng để báo sớm nếu cấu hình sai."""

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            self.login_form.show_message(str(error))

        run_task(self, self.db.open, lambda _: None, failed)
