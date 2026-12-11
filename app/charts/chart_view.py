"""Khung hiển thị một biểu đồ, và cửa sổ phóng to."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QCursor, QFont
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QToolTip,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon, ToolButton

from app.charts.figures import Chart, Terms
from app.shared_ui import theme
from app.shared_ui.form import make_label

FRAME_HEIGHT = 400
_LEFT, _RIGHT = 16, 12  # lề trong của khung
ZOOM_SCREEN_SHARE = 0.94
ZOOM_SCALE = 1.5


class ChartCanvas(FigureCanvasQTAgg):
    """Hình Matplotlib trong Qt: có chú thích khi rê chuột, không chặn cuộn trang."""

    def __init__(self, chart: Chart, terms: Terms, scale: float = 1):
        super().__init__(Figure())
        self.hover = chart.render(self.figure, terms, scale)
        self.setAccessibleName(chart.title)
        self.setMinimumSize(1, 1)
        self.mpl_connect("motion_notify_event", self._show_tooltip)
        self.mpl_connect("figure_leave_event", lambda _: QToolTip.hideText())

    def wheelEvent(self, e):
        # Để sự kiện đi lên trang chứa biểu đồ, nếu không lăn chuột sẽ đứng yên
        e.ignore()

    def _draw_idle(self):
        # Trang có 12 biểu đồ: cái nào chưa cuộn tới thì chưa vẽ. Khi cuộn tới,
        # paintEvent() gọi lại hàm này.
        if not self.visibleRegion().isEmpty():
            super()._draw_idle()

    def _show_tooltip(self, event):
        # Đi ngược: hình vẽ sau nằm trên
        for item in reversed(self.hover):
            inside, details = item.artist.contains(event)
            if not inside:
                continue
            positions = details.get("ind", [0]) if len(item.texts) > 1 else [0]
            # Nhiều sinh viên trùng một điểm thì liệt kê hết
            texts = [item.texts[i] for i in positions[:8] if item.texts[i]]
            if texts:
                QToolTip.showText(QCursor.pos(), "\n".join(texts), self)
                return
        QToolTip.hideText()


def _subtitle(chart: Chart, terms: Terms, size: int) -> QLabel:
    label = make_label(chart.subtitle(terms), size, theme.INK_MUTED)
    if not label.text():
        label.hide()
    return label


class ChartFrame(QFrame):
    """Một ô trong lưới biểu đồ: tiêu đề, nút kính lúp và hình."""

    def __init__(self, chart: Chart, terms: Terms, parent=None):
        super().__init__(parent)
        self.chart, self.terms = chart, terms
        self.setObjectName("chartFrame")
        self.setStyleSheet(
            f"#chartFrame {{ border: 1px solid {theme.LINE}; border-radius: 6px;"
            f" background: {theme.SURFACE}; }}"
        )
        self.setFixedHeight(FRAME_HEIGHT)
        self.row = [self]  # các khung cùng hàng, kể cả khung này

        self.title = make_label(chart.title, theme.SIZE_BODY, theme.INK, QFont.Weight.DemiBold)
        self.title.setWordWrap(True)
        self.subtitle = _subtitle(chart, terms, theme.SIZE_NOTE)
        self.zoom_button = ToolButton(FluentIcon.ZOOM_IN, self)
        self.zoom_button.setToolTip("Phóng to")
        self.zoom_button.setAccessibleName(f"Phóng to {chart.title}")
        self.zoom_button.clicked.connect(self.zoom)
        self.canvas = ChartCanvas(chart, terms)

        words = QVBoxLayout()
        words.setContentsMargins(0, 6, 0, 0)  # dòng đầu của tiêu đề ngang giữa nút kính lúp
        words.setSpacing(2)
        words.addWidget(self.title)
        words.addWidget(self.subtitle)
        words.addStretch()
        self.header = QWidget(self)
        header = QHBoxLayout(self.header)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(12)
        header.addLayout(words, 1)
        header.addWidget(self.zoom_button, 0, Qt.AlignmentFlag.AlignTop)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(_LEFT, 12, _RIGHT, 12)
        layout.setSpacing(8)
        layout.addWidget(self.header)
        layout.addWidget(self.canvas, 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # Tiêu đề của khung bên cạnh có thể dài hai dòng: chừa chỗ bằng nhau để hai hình
        # bắt đầu ở cùng một độ cao.
        width = self.width() - _LEFT - _RIGHT - 2
        needed = max(frame.header.layout().heightForWidth(width) for frame in self.row)
        self.header.setFixedHeight(needed)

    def zoom(self):
        ChartWindow(self.chart, self.terms, self.window()).exec()


class ChartWindow(QDialog):
    """Cửa sổ lớn phủ gần trọn màn hình. Nhấn Esc để đóng."""

    def __init__(self, chart: Chart, terms: Terms, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(chart.title)
        self.setObjectName("chartWindow")
        self.setStyleSheet(f"#chartWindow {{ background: {theme.SURFACE}; }}")
        self.canvas = ChartCanvas(chart, terms, ZOOM_SCALE)

        title = make_label(chart.title, theme.SIZE_TITLE, theme.INK, QFont.Weight.DemiBold)
        title.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 20, 32, 24)
        layout.setSpacing(16)
        words = QVBoxLayout()
        words.setSpacing(4)
        words.addWidget(title)
        self.subtitle = _subtitle(chart, terms, theme.SIZE_SECTION)
        words.addWidget(self.subtitle)
        layout.addLayout(words)
        layout.addWidget(self.canvas, 1)

        area = parent.screen().availableGeometry()
        self.resize(
            round(area.width() * ZOOM_SCREEN_SHARE), round(area.height() * ZOOM_SCREEN_SHARE) - 32
        )
        # Trừ hao thanh tiêu đề của Windows, nằm ngoài kích thước cửa sổ
        self.move(
            area.left() + (area.width() - self.width()) // 2,
            area.top() + (area.height() - self.height() - 32) // 2,
        )

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.WindowDeactivate:
            QToolTip.hideText()
