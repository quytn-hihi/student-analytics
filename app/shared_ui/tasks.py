"""Chạy việc chậm (truy vấn CSDL) ở luồng phụ để giao diện không bị đứng."""

from typing import Any, Callable

from PyQt6 import sip
from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal


class _Relay(QObject):
    finished = pyqtSignal(object, object)  # kết quả, lỗi


_active: set[_Relay] = set()


def run_task(
    owner: QObject,
    work: Callable[[], Any],
    on_done: Callable[[Any], None],
    on_error: Callable[[Exception], None],
) -> None:
    """Chạy `work` ở luồng phụ rồi gọi lại `on_done` hoặc `on_error` ở luồng giao diện.

    Nếu `owner` đã bị hủy (ví dụ đã đăng xuất) thì bỏ qua kết quả.
    """
    relay = _Relay()
    _active.add(relay)

    def deliver(result, error):
        _active.discard(relay)
        relay.deleteLater()
        if sip.isdeleted(owner):
            return
        if error is None:
            on_done(result)
        else:
            on_error(error)

    def job():
        try:
            result, error = work(), None
        except Exception as exc:
            result, error = None, exc
        try:
            relay.finished.emit(result, error)
        except RuntimeError:
            pass  # ứng dụng đang đóng

    relay.finished.connect(deliver)
    QThreadPool.globalInstance().start(job)
