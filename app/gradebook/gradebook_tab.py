"""Tab 1: danh sách sinh viên, bảng điểm, trọng số và nút Lưu."""

from pathlib import Path
from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import FluentIcon, PrimaryPushButton, PushButton, SpinBox, setCustomStyleSheet

from app.gradebook.gradebook import Gradebook
from app.gradebook.grading import COMPONENTS
from app.importing.rules import FileData, ImportFileError
from app.gradebook import queries
from app.common.database import Database, DatabaseError
from app.importing.reader import read_file
from app.shared_ui import theme
from app.shared_ui.confirm import DeleteBox, DeleteChoice, confirm_delete
from app.shared_ui.form_dialog import FormDialog
from app.importing.import_dialog import ImportDialog
from app.gradebook.student_form import StudentForm
from app.shared_ui.tasks import run_task
from app.shared_ui.form import make_label
from app.gradebook.gradebook_table import CODE, FIRST_SCORE, GradebookModel, GradebookTable


class WeightBox(SpinBox):
    """Ô trọng số: gõ số, hoặc bấm mũi tên để tăng giảm 5%. Lăn chuột không đổi giá trị."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 100)
        self.setSuffix("%")
        self.setSingleStep(5)
        # Gọn hơn mặc định để bốn ô và dòng tổng vừa một hàng ở cửa sổ nhỏ nhất
        self.hBoxLayout.setSpacing(0)
        self.hBoxLayout.setContentsMargins(0, 4, 2, 4)
        padding = "SpinBox { padding: 0 64px 0 6px; }"
        setCustomStyleSheet(self, padding, padding)
        self.setFixedWidth(116)

    def wheelEvent(self, e):
        e.ignore()


class GradebookTab(QWidget):
    saved = pyqtSignal()
    state_changed = pyqtSignal()
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    last_folder = ""  # thư mục của file nhập gần nhất

    def __init__(
        self, db: Database, user_id: int, course_id: int, gradebook: Gradebook, parent=None
    ):
        super().__init__(parent)
        self.db, self.user_id, self.course_id = db, user_id, course_id
        self.gradebook = gradebook
        self.saving = False

        self.model = GradebookModel(gradebook, self)
        self.table = GradebookTable(self.model, self)
        self.empty_label = make_label(
            "Môn này chưa có sinh viên. Bấm Nhập từ file hoặc Thêm sinh viên.",
            theme.SIZE_BODY,
            theme.INK_MUTED,
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignTop)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        root.addLayout(self._build_toolbar())
        root.addWidget(self._build_weights())
        root.addWidget(self.locked_label)
        root.addWidget(self.table, 1)
        root.addWidget(self.empty_label, 1)

        shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self._save_by_keyboard)

        # Đợi bảng xử lý xong cú bấm chuột rồi mới hỏi và xóa
        self.table.delete_requested.connect(
            lambda row: self._confirm_and_delete([row]), Qt.ConnectionType.QueuedConnection
        )
        self.model.edited.connect(self.update_state)
        self.model.modelReset.connect(self.update_state)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self.update_state())
        self.update_state()

    def _build_weights(self) -> QWidget:
        """Các ô trọng số trên một dòng, ngay trên tiêu đề cột của bảng.

        Khi trọng số đã khóa thì ẩn đi, thay bằng một dòng chữ.
        """
        self.locked_label = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.weights_row = QWidget(self)
        row = QHBoxLayout(self.weights_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.weight_boxes: dict[str, WeightBox] = {}
        for component in COMPONENTS:
            box = WeightBox(self)
            box.setValue(self.gradebook.weights[component.key])
            box.setAccessibleName(f"Trọng số {component.label}")
            box.valueChanged.connect(lambda value, key=component.key: self._set_weight(key, value))
            caption = make_label(component.label, theme.SIZE_BODY, theme.INK)
            caption.setBuddy(box)
            row.addWidget(caption)
            row.addWidget(box)
            row.addSpacing(10)
            self.weight_boxes[component.key] = box
        self.weights_label = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        row.addWidget(self.weights_label, 1)
        return self.weights_row

    def _build_toolbar(self) -> QHBoxLayout:
        self.add_button = PushButton(FluentIcon.ADD, "Thêm sinh viên", self)
        self.import_button = PushButton(FluentIcon.DOCUMENT, "Nhập từ file", self)
        self.edit_button = PushButton("Sửa", self)
        self.delete_button = PushButton("Xóa", self)
        self.save_button = PrimaryPushButton("Lưu", self)
        self.save_button.setMinimumWidth(96)
        self.state_label = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.add_button.clicked.connect(self.add_student)
        self.import_button.clicked.connect(self.import_file)
        self.edit_button.clicked.connect(self.edit_student)
        self.delete_button.clicked.connect(self.delete_students)
        self.save_button.clicked.connect(lambda: self.save())

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.import_button)
        row.addWidget(self.add_button)
        row.addSpacing(16)  # tách nhóm thêm với nhóm sửa dòng đang chọn
        row.addWidget(self.edit_button)
        row.addWidget(self.delete_button)
        row.addStretch()
        row.addWidget(self.state_label)
        row.addSpacing(4)
        row.addWidget(self.save_button)
        return row

    # ---- Trạng thái

    @property
    def problem(self) -> str | None:
        return self.gradebook.problem

    @property
    def is_dirty(self) -> bool:
        return self.gradebook.is_dirty

    def update_state(self):
        book = self.gradebook
        selected = self.table.selected_rows
        self.edit_button.setEnabled(len(selected) == 1)
        self.delete_button.setEnabled(bool(selected))
        self.table.setVisible(bool(book.rows))
        self.empty_label.setVisible(not book.rows)

        locked = book.weights_locked
        for box in self.weight_boxes.values():
            box.setEnabled(not locked)
        self.weights_row.setVisible(not locked)
        self.locked_label.setVisible(locked)
        weights = ", ".join(f"{c.label} {book.weights[c.key]}%" for c in book.active)
        self.locked_label.setText(f"Trọng số: {weights}. Đã khóa vì môn đã có điểm được lưu.")
        self.weights_label.setText(book.weights_message)
        self._color(self.weights_label, not book.weights_valid)

        problem, dirty = book.problem, book.is_dirty
        self.save_button.setEnabled(dirty and not problem and not self.saving)
        self.save_button.setText("Đang lưu…" if self.saving else "Lưu")
        # Lỗi trọng số đã hiện cạnh các ô trọng số
        score_problem = bool(problem) and book.weights_valid
        if score_problem:
            self.state_label.setText(problem)
        else:
            self.state_label.setText("Có thay đổi chưa lưu" if dirty and not self.saving else "")
        self._color(self.state_label, score_problem)
        self.state_changed.emit()

    @staticmethod
    def _color(label, is_error: bool):
        label.setStyleSheet(f"color: {theme.DANGER if is_error else theme.INK_MUTED};")

    def _set_weight(self, key: str, value: int):
        self.gradebook.weights[key] = value
        self.table.update_columns()
        self.model.refresh()
        self.update_state()

    # ---- Sinh viên

    def add_student(self):
        result = FormDialog(StudentForm(self.gradebook), self).run()
        if result:
            self._focus_row(self.model.add_student(*result))

    def edit_student(self):
        row = self.table.selected_rows[0]
        result = FormDialog(StudentForm(self.gradebook, row), self).run()
        if result:
            self._focus_row(self.model.update_student(row, *result))

    def delete_students(self):
        self._confirm_and_delete(self.table.selected_rows)

    def _confirm_and_delete(self, rows: list[int]):
        everyone = range(len(self.gradebook.rows))
        if len(rows) == len(everyone) > 1:
            self._confirm_and_delete_all()
            return
        if len(rows) == 1:
            student = self.gradebook.rows[rows[0]]
            title = f"Xóa {student.name} ({student.code}) khỏi môn?"
            button = "Xóa sinh viên này"
        else:
            title = f"Xóa {len(rows)} sinh viên khỏi môn?"
            button = f"Xóa {len(rows)} sinh viên"
        all_button = "Xóa tất cả sinh viên" if len(everyone) > 1 else ""
        content = "Điểm cũng bị xóa. Thay đổi có hiệu lực khi bạn bấm Lưu."
        choice = DeleteBox(self, title, content, button, all_button).ask()
        if choice is DeleteChoice.SELECTED:
            self.model.remove_students(rows)
        elif choice is DeleteChoice.ALL:
            self._confirm_and_delete_all()

    def _confirm_and_delete_all(self):
        """Xóa cả lớp là việc lớn nên hỏi riêng, kèm số sinh viên sẽ mất."""
        rows = list(range(len(self.gradebook.rows)))
        if confirm_delete(
            self,
            f"Xóa tất cả {len(rows)} sinh viên khỏi môn?",
            "Điểm của cả lớp cũng bị xóa. Thay đổi có hiệu lực khi bạn bấm Lưu.",
            "Xóa tất cả",
        ):
            self.model.remove_students(rows)

    def _focus_row(self, row: int):
        """Đưa con trỏ tới ô điểm đầu tiên của dòng, sẵn sàng nhập."""
        active = self.gradebook.active
        column = FIRST_SCORE + COMPONENTS.index(active[0]) if active else CODE
        index = self.model.index(row, column)
        self.table.setCurrentIndex(index)
        self.table.scrollTo(index)
        self.table.setFocus()

    def select_student(self, code: str):
        """Chọn dòng của một sinh viên, dùng khi mở môn từ trang Tìm kiếm."""
        for row, student in enumerate(self.gradebook.rows):
            if student.code == code:
                self._focus_row(row)

    # ---- Nhập từ file

    def import_file(self):
        self.commit_editor()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn file danh sách sinh viên",
            GradebookTab.last_folder,
            "Danh sách sinh viên (*.xlsx *.csv)",
        )
        if not path:
            return
        path = Path(path)
        GradebookTab.last_folder = str(path.parent)

        def failed(error):
            if not isinstance(error, ImportFileError):
                raise error
            self.failed.emit(f"{path.name}: {error}")

        run_task(self, lambda: read_file(path), lambda data: self._preview(path, data), failed)

    def _preview(self, path: Path, data: FileData):
        dialog = ImportDialog(path.name, data, self.gradebook, self)
        students = dialog.run()
        if dialog.wants_other_file:
            self.import_file()
        elif students:
            self._focus_row(self.model.add_students(students))
            self.succeeded.emit(f"Đã thêm {len(students)} sinh viên, bấm Lưu để ghi lại")

    # ---- Lưu

    def commit_editor(self):
        self.table.commit_editor()

    def _save_by_keyboard(self):
        self.commit_editor()
        if self.save_button.isEnabled():
            self.save()

    def save(self, then: Callable[[], None] | None = None):
        """Lưu vào CSDL; `then` được gọi khi lưu xong, bỏ qua nếu lưu lỗi."""
        if self.saving or self.gradebook.problem:
            return
        self.saving = True
        self.update_state()
        snapshot = self.gradebook.snapshot()

        def done(_):
            self.saving = False
            self.gradebook.mark_saved(snapshot)
            self.update_state()
            self.saved.emit()
            self.succeeded.emit("Đã lưu bảng điểm")
            if then:
                then()

        def failed(error):
            self.saving = False
            self.update_state()
            if not isinstance(error, DatabaseError):
                raise error
            self.failed.emit(str(error))

        run_task(
            self,
            lambda: queries.save(self.db, self.user_id, self.course_id, snapshot),
            done,
            failed,
        )
