"""Điểm khởi chạy ứng dụng: python main.py"""

import contextlib
import io
import sys

# Không tạo thư mục __pycache__ trong thư mục dự án
sys.dont_write_bytecode = True

from PyQt6.QtWidgets import QApplication

# qfluentwidgets in một đoạn quảng cáo ra console khi được import.
with contextlib.redirect_stdout(io.StringIO()):
    import qfluentwidgets  # noqa: F401

from app.common.config import APP_NAME
from app.common.database import Database
from app.common.errors import install_excepthook, setup_logging
from app.controller import AppController
from app.shared_ui.theme import apply_theme


def main() -> int:
    setup_logging()
    install_excepthook()

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(APP_NAME)
    apply_theme()

    db = Database()
    controller = AppController(db)
    controller.start()
    code = qt_app.exec()
    db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
