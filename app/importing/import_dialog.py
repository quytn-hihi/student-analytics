"""Cửa sổ xem trước file trước khi nhập sinh viên vào bảng điểm."""

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import ComboBox, MessageBoxBase, PushButton, setFont

from app.gradebook.gradebook import Gradebook, StudentRow
from app.importing.rules import FIELDS, REQUIRED, FileData, Preview, check_file, guess_columns
from app.shared_ui import theme
from app.shared_ui.dialog_footer import arrange_buttons
from app.shared_ui.elided_label import ElidedLabel
from app.shared_ui.form import make_label
from app.shared_ui.grid import CENTER, LEFT, Column, Grid

MAX_LABEL = 18  # số ký tự tối đa của tên cột trong ô chọn


def column_letter(position: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA, giống Excel."""
    letters = ""
    position += 1
    while position:
        position, rest = divmod(position - 1, 26)
        letters = chr(ord("A") + rest) + letters
    return letters


class ImportDialog(MessageBoxBase):
    def __init__(self, file_name: str, data: FileData, gradebook: Gradebook, parent: QWidget):
        super().__init__(parent.window())
        self.data = data
        self.gradebook = gradebook
        self.columns = guess_columns(data.header)
        self.preview: Preview | None = None
        self.wants_other_file = False

        title = ElidedLabel(f"Nhập sinh viên từ {file_name}")
        setFont(title, theme.SIZE_SECTION, QFont.Weight.DemiBold)
        self.summary = make_label("", theme.SIZE_BODY, theme.INK)
        self.table = Grid(self)
        self.table.setAccessibleName("Dữ liệu trong file")
        self.issue_title = make_label("", theme.SIZE_BODY, theme.INK, QFont.Weight.DemiBold)
        self.issue_table = Grid(self)
        self.issue_table.setAccessibleName("Danh sách lỗi")
        self.issue_table.selectionModel().selectionChanged.connect(self._show_issue_cell)

        self.viewLayout.setSpacing(10)
        self.viewLayout.setContentsMargins(24, 20, 24, 16)
        self.viewLayout.addWidget(title)
        self.viewLayout.addLayout(self._build_columns())
        self.viewLayout.addWidget(self.summary)
        self.viewLayout.addWidget(self.table, 3)
        self.viewLayout.addWidget(self.issue_title)
        self.viewLayout.addWidget(self.issue_table, 2)

        self.other_button = PushButton("Chọn file khác", self.buttonGroup)
        self.other_button.clicked.connect(self._choose_other)
        arrange_buttons(self, self.cancelButton, self.other_button, self.yesButton)
        self.cancelButton.setText("Hủy")

        window = parent.window()
        self.widget.setFixedSize(min(1200, window.width() - 64), min(820, window.height() - 48))
        self.refresh()

    def _build_columns(self) -> QHBoxLayout:
        options = [("Không có", None)]
        for position in range(self.data.column_count):
            text = " ".join(self.data.header.cell(position).split())
            label = f"{column_letter(position)}: {text}" if text else column_letter(position)
            if len(label) > MAX_LABEL:
                label = label[: MAX_LABEL - 1] + "…"
            options.append((label, position))

        row = QHBoxLayout()
        row.setSpacing(12)
        self.column_boxes: dict[str, ComboBox] = {}
        for field, name in FIELDS.items():
            box = ComboBox(self)
            box.setAccessibleName(f"Cột {name} trong file")
            for text, data in options:
                box.addItem(text, userData=data)
            box.setCurrentIndex(box.findData(self.columns[field]))
            box.currentIndexChanged.connect(lambda _, field=field: self._choose_column(field))
            required = " (bắt buộc)" if field in REQUIRED else ""
            caption = make_label(name + required, theme.SIZE_BODY, theme.INK)
            caption.setBuddy(box)
            column = QVBoxLayout()
            column.setSpacing(4)
            column.addWidget(caption)
            column.addWidget(box)
            row.addLayout(column, 1)
            self.column_boxes[field] = box
        return row

    def _choose_column(self, field: str):
        self.columns[field] = self.column_boxes[field].currentData()
        self.refresh()

    # ---- Hiển thị

    def refresh(self):
        self.preview = check_file(self.data, self.columns, self.gradebook)
        self._fields = [f for f in FIELDS if f in REQUIRED or self.columns[f] is not None]
        self._show_data()
        self._show_issues()
        self._show_summary()

    def _show_data(self):
        columns = [Column("Dòng", 60)]
        for field in self._fields:
            if field == "name":
                columns.append(Column(FIELDS[field], 200, LEFT, stretch=True))
            else:
                columns.append(Column(FIELDS[field], 110, LEFT if field == "code" else CENTER))
        rows = [
            [str(row.number)] + [row.cell(self.columns[field]) for field in self._fields]
            for row in self.data.rows
        ]
        self._row_of = {row.number: position for position, row in enumerate(self.data.rows)}

        colors, tooltips = {}, {}
        # Cảnh báo đứng sau lỗi, nên đi ngược để màu lỗi đè lên màu cảnh báo
        for issue in reversed(self.preview.issues):
            row = self._row_of.get(issue.number)
            if row is not None and issue.field in self._fields:
                cell = (row, self._fields.index(issue.field) + 1)
                colors[cell] = theme.CELL_ERROR if issue.is_error else theme.CELL_WARNING
                tooltips[cell] = issue.reason
        self.table.set_content(columns, rows, colors, tooltips)

    def _show_issues(self):
        issues = self.preview.issues
        self.issue_table.set_content(
            [
                Column("Dòng", 60),
                Column("Cột", 110, LEFT),
                Column("Giá trị", 180, LEFT),
                Column("Lý do", 300, LEFT, stretch=True),
            ],
            [[str(i.number), i.column, i.value, i.reason] for i in issues],
        )
        errors = self.preview.error_count
        warnings = len(issues) - errors
        parts = [f"{errors} lỗi"] if errors else []
        parts += [f"{warnings} cảnh báo"] if warnings else []
        self.issue_title.setText(" và ".join(parts).capitalize())
        self.issue_title.setVisible(bool(issues))
        self.issue_table.setVisible(bool(issues))

    def _show_summary(self):
        preview, count = self.preview, len(self.preview.students)
        missing = [FIELDS[f] for f in REQUIRED if self.columns[f] is None]
        if missing:
            text = f"Chưa rõ cột nào là {' và '.join(missing)}. Hãy chọn ở hàng trên."
        elif preview.error_count:
            text = "File có lỗi nên chưa nhập được. Hãy sửa các ô đỏ trong file rồi chọn lại."
        elif not count:
            text = "File không có dòng sinh viên nào."
        else:
            text = f"File hợp lệ, có {count} sinh viên."
            if preview.issues:
                text += " Các ô vàng sẽ được làm tròn về 1 chữ số thập phân."
        self.summary.setText(text)
        self.summary.setStyleSheet(f"color: {theme.INK if preview.can_import else theme.DANGER};")
        self.yesButton.setEnabled(preview.can_import)
        self.yesButton.setText(f"Nhập {count} sinh viên" if preview.can_import else "Nhập")

    def _show_issue_cell(self):
        """Chọn một lỗi thì cuộn bảng dữ liệu tới đúng ô đó."""
        rows = self.issue_table.selectionModel().selectedRows()
        if not rows:
            return
        issue = self.preview.issues[rows[0].row()]
        row = self._row_of.get(issue.number)
        if row is not None and issue.field in self._fields:
            index = self.table.content.index(row, self._fields.index(issue.field) + 1)
            self.table.setCurrentIndex(index)
            self.table.scrollTo(index)

    # ---- Kết quả

    def _choose_other(self):
        self.wants_other_file = True
        self.reject()

    def run(self) -> list[StudentRow] | None:
        """Mở cửa sổ, trả về các sinh viên được nhập hoặc None."""
        accepted = self.exec()
        self.deleteLater()
        return self.preview.students if accepted else None
