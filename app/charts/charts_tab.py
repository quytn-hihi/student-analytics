"""Tab 3: biểu đồ trực quan, xếp lưới 2 cột trong một trang cuộn dọc."""

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QGridLayout, QVBoxLayout

from app.charts.figures import COMPARISONS, STATISTICS, build_terms
from app.analysis.saved_course import SavedCourse
from app.shared_ui import theme
from app.analysis.saved_data_tab import SavedDataTab
from app.charts.chart_view import ChartFrame
from app.shared_ui.form import make_label

COLUMNS = 2


class ChartsTab(SavedDataTab):
    def build(self, layout: QVBoxLayout, history: list[SavedCourse]) -> None:
        terms = build_terms(history)
        for title, charts in (
            ("Thống kê kết quả học tập", STATISTICS),
            ("Phân tích và so sánh qua các kỳ", COMPARISONS),
        ):
            section = QVBoxLayout()
            section.setSpacing(12)
            section.addWidget(
                make_label(title, theme.SIZE_SECTION, theme.INK, QFont.Weight.DemiBold)
            )
            grid = QGridLayout()
            grid.setSpacing(16)
            for column in range(COLUMNS):
                grid.setColumnStretch(column, 1)
            frames = [ChartFrame(chart, terms) for chart in charts]
            for position, frame in enumerate(frames):
                row, column = divmod(position, COLUMNS)
                frame.row = frames[row * COLUMNS : (row + 1) * COLUMNS]
                grid.addWidget(frame, row, column)
            section.addLayout(grid)
            layout.addLayout(section)
