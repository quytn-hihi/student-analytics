"""Khung chung của tab 2 và tab 3: chỉ đọc dữ liệu đã lưu trong CSDL."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QWidget
from qfluentwidgets import PushButton, ScrollArea

from app.analysis.saved_course import SavedCourse
from app.shared_ui import theme
from app.shared_ui.form import make_label
from app.shared_ui.grid import LEFT, Column, Grid


class SavedDataTab(QWidget):
    """Lớp con viết build(): dựng nội dung khi mọi sinh viên đã đủ điểm."""

    retry_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._waiting: list[SavedCourse] | None = None  # dữ liệu đợi tới khi mở tab mới dựng
        self.dirty_note = make_label(
            "Bảng điểm có thay đổi chưa lưu. Số liệu ở đây theo lần lưu gần nhất.",
            theme.SIZE_BODY,
            theme.DANGER,
        )
        self.status = make_label("", theme.SIZE_BODY, theme.INK)
        self.retry_button = PushButton("Thử lại", self)
        self.retry_button.clicked.connect(self.retry_requested)
        self.missing_table = Grid(self)
        self.missing_table.setAccessibleName("Sinh viên chưa đủ điểm")
        self.scroll = ScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._filler = QWidget(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.addWidget(self.dirty_note)
        root.addWidget(self.status)
        root.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignLeft)
        root.addWidget(self.missing_table, 1)
        root.addWidget(self.scroll, 1)
        root.addWidget(self._filler, 1)
        self.set_dirty(False)
        self._show(status="")

    def _show(self, status="", retry=False, missing=False, content=False):
        self.status.setText(status)
        self.status.setVisible(bool(status))
        self.retry_button.setVisible(retry)
        self.missing_table.setVisible(missing)
        self.scroll.setVisible(content)
        self._filler.setVisible(not (missing or content))

    def set_dirty(self, dirty: bool) -> None:
        self.dirty_note.setVisible(dirty)

    def showEvent(self, e):
        super().showEvent(e)
        if self._waiting is not None:
            self.show_history(self._waiting)

    def show_loading(self) -> None:
        self._waiting = None
        self._show("Đang tải…")

    def show_error(self, text: str) -> None:
        self._show(text, retry=True)

    def show_history(self, history: list[SavedCourse]) -> None:
        """`history`: môn đang mở, rồi các kỳ trước có cùng mã môn."""
        self._waiting = None
        if not self.isVisible():
            self._waiting = history
            return
        course = history[0]
        if not course.students:
            self._show("Chưa có dữ liệu, hãy lưu bảng điểm.")
        elif missing := course.missing:
            self.missing_table.set_content(
                [
                    Column("MSSV", 100, LEFT),
                    Column("Họ tên", 220, LEFT),
                    Column("Cột còn thiếu", 300, LEFT, stretch=True),
                ],
                [[m.code, m.name, ", ".join(m.columns)] for m in missing],
            )
            self._show(
                f"Còn {len(missing)} sinh viên chưa đủ điểm, chưa thể phân tích.", missing=True
            )
        else:
            content = QWidget()
            content.setObjectName("content")
            content.setStyleSheet("#content { background: transparent; }")
            layout = QVBoxLayout(content)
            layout.setContentsMargins(0, 4, 14, 16)  # chừa chỗ cho thanh cuộn
            layout.setSpacing(28)
            self.build(layout, history)
            layout.addStretch()
            self.scroll.setWidget(content)  # nội dung cũ bị hủy
            self.scroll.viewport().setStyleSheet("background: transparent;")
            self._show(content=True)

    def build(self, layout: QVBoxLayout, history: list[SavedCourse]) -> None:
        raise NotImplementedError
