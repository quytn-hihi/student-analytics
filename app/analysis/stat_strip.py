"""Một hàng chỉ số trong khung: nhãn nhỏ ở trên, giá trị ở dưới, ngăn bằng đường kẻ dọc."""

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from app.shared_ui import theme
from app.shared_ui.form import make_label


class StatStrip(QFrame):
    def __init__(self, items: list[tuple[str, str]], value_size: int, parent=None):
        """`items` là danh sách (nhãn, giá trị)."""
        super().__init__(parent)
        self.setStyleSheet(
            f"StatStrip {{ background: {theme.READ_ONLY}; border: 1px solid {theme.LINE};"
            " border-radius: 6px; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(16)
        for position, (label, value) in enumerate(items):
            if position:
                line = QFrame(self)
                line.setFixedWidth(1)
                line.setStyleSheet(f"background: {theme.LINE};")
                row.addWidget(line)
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(make_label(label, theme.SIZE_BODY, theme.INK_MUTED))
            column.addWidget(make_label(value, value_size, theme.INK, QFont.Weight.DemiBold))
            row.addLayout(column, 1)
