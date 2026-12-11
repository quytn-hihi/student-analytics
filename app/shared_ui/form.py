"""Biểu mẫu: các ô nhập có nhãn và dòng báo lỗi riêng, kèm nút gửi."""

from typing import Any, Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from qfluentwidgets import (
    ComboBox,
    LineEdit,
    PasswordLineEdit,
    PrimaryPushButton,
    SpinBox,
    setCustomStyleSheet,
    setFont,
)

from app.accounts.rules import LoginError
from app.common.validation import FormError
from app.common.database import DatabaseError
from app.shared_ui import theme
from app.shared_ui.tasks import run_task


SPIN_TEXT_INSET = 3  # chữ trong SpinBox thụt hơn LineEdit; bù lại để hai ô thẳng nhau


def make_label(text: str, size: int, color: str, weight=QFont.Weight.Normal) -> QLabel:
    label = QLabel(text)
    setFont(label, size, weight)
    label.setStyleSheet(f"color: {color};")
    return label


class FormField(QWidget):
    def __init__(self, label: str, edit: LineEdit | ComboBox | SpinBox, parent=None):
        super().__init__(parent)
        self.edit = edit
        self.edit.setAccessibleName(label)
        if isinstance(edit, LineEdit):
            edit.setMaxLength(128)
            edit.textEdited.connect(lambda: self.set_error(""))
        elif isinstance(edit, SpinBox):
            edit.valueChanged.connect(lambda: self.set_error(""))
        else:
            edit.currentIndexChanged.connect(lambda: self.set_error(""))

        caption = make_label(label, theme.SIZE_BODY, theme.INK)
        caption.setBuddy(self.edit)

        # Dòng lỗi luôn chiếm chỗ, để hiện lỗi không làm xô các ô bên dưới.
        self.error_label = make_label("", theme.SIZE_NOTE, theme.DANGER)
        self.error_label.setMinimumHeight(20)
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignTop)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(caption)
        layout.addWidget(self.edit)
        layout.addWidget(self.error_label)

    def set_hint(self, text: str) -> None:
        """Chú thích thường, hiện ở chỗ của dòng lỗi."""
        self.set_error("")
        self.error_label.setStyleSheet(f"color: {theme.INK_MUTED};")
        self.error_label.setText(text)

    def set_error(self, reason: str) -> None:
        self.error_label.setStyleSheet(f"color: {theme.DANGER};")
        self.error_label.setText(reason)
        if isinstance(self.edit, (LineEdit, SpinBox)):
            self.edit.setError(bool(reason))

    def value(self) -> Any:
        if isinstance(self.edit, ComboBox):
            return self.edit.currentData()
        if isinstance(self.edit, SpinBox):
            self.edit.interpretText()  # nhận cả số đang gõ dở
            return self.edit.value()
        return self.edit.text()

    def clear(self) -> None:
        if isinstance(self.edit, LineEdit):
            self.edit.clear()
        self.set_error("")


class Form(QWidget):
    """Lớp con thêm ô nhập bằng add_field() và viết submit()."""

    message_changed = pyqtSignal()
    busy_changed = pyqtSignal(bool)

    def __init__(
        self,
        title: str,
        submit_text: str,
        busy_text: str,
        title_size: int = theme.SIZE_SECTION,
        wide_button: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._submit_text = submit_text
        self._busy_text = busy_text
        self._busy = False
        self.fields: dict[str, FormField] = {}

        self.message = make_label("", theme.SIZE_BODY, theme.DANGER)
        self.message.setWordWrap(True)
        self.message.hide()

        self.button = PrimaryPushButton(submit_text, self)
        self.button.clicked.connect(self._try_submit)

        self._fields_layout = QVBoxLayout()
        self._fields_layout.setSpacing(4)

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(12)
        self._title = make_label(title, title_size, theme.INK, QFont.Weight.DemiBold)
        self.root.addWidget(self._title)
        self.root.addLayout(self._fields_layout)
        self.root.addWidget(self.message)
        if wide_button:
            self.root.addWidget(self.button)
        else:
            self.root.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)

    def add_field(
        self, name: str, label: str, password: bool = False, row: QBoxLayout | None = None
    ) -> FormField:
        edit = PasswordLineEdit() if password else LineEdit()
        edit.returnPressed.connect(self._try_submit)
        return self._add(name, FormField(label, edit, self), row)

    def add_combo(
        self,
        name: str,
        label: str,
        options: list[tuple[str, Any]],
        selected: Any,
        row: QBoxLayout | None = None,
    ) -> FormField:
        """`options` là danh sách (chữ hiển thị, giá trị)."""
        combo = ComboBox()
        for text, data in options:
            combo.addItem(text, userData=data)
        combo.setCurrentIndex(combo.findData(selected))
        return self._add(name, FormField(label, combo, self), row)

    def add_spin(self, name: str, label: str, low: int, high: int, value: int) -> FormField:
        """Ô số nguyên: gõ, bấm mũi tên, hoặc giữ mũi tên để chạy nhanh."""
        spin = SpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        spin.setAccelerated(True)
        spin.lineEdit().returnPressed.connect(self._try_submit)
        return self._add(name, FormField(label, spin, self), None)

    def add_row(self) -> QHBoxLayout:
        """Hàng ngang để đặt nhiều ô nhập cạnh nhau."""
        row = QHBoxLayout()
        row.setSpacing(12)
        self._fields_layout.addLayout(row)
        return row

    def _add(self, name: str, field: FormField, row: QBoxLayout | None) -> FormField:
        self.fields[name] = field
        if row is None:
            self._fields_layout.addWidget(field)
        else:
            row.addWidget(field, 1)
        return field

    def add_read_only(self, name: str, label: str) -> FormField:
        """Ô chỉ để xem, nội dung do biểu mẫu tự điền."""
        field = self.add_field(name, label)
        field.edit.setReadOnly(True)
        field.edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        field.edit.setTextMargins(SPIN_TEXT_INSET, 0, 0, 0)
        qss = f"LineEdit {{ background: {theme.READ_ONLY}; color: {theme.INK_MUTED}; }}"
        setCustomStyleSheet(field.edit, qss, qss)
        return field

    def take_title(self) -> QLabel:
        """Lấy tiêu đề ra để hộp thoại tự trình bày."""
        self.root.removeWidget(self._title)
        return self._title

    def use_button(self, button: PrimaryPushButton) -> None:
        """Dùng nút của hộp thoại chứa biểu mẫu thay cho nút có sẵn."""
        self.root.removeWidget(self.button)
        # Phải ẩn ngay: deleteLater() chưa chạy khi hộp thoại mở trong cùng lượt sự kiện.
        self.button.hide()
        self.button.deleteLater()
        self.button = button
        button.setText(self._submit_text)
        button.clicked.connect(self._try_submit)

    @property
    def is_busy(self) -> bool:
        return self._busy

    def value(self, name: str) -> Any:
        return self.fields[name].value()

    def set_value(self, name: str, text: str) -> None:
        self.fields[name].edit.setText(text)

    def clear(self) -> None:
        for field in self.fields.values():
            field.clear()
        self.show_message("")

    def submit(self) -> None:
        raise NotImplementedError

    def start(self, work: Callable[[], Any], on_done: Callable[[Any], None]) -> None:
        """Chạy `work` ở luồng phụ, khóa nút trong lúc chờ và hiện lỗi nếu có."""
        self._set_busy(True)

        def done(result):
            self._set_busy(False)
            on_done(result)

        def failed(error):
            self._set_busy(False)
            self.show_error(error)

        run_task(self, work, done, failed)

    def show_error(self, error: Exception) -> None:
        if isinstance(error, FormError):
            for name, reason in error.errors.items():
                self.fields[name].set_error(reason)
            first = next(name for name in self.fields if name in error.errors)
            self.fields[first].edit.setFocus()
        elif isinstance(error, (LoginError, DatabaseError)):
            self.show_message(str(error))
        else:
            raise error

    def show_message(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))
        self.message_changed.emit()

    def _try_submit(self) -> None:
        if self._busy:
            return
        for field in self.fields.values():
            field.set_error("")
        self.show_message("")
        self.submit()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.button.setEnabled(not busy)
        self.button.setText(self._busy_text if busy else self._submit_text)
        self.busy_changed.emit(busy)
