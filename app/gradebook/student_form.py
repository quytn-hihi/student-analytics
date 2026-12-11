"""Biểu mẫu thêm hoặc sửa một sinh viên trong bảng điểm đang soạn."""

from PyQt6.QtCore import pyqtSignal

from app.gradebook.gradebook import Gradebook
from app.gradebook.students import normalize_code
from app.common.validation import FormError
from app.shared_ui.form import Form


class StudentForm(Form):
    succeeded = pyqtSignal(object)  # (MSSV, họ tên)

    def __init__(self, gradebook: Gradebook, editing: int | None = None):
        """`editing` là số thứ tự dòng đang sửa, None là thêm mới."""
        super().__init__(
            "Thêm sinh viên" if editing is None else "Sửa sinh viên",
            "Thêm sinh viên" if editing is None else "Cập nhật",
            "",
        )
        self.gradebook = gradebook
        self.editing = editing
        self.add_field("code", "MSSV")
        self.add_field("name", "Họ tên")
        self._code = self.fields["code"].edit
        self._name = self.fields["name"].edit
        if editing is not None:
            row = gradebook.rows[editing]
            self.set_value("code", row.code)
            self.set_value("name", row.name)
        self._code.textChanged.connect(self._on_code_changed)
        self._update_name()

    def _on_code_changed(self, text: str):
        normalized = normalize_code(text)
        if normalized != text:
            # Giữ con trỏ đúng chỗ khi gõ chen vào giữa
            position = len(normalize_code(text[: self._code.cursorPosition()]))
            self._code.setText(normalized)  # gọi lại hàm này
            self._code.setCursorPosition(position)
            return
        self._update_name()

    def _update_name(self):
        """MSSV đã có ở môn khác thì điền họ tên đã lưu và không cho nhập tên khác."""
        field = self.fields["name"]
        code = self._code.text()
        locked = self.gradebook.locked_name(code, self.editing)
        if locked is not None:
            self._name.setText(locked)
            field.set_hint("Đã học môn khác của bạn, họ tên lấy theo đó.")
        elif self._name.isReadOnly():
            self._name.clear()  # bỏ tên tự điền của MSSV trước
            field.set_hint("")
        elif self.editing is not None and code in self.gradebook.known_students:
            field.set_hint("Đổi họ tên sẽ đổi ở mọi môn có sinh viên này.")
        else:
            field.set_hint("")
        self._name.setReadOnly(locked is not None)

    def submit(self):
        try:
            result = self.gradebook.check_student(
                self.value("code"), self.value("name"), self.editing
            )
        except FormError as error:
            self.show_error(error)
        else:
            self.succeeded.emit(result)
