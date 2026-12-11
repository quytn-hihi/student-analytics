import time

from PyQt6.QtCore import QEvent, QThreadPool, QTimer
from PyQt6.QtWidgets import QApplication


def wait_until(qt_app, condition, seconds=15):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "hết thời gian chờ"
        qt_app.processEvents()
        time.sleep(0.005)


def destroy(qt_app, window):
    """Hủy cửa sổ và chờ tác vụ nền của nó xong, trước khi dữ liệu giả bị gỡ."""
    window.hide()
    window.deleteLater()
    qt_app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QThreadPool.globalInstance().waitForDone()
    qt_app.processEvents()


def drive(dialog_type, action):
    """Chờ hộp thoại hiện ra rồi gọi action(hộp thoại). Trả về danh sách hộp thoại đã gặp."""
    seen = []

    def poll():
        # Hộp thoại Fluent là lớp phủ bên trong cửa sổ, không phải cửa sổ riêng.
        found = [
            dialog
            for window in QApplication.topLevelWidgets()
            for dialog in window.findChildren(dialog_type)
            if dialog.isVisible()
        ]
        if found:
            seen.append(found[0])
            action(found[0])
        elif time.monotonic() < deadline:
            QTimer.singleShot(10, poll)

    deadline = time.monotonic() + 10
    QTimer.singleShot(0, poll)
    return seen
