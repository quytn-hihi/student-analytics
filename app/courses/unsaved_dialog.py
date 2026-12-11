"""Hộp thoại hỏi khi rời đi mà còn thay đổi chưa lưu."""

from enum import Enum

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget
from qfluentwidgets import MessageBoxBase, PushButton

from app.shared_ui import theme
from app.shared_ui.dialog_footer import arrange_buttons
from app.shared_ui.form import make_label


class Choice(Enum):
    SAVE = 1
    DISCARD = 2
    CANCEL = 3


class UnsavedDialog(MessageBoxBase):
    def __init__(self, course_name: str, problem: str | None, parent: QWidget):
        """`problem` là lý do không lưu được, khi đó nút Lưu bị khóa."""
        super().__init__(parent.window())
        self.choice = Choice.CANCEL
        self.discard_button = PushButton("Không lưu", self.buttonGroup)
        self.yesButton.setText("Lưu")
        self.yesButton.setEnabled(problem is None)
        self.cancelButton.setText("Hủy")
        arrange_buttons(self, self.cancelButton, self.discard_button, self.yesButton)

        text = f"Bảng điểm môn {course_name} có thay đổi chưa lưu."
        if problem:
            text += f" Chưa lưu được: {problem[0].lower()}{problem[1:]}."
        content = make_label(text, theme.SIZE_BODY, theme.INK)
        content.setWordWrap(True)
        self.viewLayout.addWidget(
            make_label("Lưu thay đổi?", theme.SIZE_SECTION, theme.INK, QFont.Weight.DemiBold)
        )
        self.viewLayout.addWidget(content)
        self.widget.setFixedWidth(440)

        self.yesButton.clicked.disconnect()
        self.yesButton.clicked.connect(lambda: self._choose(Choice.SAVE))
        self.discard_button.clicked.connect(lambda: self._choose(Choice.DISCARD))

    def _choose(self, choice: Choice):
        self.choice = choice
        self.accept()

    def ask(self) -> Choice:
        self.exec()
        self.deleteLater()
        return self.choice
