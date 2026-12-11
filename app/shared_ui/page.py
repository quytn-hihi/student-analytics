"""Khung chung của một trang: tiêu đề bên trái, nội dung bên dưới."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget
from qfluentwidgets import InfoBar, InfoBarPosition, setFont

from app.shared_ui import theme
from app.shared_ui.elided_label import ElidedLabel


def notify(parent: QWidget, text: str) -> None:
    InfoBar.success(text, "", duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=parent)


def notify_error(parent: QWidget, text: str) -> None:
    InfoBar.error(text, "", duration=8000, position=InfoBarPosition.TOP_RIGHT, parent=parent)


class BasePage(QWidget):
    def __init__(self, object_name: str, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName(object_name)

        self.title_label = ElidedLabel(title, self)
        setFont(self.title_label, theme.SIZE_TITLE, QFont.Weight.DemiBold)
        self.title_row = QHBoxLayout()
        self.title_row.setSpacing(8)
        self.title_row.addWidget(self.title_label, 1)

        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop)

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 8, 32, 24)  # phía trên đã có dải nút của cửa sổ
        root.setSpacing(16)
        root.addLayout(self.title_row)
        root.addLayout(self.body, 1)

    def add_note(self, text: str) -> QLabel:
        label = QLabel(text, self)
        label.setWordWrap(True)
        setFont(label, theme.SIZE_BODY)
        label.setStyleSheet(f"color: {theme.INK_MUTED};")
        self.body.addWidget(label)
        return label

    def notify(self, text: str) -> None:
        notify(self, text)

    def notify_error(self, text: str) -> None:
        notify_error(self, text)
