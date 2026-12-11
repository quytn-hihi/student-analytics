import os
import sys

# Không tạo thư mục __pycache__ trong thư mục dự án
sys.dont_write_bytecode = True

import pytest  # noqa: E402

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qt_app():
    from PyQt6.QtWidgets import QApplication

    from app.shared_ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    apply_theme()
    return app


@pytest.fixture(autouse=True)
def _fail_on_unhandled_exception(monkeypatch):
    """Ngoại lệ trong slot của Qt làm sập cả tiến trình; đổi thành lỗi kiểm thử."""
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda _type, error, _tb: errors.append(error))
    yield
    if errors:
        raise errors[0]
