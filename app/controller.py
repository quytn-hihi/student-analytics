"""Điều phối cửa sổ theo phiên làm việc: đăng nhập, vào ứng dụng, đăng xuất."""

from app.accounts.rules import User
from app.common.database import Database
from app.accounts.login_window import LoginWindow
from app.main_window import MainWindow
from app.shared_ui.window_size import show_in_place_of


class AppController:
    def __init__(self, db: Database):
        self.db = db
        self.user: User | None = None
        self.window: LoginWindow | MainWindow | None = None

    def start(self) -> None:
        window = LoginWindow(self.db)
        window.logged_in.connect(self._on_logged_in)
        self._replace_window(window)
        window.check_connection()

    def _on_logged_in(self, user: User) -> None:
        self.user = user
        window = MainWindow(self.db, user)
        window.logout_requested.connect(self._on_logout)
        window.user_updated.connect(self._on_user_updated)
        self._replace_window(window)

    def _on_user_updated(self, user: User) -> None:
        self.user = user

    def _on_logout(self) -> None:
        """Xóa phiên: hủy cửa sổ chính cùng mọi dữ liệu đang giữ trong đó."""
        self.user = None
        self.start()

    def _replace_window(self, window) -> None:
        # Hiện cửa sổ mới trước khi đóng cửa sổ cũ, nếu không Qt sẽ thoát ứng dụng.
        old, self.window = self.window, window
        if old is None:
            window.show()
        else:
            show_in_place_of(window, old)
            old.close()
            old.deleteLater()
