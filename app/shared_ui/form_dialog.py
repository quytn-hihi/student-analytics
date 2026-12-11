"""Hộp thoại chứa một biểu mẫu. Chỉ đóng khi lưu xong hoặc khi bấm Hủy."""

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QWidget
from qfluentwidgets import FluentIcon, MessageBoxBase, TransparentToolButton

from app.shared_ui import theme
from app.shared_ui.dialog_footer import arrange_buttons
from app.shared_ui.form import Form

WIDTH = 440


class FormDialog(MessageBoxBase):
    """Biểu mẫu phải có tín hiệu `succeeded`, phát kèm kết quả khi lưu xong."""

    def __init__(self, form: Form, parent: QWidget):
        super().__init__(parent.window())
        self.form = form
        self.result_value = None

        self.yesButton.clicked.disconnect()
        form.use_button(self.yesButton)
        form.succeeded.connect(self._on_succeeded)
        form.busy_changed.connect(self.cancelButton.setDisabled)

        self.cancelButton.setText("Hủy")
        arrange_buttons(self, self.cancelButton, self.yesButton)
        self._add_header(form)
        self.viewLayout.setContentsMargins(24, 20, 24, 8)
        self.viewLayout.addWidget(form)
        self.widget.setFixedWidth(WIDTH)

        # Enter trong ô nhập đã gửi biểu mẫu, không để QDialog bấm thêm nút nào nữa.
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)

    def _add_header(self, form: Form):
        """Đầu hộp thoại: tiêu đề, nút đóng và đường kẻ."""
        self.close_button = TransparentToolButton(FluentIcon.CLOSE, self.widget)
        self.close_button.setToolTip("Đóng")
        self.close_button.setAccessibleName("Đóng")
        self.close_button.clicked.connect(self.reject)
        form.busy_changed.connect(self.close_button.setDisabled)

        header = QWidget(self.widget)
        row = QHBoxLayout(header)
        row.setContentsMargins(24, 12, 12, 12)
        row.addWidget(form.take_title(), 1)
        row.addWidget(self.close_button)
        line = QFrame(self.widget)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.LINE};")
        self.vBoxLayout.insertWidget(0, header)
        self.vBoxLayout.insertWidget(1, line)

    def showEvent(self, e):
        super().showEvent(e)
        edit = next(iter(self.form.fields.values())).edit
        edit.setFocus()
        edit.selectAll()

    def _on_succeeded(self, value):
        self.result_value = value
        self.accept()

    def reject(self):
        # Đang ghi dở thì chờ, để danh sách phía sau luôn khớp với dữ liệu.
        if not self.form.is_busy:
            super().reject()

    def run(self):
        """Mở hộp thoại, trả về kết quả hoặc None nếu bấm Hủy."""
        self.exec()
        self.deleteLater()
        return self.result_value
