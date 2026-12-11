"""Tab 2: phân tích số liệu chi tiết của một môn."""

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from app.analysis.report import Section, Stats, Table, Text, build_report
from app.analysis.saved_course import SavedCourse
from app.shared_ui import theme
from app.analysis.saved_data_tab import SavedDataTab
from app.shared_ui.form import make_label
from app.shared_ui.grid import CENTER, LEFT, Column, FitGrid, Grid
from app.analysis.stat_strip import StatStrip

LONG_TABLE_HEIGHT = 340


class AnalysisTab(SavedDataTab):
    def build(self, layout: QVBoxLayout, history: list[SavedCourse]) -> None:
        report = build_report(history)
        right = _section(report.letters)
        right.addSpacing(18)
        right.addLayout(_section(report.pass_rate))

        layout.addLayout(_section(report.summary))
        layout.addLayout(_side_by_side(_section(report.distribution), right))
        layout.addLayout(_section(report.concentration))
        layout.addLayout(_section(report.components))
        layout.addLayout(_side_by_side(_section(report.top), _section(report.bottom)))
        for section in (report.ranking, report.outliers, report.gaps, report.comparison):
            layout.addLayout(_section(section))


def _section(section: Section) -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setSpacing(10)
    layout.addWidget(
        make_label(section.title, theme.SIZE_SECTION, theme.INK, QFont.Weight.DemiBold)
    )
    for block in section.blocks:
        layout.addWidget(_widget(block))
    return layout


def _side_by_side(*columns: QVBoxLayout) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(28)
    for column in columns:
        column.addStretch()
        row.addLayout(column, 1)
    return row


def _widget(block: Table | Stats | Text) -> QWidget:
    if isinstance(block, Stats):
        return StatStrip(block.items, theme.SIZE_TITLE if block.is_large else theme.SIZE_SECTION)
    if isinstance(block, Table):
        return _table(block)
    label = make_label(block.text, theme.SIZE_BODY, theme.INK_MUTED)
    label.setWordWrap(True)
    return label


def _table(table: Table) -> Grid:
    columns = [
        Column(c.title, c.width, LEFT if c.left else CENTER, c.stretch, c.letter)
        for c in table.columns
    ]
    if not table.is_long:
        inks = {cell: theme.GOOD if t > 0 else theme.BAD for cell, t in table.trends.items()}
        return FitGrid(columns, table.rows, inks)
    # Bảng cả lớp có thể rất dài nên cuộn riêng
    grid = Grid()
    grid.horizontalHeader().setFixedHeight(34)
    grid.set_content(columns, table.rows)
    row_height = grid.verticalHeader().defaultSectionSize()
    grid.setFixedHeight(min(LONG_TABLE_HEIGHT, 37 + row_height * len(table.rows)))
    return grid
