"""Ghi log và chặn lỗi chưa được xử lý.

PyQt6 đóng ngay ứng dụng khi một slot ném ngoại lệ, nên cần excepthook để
giảng viên không mất dữ liệu đang nhập.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.common.config import APP_NAME, LOG_FILE

log = logging.getLogger(__name__)


def setup_logging() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        LOG_FILE, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def install_excepthook() -> None:
    showing = False

    def handle(exc_type, exc, tb):
        nonlocal showing
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        log.critical("Lỗi chưa xử lý", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)
        # Lỗi lặp lại (vd. trong paintEvent) chỉ hiện một hộp thoại.
        if showing or QApplication.instance() is None:
            return
        showing = True
        try:
            QMessageBox.critical(
                QApplication.activeWindow(),
                APP_NAME,
                f"Thao tác vừa rồi không thực hiện được.\n\n"
                f"{exc_type.__name__}: {exc}\n\nChi tiết: {LOG_FILE}",
            )
        finally:
            showing = False

    sys.excepthook = handle
