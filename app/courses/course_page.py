"""Trang của một môn học: bảng điểm, phân tích số liệu, biểu đồ."""

from datetime import date
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QStandardPaths, Qt, pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QStackedWidget, QVBoxLayout, QWidget
from qfluentwidgets import PushButton, SegmentedWidget

from app.accounts.rules import User
from app.gradebook import queries
from app.analysis import queries as history_queries
from app.common.database import Database, DatabaseError
from app.export.excel_export import export_gradebook
from app.export.files import ExportError, export_name, write_file
from app.export.pdf_export import export_report
from app.shared_ui import theme
from app.courses.unsaved_dialog import Choice, UnsavedDialog
from app.analysis.analysis_tab import AnalysisTab
from app.shared_ui.page import BasePage
from app.charts.charts_tab import ChartsTab
from app.gradebook.gradebook_tab import GradebookTab
from app.analysis.saved_data_tab import SavedDataTab
from app.shared_ui.tasks import run_task
from app.shared_ui.form import make_label


class CoursePage(BasePage):
    saved = pyqtSignal()

    last_folder = ""  # thư mục của file xuất gần nhất

    def __init__(
        self,
        db: Database,
        user: User,
        course_id: int,
        title: str,
        student_code: str = "",
        parent=None,
    ):
        """`student_code`: sinh viên được chọn sẵn khi mở."""
        super().__init__("coursePage", title, parent)
        self.db, self.user, self.course_id = db, user, course_id
        self.student_code = student_code
        self.info: queries.CourseInfo | None = None
        self._exporting = False
        self.gradebook_tab: GradebookTab | None = None
        self.saved_tabs: list[SavedDataTab] = []
        self._stale = True  # dữ liệu ở tab 2, tab 3 cần tải lại
        self._request = 0
        self._asking = False

        self.info_label = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.excel_button = PushButton("Xuất Excel", self)
        self.pdf_button = PushButton("Xuất PDF", self)
        self.excel_button.clicked.connect(self.export_excel)
        self.pdf_button.clicked.connect(self.export_pdf)

        # Đầu trang: tên môn và thông tin kỳ gom một khối, nút xuất bên phải
        heading = QVBoxLayout()
        heading.setSpacing(2)
        self.title_row.removeWidget(self.title_label)
        heading.addWidget(self.title_label)
        heading.addWidget(self.info_label)
        top = Qt.AlignmentFlag.AlignTop
        self.title_row.addLayout(heading, 1)
        self.title_row.addWidget(self.excel_button, 0, top)
        self.title_row.addWidget(self.pdf_button, 0, top)

        self.status = make_label("", theme.SIZE_BODY, theme.INK_MUTED)
        self.retry_button = PushButton("Thử lại", self)
        self.retry_button.clicked.connect(self.load)

        self.tab_switch = SegmentedWidget(self)
        self.tabs = QStackedWidget(self)

        self.body.setAlignment(Qt.AlignmentFlag(0))
        self.body.setSpacing(16)
        self.body.addWidget(self.status)
        self.body.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.tab_switch, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.tabs, 1)
        self.load()

    # ---- Tải dữ liệu

    def load(self):
        self._show_status("Đang tải…")

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            self._show_status(str(error), retry=True)

        run_task(
            self,
            lambda: queries.load(self.db, self.user.id, self.course_id),
            self._show_course,
            failed,
        )

    def _show_status(self, text: str, retry: bool = False):
        self.status.setText(text)
        self.status.setVisible(bool(text))
        self.retry_button.setVisible(retry)
        for widget in (self.info_label, self.tab_switch, self.excel_button, self.pdf_button):
            widget.setVisible(not text)
        # Không ẩn self.tabs: nó giữ phần trống bên dưới

    def refresh_info(self):
        """Cập nhật tên môn và thông tin kỳ, không đụng tới điểm đang nhập dở."""

        def done(data: queries.CourseData):
            if self.gradebook_tab is not None:  # chưa tải xong lần đầu thì đã có sẵn thông tin mới
                self._show_info(data.info)
                self._mark_stale()

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            self.notify_error(str(error))

        run_task(
            self,
            lambda: queries.load(self.db, self.user.id, self.course_id),
            done,
            failed,
        )

    def _show_info(self, info: queries.CourseInfo):
        self.info = info
        self.title_label.setText(f"{info.code} {info.name}")
        self.info_label.setText(
            f"Học kỳ {info.semester}, năm học {info.year_name}, {info.credits} tín chỉ"
        )

    def _show_course(self, data: queries.CourseData):
        self._show_info(data.info)
        self.gradebook_tab = GradebookTab(
            self.db, self.user.id, self.course_id, data.gradebook, self
        )
        self.gradebook_tab.saved.connect(self._mark_stale)
        self.gradebook_tab.saved.connect(self.saved)
        self.gradebook_tab.state_changed.connect(self._update_export_buttons)
        self.gradebook_tab.succeeded.connect(self.notify)
        self.gradebook_tab.failed.connect(self.notify_error)
        self.analysis_tab = AnalysisTab(self)
        self.charts_tab = ChartsTab(self)
        self.saved_tabs = [self.analysis_tab, self.charts_tab]
        for tab in self.saved_tabs:
            tab.retry_requested.connect(self.load_history)

        self._add_tab("gradebook", "Bảng điểm", self.gradebook_tab)
        self._add_tab("analysis", "Phân tích số liệu", self.analysis_tab)
        self._add_tab("charts", "Biểu đồ", self.charts_tab)
        self.tab_switch.setCurrentItem("gradebook")
        self._show_status("")
        self._update_export_buttons()
        if self.student_code:
            self.gradebook_tab.select_student(self.student_code)

    def _add_tab(self, key: str, text: str, widget: QWidget):
        self.tabs.addWidget(widget)
        self.tab_switch.addItem(key, text, onClick=lambda: self._open_tab(widget))

    def _open_tab(self, widget: QWidget):
        self.gradebook_tab.commit_editor()
        self.tabs.setCurrentWidget(widget)
        if widget in self.saved_tabs:
            widget.set_dirty(self.gradebook_tab.is_dirty)
            if self._stale:
                self.load_history()

    # ---- Dữ liệu đã lưu cho tab 2 và tab 3

    def _mark_stale(self):
        self._stale = True

    def load_history(self):
        self._stale = False
        self._request += 1
        request = self._request
        for tab in self.saved_tabs:
            tab.show_loading()

        def done(history):
            if request == self._request:
                for tab in self.saved_tabs:
                    tab.show_history(history)

        def failed(error):
            if not isinstance(error, DatabaseError):
                raise error
            if request == self._request:
                self._stale = True
                for tab in self.saved_tabs:
                    tab.show_error(str(error))

        run_task(
            self,
            lambda: history_queries.load_history(self.db, self.user.id, self.course_id),
            done,
            failed,
        )

    # ---- Xuất file

    def _update_export_buttons(self):
        """Chỉ xuất dữ liệu đã lưu, để file luôn khớp với CSDL."""
        tab = self.gradebook_tab
        saved = bool(tab.gradebook.rows) and not tab.is_dirty and not tab.saving
        complete = saved and tab.gradebook.all_complete
        self.excel_button.setEnabled(saved and not self._exporting)
        self.pdf_button.setEnabled(complete and not self._exporting)
        self.excel_button.setToolTip("" if saved else "Cần có sinh viên và đã lưu bảng điểm")
        self.pdf_button.setToolTip(
            "" if complete else "Cần mọi sinh viên đủ điểm và đã lưu bảng điểm"
        )

    def export_excel(self):
        # Chép ra trước, vì bảng điểm có thể bị sửa trong lúc đang xuất
        info, teacher, book = self.info, self.user.full_name, self.gradebook_tab.gradebook.copy()
        self._export(
            "Bang_diem",
            ".xlsx",
            "Excel (*.xlsx)",
            lambda: export_gradebook(info, teacher, book),
        )

    def export_pdf(self):
        teacher = self.user.full_name

        def work() -> bytes:
            history = history_queries.load_history(self.db, self.user.id, self.course_id)
            if not history[0].is_complete:
                raise ExportError("Còn sinh viên chưa đủ điểm, chưa thể xuất báo cáo.")
            return export_report(history, teacher, date.today())

        self._export("Bao_cao", ".pdf", "PDF (*.pdf)", work)

    def _export(self, kind: str, suffix: str, file_filter: str, work: Callable[[], bytes]):
        folder = CoursePage.last_folder or QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        name = export_name(
            kind, self.info.code, self.info.semester, self.info.start_year, suffix
        )
        chosen, _ = QFileDialog.getSaveFileName(
            self, "Chọn nơi lưu file", str(Path(folder) / name), file_filter
        )
        if not chosen:
            return
        path = Path(chosen)
        if path.suffix.lower() != suffix:
            path = path.with_name(path.name + suffix)
        CoursePage.last_folder = str(path.parent)
        button = self.pdf_button if suffix == ".pdf" else self.excel_button
        label = button.text()
        self._exporting = True
        button.setText("Đang xuất…")
        self._update_export_buttons()

        def finish():
            self._exporting = False
            button.setText(label)
            self._update_export_buttons()

        def done(_):
            finish()
            self.notify(f"Đã xuất {path.name}")

        def failed(error):
            finish()
            if not isinstance(error, (ExportError, DatabaseError)):
                raise error
            self.notify_error(str(error))

        run_task(self, lambda: write_file(path, work()), done, failed)

    # ---- Rời khỏi môn

    def leave(self, then: Callable[[], None]) -> None:
        """Gọi `then` khi được phép rời đi; còn thay đổi chưa lưu thì hỏi trước."""
        tab = self.gradebook_tab
        if tab is None:
            then()
            return
        tab.commit_editor()
        if tab.saving or self._asking:
            return  # đang lưu hoặc đang hỏi rồi
        if not tab.is_dirty:
            then()
            return

        self._asking = True
        choice = UnsavedDialog(self.title_label.text(), tab.problem, self).ask()
        self._asking = False
        if choice is Choice.SAVE:
            tab.save(then)
        elif choice is Choice.DISCARD:
            then()
