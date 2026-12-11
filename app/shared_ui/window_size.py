"""Kích thước dùng chung của cửa sổ đăng nhập và cửa sổ chính."""

from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QApplication, QWidget

# Đủ để bảng điểm không phải cuộn ngang khi thanh bên đang mở
MIN_WIDTH, MIN_HEIGHT = 1230, 680
_WIDTH, _HEIGHT = 1400, 860


def set_initial_size(window: QWidget) -> None:
    """Đặt kích thước ban đầu và đưa cửa sổ ra giữa màn hình."""
    window.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
    area = QApplication.primaryScreen().availableGeometry()
    window.resize(min(_WIDTH, area.width() - 80), min(_HEIGHT, area.height() - 80))
    _move_to_center(window, area)


def _move_to_center(window: QWidget, area: QRect) -> None:
    frame = window.frameGeometry()
    frame.moveCenter(area.center())
    window.move(frame.topLeft())


def show_in_place_of(window: QWidget, old: QWidget) -> None:
    """Hiện cửa sổ mới đúng chỗ của cửa sổ cũ, phóng to nếu cửa sổ cũ đang phóng to."""
    if old.isMaximized():
        # Không chép old.normalGeometry(): với cửa sổ không viền trên Windows, Qt trả
        # thiếu phần viền nên mỗi lần đổi cửa sổ lại nhỏ đi. Thu lại thì về cỡ ban đầu.
        _move_to_center(window, old.screen().availableGeometry())
        window.showMaximized()
    else:
        window.setGeometry(old.geometry())
        window.show()
