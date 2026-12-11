"""Trang Tài khoản: thông tin cá nhân và đổi mật khẩu."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout

from app.accounts.rules import User
from app.accounts import queries as account_queries
from app.common.database import Database
from app.shared_ui.page import BasePage
from app.shared_ui.form import Form

FORM_WIDTH = 360


class ProfileForm(Form):
    saved = pyqtSignal(object)  # User

    def __init__(self, db: Database, user: User):
        super().__init__("Thông tin cá nhân", "Lưu thay đổi", "Đang lưu…")
        self.db = db
        self.user = user
        self.add_field("full_name", "Họ tên")
        self.add_field("email", "Email")
        self.add_field("department", "Bộ môn")
        self.show_user(user)

    def show_user(self, user: User):
        self.user = user
        self.set_value("full_name", user.full_name)
        self.set_value("email", user.email)
        self.set_value("department", user.department)

    def submit(self):
        values = {name: self.value(name) for name in self.fields}

        def done(user):
            self.show_user(user)
            self.saved.emit(user)

        self.start(lambda: account_queries.update_profile(self.db, self.user.id, **values), done)


class PasswordForm(Form):
    changed = pyqtSignal()

    def __init__(self, db: Database, user_id: int):
        super().__init__("Đổi mật khẩu", "Đổi mật khẩu", "Đang đổi…")
        self.db = db
        self.user_id = user_id
        self.add_field("current", "Mật khẩu hiện tại", password=True)
        self.add_field("password", "Mật khẩu mới", password=True)
        self.add_field("confirmation", "Nhập lại mật khẩu mới", password=True)

    def submit(self):
        values = {name: self.value(name) for name in self.fields}

        def done(_):
            self.clear()
            self.changed.emit()

        self.start(lambda: account_queries.change_password(self.db, self.user_id, **values), done)


class AccountPage(BasePage):
    user_updated = pyqtSignal(object)  # User

    def __init__(self, db: Database, user: User, parent=None):
        super().__init__("accountPage", "Tài khoản", parent)
        self.add_note(f"Tên đăng nhập: {user.username}")

        self.profile_form = ProfileForm(db, user)
        self.password_form = PasswordForm(db, user.id)
        self.profile_form.saved.connect(self._on_saved)
        self.password_form.changed.connect(lambda: self.notify("Đã đổi mật khẩu"))

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 12, 0, 0)
        columns.setSpacing(64)
        for form in (self.profile_form, self.password_form):
            form.setFixedWidth(FORM_WIDTH)
            columns.addWidget(form, 0, Qt.AlignmentFlag.AlignTop)
        columns.addStretch()
        self.body.addLayout(columns)

    def _on_saved(self, user: User):
        self.notify("Đã lưu thông tin cá nhân")
        self.user_updated.emit(user)
