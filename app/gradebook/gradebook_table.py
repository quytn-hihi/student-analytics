"""Bảng điểm nhập trực tiếp trong ô."""

from PyQt6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QHeaderView,
    QLineEdit,
    QWidget,
)
from qfluentwidgets import FluentIcon, TableItemDelegate, TableView, getFont, setCustomStyleSheet

from app.gradebook.gradebook import Gradebook, InvalidScore, StudentRow
from app.gradebook.grading import COMPONENTS, INCOMPLETE, format_score
from app.shared_ui import theme
from app.shared_ui.grid import draw_letter, keep_scroll_bar_below_header

NUMBER, CODE, NAME = 0, 1, 2
FIRST_SCORE = 3
TOTAL = FIRST_SCORE + len(COMPONENTS)
LETTER, GPA, STATUS = TOTAL + 1, TOTAL + 2, TOTAL + 3
EDIT, DELETE = STATUS + 1, STATUS + 2  # hai nút ở cuối dòng
COLUMN_COUNT = DELETE + 1

_HEADERS = {
    NUMBER: "STT",
    CODE: "MSSV",
    NAME: "Họ tên",
    TOTAL: "Tổng kết",
    LETTER: "Điểm chữ",
    GPA: "Hệ 4",
    STATUS: "Kết quả",
    EDIT: "",
    DELETE: "",
}
# Cộng lại vừa khít cửa sổ ở kích thước nhỏ nhất (window_size.MIN_WIDTH)
_WIDTHS = {
    NUMBER: 36, CODE: 74, TOTAL: 94, LETTER: 70, GPA: 40, STATUS: 78, EDIT: 30, DELETE: 34,
}
_SCORE_WIDTH = 83
_NAME_MIN_WIDTH = 134
_PADDING = 6

_CENTER = Qt.AlignmentFlag.AlignCenter
_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
Role = Qt.ItemDataRole

# Nút ở cuối dòng: (biểu tượng, màu khi trỏ chuột vào, tên)
_ACTIONS = {
    EDIT: (FluentIcon.EDIT, theme.ACCENT, "Sửa"),
    DELETE: (FluentIcon.DELETE, theme.DANGER, "Xóa"),
}


def component_at(column: int):
    """Cột điểm thành phần ở vị trí này, hoặc None."""
    return COMPONENTS[column - FIRST_SCORE] if FIRST_SCORE <= column < TOTAL else None


class GradebookModel(QAbstractTableModel):
    edited = pyqtSignal()

    def __init__(self, gradebook: Gradebook, parent=None):
        super().__init__(parent)
        self.gradebook = gradebook

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.gradebook.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else COLUMN_COUNT

    def headerData(self, section, orientation, role=Role.DisplayRole):
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Role.DisplayRole:
            component = component_at(section)
            if component:
                return f"{component.label}\n{self.gradebook.weights[component.key]}%"
            return _HEADERS[section]
        if role == Role.TextAlignmentRole:
            return _LEFT if section in (CODE, NAME) else _CENTER
        return None

    def flags(self, index):
        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if component_at(index.column()):
            flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    def data(self, index, role=Role.DisplayRole):
        if not index.isValid():
            return None
        column = index.column()
        if role in (Role.DisplayRole, Role.EditRole):
            return self._text(index.row(), column)
        if role == Role.TextAlignmentRole:
            return _LEFT if column in (CODE, NAME) else _CENTER
        if role == Role.ToolTipRole:
            invalid = self.invalid_score(index)
            if invalid:
                return invalid.reason
            if column in _ACTIONS:
                return f"{_ACTIONS[column][2]} sinh viên"
            return self.gradebook.rows[index.row()].name if column == NAME else None
        if role == Role.AccessibleTextRole and column in _ACTIONS:
            return f"{_ACTIONS[column][2]} {self.gradebook.rows[index.row()].name}"
        return None

    def _text(self, row: int, column: int) -> str:
        student = self.gradebook.rows[row]
        if component := component_at(column):
            score = student.scores[component.key]
            return score.text if isinstance(score, InvalidScore) else format_score(score)
        if column == NUMBER:
            return str(row + 1)
        if column == CODE:
            return student.code
        if column == NAME:
            return student.name
        if column in _ACTIONS:
            return ""
        result = self.gradebook.result(row)
        if result is None:
            incomplete = column == TOTAL and self.gradebook.is_incomplete(row)
            return INCOMPLETE if incomplete else ""
        return {
            TOTAL: format_score(result.total),
            LETTER: result.grade.letter,
            GPA: str(result.grade.gpa),
            STATUS: result.grade.status,
        }[column]

    def is_failed(self, row: int) -> bool:
        result = self.gradebook.result(row)
        return result is not None and not result.grade.passed

    def invalid_score(self, index) -> InvalidScore | None:
        component = component_at(index.column())
        if component is None:
            return None
        score = self.gradebook.rows[index.row()].scores[component.key]
        return score if isinstance(score, InvalidScore) else None

    def setData(self, index, value, role=Role.EditRole):
        component = component_at(index.column())
        if role != Role.EditRole or component is None:
            return False
        if str(value).strip() != self._text(index.row(), index.column()):
            self.gradebook.set_score(index.row(), component.key, str(value))
            self.dataChanged.emit(
                self.index(index.row(), 0), self.index(index.row(), COLUMN_COUNT - 1)
            )
            self.edited.emit()
        return True

    def refresh(self):
        """Trọng số vừa đổi: tính lại mọi dòng."""
        if self.gradebook.rows:
            self.dataChanged.emit(
                self.index(0, 0), self.index(self.rowCount() - 1, COLUMN_COUNT - 1)
            )
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, COLUMN_COUNT - 1)

    def add_student(self, code: str, name: str) -> int:
        return self.add_students([StudentRow(code, name)])

    def add_students(self, students: list[StudentRow]) -> int:
        """Thêm nhiều sinh viên, trả về dòng đầu tiên trong số vừa thêm."""
        self.beginResetModel()
        first = self.gradebook.add(students)
        self.endResetModel()
        self.edited.emit()
        return first

    def update_student(self, row: int, code: str, name: str) -> int:
        """Đổi MSSV, họ tên. Trả về dòng mới, vì đổi tên thì thứ tự cũng đổi."""
        self.beginResetModel()
        row = self.gradebook.rename(row, code, name)
        self.endResetModel()
        self.edited.emit()
        return row

    def remove_students(self, rows: list[int]):
        self.beginResetModel()
        self.gradebook.remove(rows)
        self.endResetModel()
        self.edited.emit()


class GradebookDelegate(TableItemDelegate):
    """Ô điểm có khung riêng để thấy chỗ nhập; dòng không đạt và điểm chữ có màu."""

    def paint(self, painter: QPainter, option, index):
        view, model = self.parent(), index.model()
        rect, row, column = QRect(option.rect), index.row(), index.column()
        text = index.data(Role.DisplayRole)

        painter.save()
        if view.selectionModel().isRowSelected(row, QModelIndex()):
            painter.fillRect(rect, QColor(theme.SELECTED))
        elif model.is_failed(row):
            painter.fillRect(rect, QColor(theme.FAILED_ROW))
        painter.setPen(QColor(theme.LINE))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if component_at(column):
            is_current = index == view.currentIndex()
            self._draw_score(painter, rect, text, model.invalid_score(index), is_current)
        elif column in _ACTIONS:
            icon, hover_color, _ = _ACTIONS[column]
            area = QRectF(0, 0, 15, 15)
            area.moveCenter(QRectF(rect).center())
            hovered = view.hovered_action == (row, column)
            icon.render(painter, area, fill=hover_color if hovered else theme.INK_MUTED)
        elif column == LETTER and text:
            draw_letter(painter, rect, text)
        else:
            failed = column == STATUS and model.is_failed(row)
            self._draw_text(painter, rect, text, column, failed)
        painter.restore()

    @staticmethod
    def score_box(rect: QRect) -> QRect:
        """Khung ô điểm bên trong ô của bảng."""
        return rect.adjusted(6, 5, -6, -6)

    def _draw_score(self, painter, rect, text, invalid, is_current):
        box = self.score_box(rect)
        if invalid:
            border, width = theme.DANGER, 2 if is_current else 1
        elif is_current:
            border, width = theme.ACCENT, 2
        else:
            border, width = theme.LINE, 1
        painter.setPen(QPen(QColor(border), width))
        painter.setBrush(QColor(theme.INVALID if invalid else theme.SURFACE))
        inset = width / 2
        painter.drawRoundedRect(QRectF(box).adjusted(inset, inset, -inset, -inset), 4, 4)

        painter.setFont(getFont(13))
        painter.setPen(QColor(theme.DANGER if invalid else theme.INK))
        self._draw_elided(painter, box.adjusted(8, 0, -8, 0), _RIGHT, text)

    def _draw_text(self, painter, rect, text, column, failed):
        muted = column == NUMBER or text == INCOMPLETE
        bold = failed or column == CODE or (column == TOTAL and not muted)
        painter.setFont(getFont(13, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
        color = theme.DANGER if failed else theme.INK_MUTED if muted else theme.INK
        painter.setPen(QColor(color))
        align = _LEFT if column in (CODE, NAME) else _CENTER
        self._draw_elided(painter, rect.adjusted(_PADDING, 0, -_PADDING, 0), align, text)

    @staticmethod
    def _draw_elided(painter, area, align, text):
        text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, area.width())
        painter.drawText(area, align, text)

    def createEditor(self, parent: QWidget, option, index) -> QWidget:
        editor = QLineEdit(parent)
        editor.setAlignment(_RIGHT)
        editor.setMaxLength(10)
        editor.setFont(getFont(13))
        editor.setStyleSheet(
            f"QLineEdit {{ border: 2px solid {theme.ACCENT}; border-radius: 4px;"
            f" padding: 0 4px; background: white;"
            f" color: {theme.INK}; selection-background-color: {theme.ACCENT}; }}"
        )
        return editor

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(self.score_box(option.rect))

    def eventFilter(self, editor, e):
        # Mũi tên lên, xuống khi đang gõ: ghi ô này rồi sang dòng khác
        if e.type() == QEvent.Type.KeyPress and e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            view = self.parent()
            self.commitData.emit(editor)
            self.closeEditor.emit(editor, QAbstractItemDelegate.EndEditHint.NoHint)
            view.move_row(-1 if e.key() == Qt.Key.Key_Up else 1)
            return True
        return super().eventFilter(editor, e)


class GradebookTable(TableView):
    edit_requested = pyqtSignal(int)  # bấm nút Sửa ở dòng này
    delete_requested = pyqtSignal(int)  # bấm thùng rác ở dòng này

    # Nút cuối dòng, dạng (dòng, cột), đang được trỏ chuột hoặc đang được nhấn giữ
    hovered_action: tuple[int, int] | None = None
    _pressed_action: tuple[int, int] | None = None

    def __init__(self, model: GradebookModel, parent=None):
        super().__init__(parent)
        self.setItemDelegate(GradebookDelegate(self))
        self.setModel(model)
        self.setAccessibleName("Bảng điểm")
        self.setBorderVisible(True)
        # Đặt chung một lệnh: gọi riêng header.setStyleSheet() làm Qt bị sập
        qss = (
            "QTableView { border-radius: 6px; }"
            "QHeaderView::section:horizontal {"
            f" background-color: {theme.ACCENT}; color: white; border: none;"
            f" font-weight: 600; padding: 0 {_PADDING}px; }}"
        )
        setCustomStyleSheet(self, qss, qss)
        self.setAlternatingRowColors(False)
        self.setWordWrap(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(40)

        header = self.horizontalHeader()
        header.setFixedHeight(48)
        header.setSectionsClickable(False)
        header.setMinimumSectionSize(30)
        for column in range(COLUMN_COUNT):
            if column != NAME:
                self.setColumnWidth(column, _WIDTHS.get(column, _SCORE_WIDTH))
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.update_columns()

    # ---- Nút Sửa và thùng rác ở cuối dòng

    def _action_at(self, position) -> tuple[int, int] | None:
        index = self.indexAt(position)
        return (index.row(), index.column()) if index.column() in _ACTIONS else None

    def mousePressEvent(self, e):
        action = self._action_at(e.pos())
        if e.button() != Qt.MouseButton.LeftButton or action is None:
            super().mousePressEvent(e)
            return
        # Tự xử lý để không làm mất các dòng đang chọn: chọn nhiều người rồi bấm thùng rác
        # ở một trong số đó là xóa tất cả những người đang chọn.
        self.commit_editor()
        self._pressed_action = action
        if action[0] not in self.selected_rows:
            self.selectRow(action[0])

    def mouseReleaseEvent(self, e):
        if self._pressed_action is None:
            super().mouseReleaseEvent(e)
            return
        pressed, self._pressed_action = self._pressed_action, None
        if self._action_at(e.pos()) == pressed:  # rê ra ngoài rồi mới thả thì thôi
            row, column = pressed
            (self.edit_requested if column == EDIT else self.delete_requested).emit(row)

    def mouseDoubleClickEvent(self, e):
        if self._action_at(e.pos()) is None:
            super().mouseDoubleClickEvent(e)

    def mouseMoveEvent(self, e):
        if self._pressed_action is None:
            super().mouseMoveEvent(e)
        self._set_hovered_action(self._action_at(e.pos()))

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self._set_hovered_action(None)

    def _set_hovered_action(self, action: tuple[int, int] | None):
        if action != self.hovered_action:
            self.hovered_action = action
            hand, arrow = Qt.CursorShape.PointingHandCursor, Qt.CursorShape.ArrowCursor
            self.viewport().setCursor(hand if action else arrow)
            self.viewport().update()

    # ---- Độ rộng cột

    def update_columns(self):
        """Ẩn cột điểm có trọng số 0%."""
        active = self.model().gradebook.active
        for offset, component in enumerate(COMPONENTS):
            self.setColumnHidden(FIRST_SCORE + offset, component not in active)
        self._fit_name_column()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_name_column()
        keep_scroll_bar_below_header(self)

    def _fit_name_column(self):
        """Cột Họ tên chiếm phần còn lại; cửa sổ hẹp thì bảng cuộn ngang."""
        if self.model() is None:
            return
        others = sum(self.columnWidth(c) for c in range(COLUMN_COUNT) if c != NAME)
        self.setColumnWidth(NAME, max(_NAME_MIN_WIDTH, self.viewport().width() - others))

    @property
    def selected_rows(self) -> list[int]:
        return sorted(i.row() for i in self.selectionModel().selectedRows(CODE))

    def commit_editor(self):
        """Ghi ô đang gõ dở vào bảng (trước khi Lưu hoặc rời đi)."""
        if self.state() == QAbstractItemView.State.EditingState:
            self.setFocus()

    # ---- Di chuyển bằng bàn phím

    def move_row(self, step: int):
        row, column = self.currentIndex().row() + step, self.currentIndex().column()
        if 0 <= row < self.model().rowCount():
            self.setCurrentIndex(self.model().index(row, column))

    def move_score(self, step: int):
        """Sang ô điểm kế tiếp hoặc phía trước, hết dòng thì sang dòng khác."""
        columns = [c for c in range(FIRST_SCORE, TOTAL) if not self.isColumnHidden(c)]
        current = self.currentIndex()
        if not columns or not current.isValid():
            return
        cells = [(r, c) for r in range(self.model().rowCount()) for c in columns]
        here = (current.row(), current.column())
        if step > 0:
            target = next((cell for cell in cells if cell > here), None)
        else:
            target = next((cell for cell in reversed(cells) if cell < here), None)
        if target:
            self.setCurrentIndex(self.model().index(*target))

    def closeEditor(self, editor, hint):
        Hint = QAbstractItemDelegate.EndEditHint
        super().closeEditor(editor, Hint.NoHint)
        if hint == Hint.SubmitModelCache:
            self.move_row(1)
        elif hint == Hint.EditNextItem:
            self.move_score(1)
        elif hint == Hint.EditPreviousItem:
            self.move_score(-1)

    def keyPressEvent(self, e):
        index = self.currentIndex()
        if self.state() == QAbstractItemView.State.EditingState:
            # Phím lọt ra từ ô đang gõ (ví dụ Enter), ô đó đã tự xử lý
            super().keyPressEvent(e)
        elif e.key() == Qt.Key.Key_Tab:
            self.move_score(1)
        elif e.key() == Qt.Key.Key_Backtab:
            self.move_score(-1)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.move_row(1)
        elif e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if component_at(index.column()):
                self.model().setData(index, "")
        else:
            super().keyPressEvent(e)
