"""Hộp thoại xác nhận xóa."""

from enum import Enum

from PyQt6.QtWidgets import QWidget
from qfluentwidgets import MessageBox, PushButton, setCustomStyleSheet

from app.shared_ui import theme
from app.shared_ui.dialog_footer import arrange_buttons

_RED_BUTTON = f"""
PrimaryPushButton {{ background: {theme.DANGER}; border: 1px solid {theme.DANGER}; }}
PrimaryPushButton:hover, PrimaryPushButton:pressed {{
    background: {theme.DANGER_DARK}; border: 1px solid {theme.DANGER_DARK};
}}
"""


_RED_TEXT = f"""
PushButton, PushButton:hover, PushButton:pressed {{ color: {theme.DANGER}; }}
"""


class DeleteChoice(Enum):
    CANCEL = 1
    SELECTED = 2
    ALL = 3


class DeleteBox(MessageBox):
    def __init__(
        self, parent: QWidget, title: str, content: str, button: str, all_button: str = ""
    ):
        """`all_button`: chữ của nút xóa tất cả, để trống thì không có nút này."""
        super().__init__(title, content, parent.window())
        self._delete_all = False
        buttons = [self.cancelButton, self.yesButton]
        self.yesButton.setText(button)
        self.cancelButton.setText("Hủy")
        if all_button:
            self.all_button = PushButton(all_button, self.buttonGroup)
            self.all_button.setAutoDefault(False)
            self.all_button.clicked.connect(self._choose_all)
            setCustomStyleSheet(self.all_button, _RED_TEXT, _RED_TEXT)
            buttons.insert(1, self.all_button)
        arrange_buttons(self, *buttons)
        setCustomStyleSheet(self.yesButton, _RED_BUTTON, _RED_BUTTON)
        # Enter không được xóa nhầm. Fluent đặt sẵn con trỏ vào nút Xóa nên nút này đã thành
        # mặc định, phải bỏ đi chứ không chỉ chọn nút khác.
        self.yesButton.setAutoDefault(False)
        self.yesButton.setDefault(False)
        self.cancelButton.setDefault(True)
        self.cancelButton.setFocus()
        # Fluent chỉ tính bề rộng theo tiêu đề, không tính hàng nút
        for button in buttons:
            button.ensurePolished()
            button.setMinimumWidth(max(button.minimumWidth(), button.sizeHint().width()))
        self.widget.setFixedWidth(
            max(self.widget.width(), self.buttonLayout.minimumSize().width())
        )

    def _choose_all(self):
        self._delete_all = True
        self.accept()

    def ask(self) -> DeleteChoice:
        accepted = self.exec()
        self.deleteLater()
        if not accepted:
            return DeleteChoice.CANCEL
        return DeleteChoice.ALL if self._delete_all else DeleteChoice.SELECTED


def confirm_delete(parent: QWidget, title: str, content: str, button: str) -> bool:
    return DeleteBox(parent, title, content, button).ask() is DeleteChoice.SELECTED
