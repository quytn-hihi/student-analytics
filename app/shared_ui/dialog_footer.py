"""Hàng nút cuối hộp thoại, dùng chung để mọi hộp thoại trông giống nhau."""

from PyQt6.QtWidgets import QPushButton
from qfluentwidgets import MessageBox, MessageBoxBase

HEIGHT = 65
MIN_BUTTON_WIDTH = 88


def arrange_buttons(box: MessageBox | MessageBoxBase, *buttons: QPushButton) -> None:
    """Xếp các nút về bên phải theo thứ tự đã cho; nút chính đặt cuối cùng."""
    layout = box.buttonLayout
    while layout.count():
        layout.takeAt(0)
    layout.setContentsMargins(24, 16, 24, 16)
    layout.setSpacing(8)
    layout.addStretch(1)
    for button in buttons:
        button.setMinimumWidth(MIN_BUTTON_WIDTH)
        layout.addWidget(button)
    box.buttonGroup.setFixedHeight(HEIGHT)
