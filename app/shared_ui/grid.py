"""Bảng chỉ đọc kẻ ô, dùng cho xem trước file và các bảng số liệu."""

from typing import NamedTuple

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, QRect, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView
from qfluentwidgets import TableItemDelegate, TableView, getFont, setCustomStyleSheet

from app.shared_ui import theme

LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
CENTER = Qt.AlignmentFlag.AlignCenter
Role = Qt.ItemDataRole


class Column(NamedTuple):
    title: str
    width: int  # cột giãn: đây là chiều rộng nhỏ nhất
    align: Qt.AlignmentFlag = CENTER
    stretch: bool = False
    letter: bool = False  # cột điểm chữ: chữ có màu
    status: bool = False  # cột kết quả: ở dòng không đạt thì chữ đỏ đậm


def draw_letter(painter: QPainter, rect: QRect, letter: str) -> None:
    """Điểm chữ có màu, ở giữa `rect`."""
    painter.setPen(QColor(theme.GRADE_TEXT[letter]))
    painter.setFont(getFont(16, QFont.Weight.Bold))
    painter.drawText(rect, CENTER, letter)


def keep_scroll_bar_below_header(table: TableView) -> None:
    """Thanh cuộn của Fluent phủ cả hàng tiêu đề; đẩy xuống dưới hàng đó."""
    bar, top = table.scrollDelagate.vScrollBar, table.horizontalHeader().height() + 1
    bar.setGeometry(bar.x(), top, bar.width(), table.height() - top - 1)


class GridModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.columns: list[Column] = []
        self.rows: list[list[str]] = []
        self.colors: dict[tuple[int, int], str] = {}
        self.tooltips: dict[tuple[int, int], str] = {}
        self.inks: dict[tuple[int, int], str] = {}
        self.failed: set[int] = set()

    def set_content(
        self,
        columns: list[Column],
        rows: list[list[str]],
        colors: dict[tuple[int, int], str] | None = None,
        tooltips: dict[tuple[int, int], str] | None = None,
        inks: dict[tuple[int, int], str] | None = None,
        failed: set[int] | None = None,
    ):
        """`colors` (màu nền), `tooltips` và `inks` (màu chữ) theo vị trí (dòng, cột).

        `failed`: các dòng của sinh viên không đạt.
        """
        self.beginResetModel()
        self.columns, self.rows = columns, rows
        self.colors, self.tooltips, self.inks = colors or {}, tooltips or {}, inks or {}
        self.failed = failed or set()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Role.DisplayRole):
        if orientation != Qt.Orientation.Horizontal or section >= len(self.columns):
            return None
        if role == Role.DisplayRole:
            return self.columns[section].title
        if role == Role.TextAlignmentRole:
            return self.columns[section].align
        return None

    def data(self, index, role=Role.DisplayRole):
        if not index.isValid():
            return None
        position = (index.row(), index.column())
        if role == Role.DisplayRole:
            return self.rows[index.row()][index.column()]
        if role == Role.TextAlignmentRole:
            return self.columns[index.column()].align
        if role == Role.BackgroundRole:
            color = self.colors.get(position)
            return QColor(color) if color else None
        if role == Role.ForegroundRole:
            return QColor(self.inks.get(position, theme.INK))
        if role == Role.ToolTipRole:
            return self.tooltips.get(position) or self.rows[index.row()][index.column()] or None
        return None


class GridDelegate(TableItemDelegate):
    def paint(self, painter: QPainter, option, index):
        rect = QRect(option.rect)
        column = index.model().columns[index.column()]
        failed = index.row() in index.model().failed
        color = index.data(Role.BackgroundRole)
        painter.save()
        if color is not None:
            painter.fillRect(rect, color)
        elif self.parent().selectionModel().isRowSelected(index.row(), QModelIndex()):
            painter.fillRect(rect, QColor(theme.SELECTED))
        elif failed:
            painter.fillRect(rect, QColor(theme.FAILED_ROW))
        painter.setPen(QColor(theme.LINE))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.drawLine(rect.topRight(), rect.bottomRight())

        text = index.data(Role.DisplayRole)
        if text and column.letter:
            draw_letter(painter, rect, text)
        else:
            if failed and column.status:
                painter.setFont(getFont(13, QFont.Weight.DemiBold))
                painter.setPen(QColor(theme.DANGER))
            else:
                painter.setFont(getFont(13))
                painter.setPen(index.data(Role.ForegroundRole))
            area = rect.adjusted(8, 0, -8, 0)
            text = painter.fontMetrics().elidedText(
                text, Qt.TextElideMode.ElideRight, area.width()
            )
            painter.drawText(area, Qt.AlignmentFlag(index.data(Role.TextAlignmentRole)), text)
        painter.restore()


class Grid(TableView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.content = GridModel(self)
        self.setItemDelegate(GridDelegate(self))
        self.setModel(self.content)
        self.setBorderVisible(True)
        # Đặt chung một lệnh: gọi riêng header.setStyleSheet() làm Qt bị sập
        qss = (
            "QTableView { border-radius: 6px; }"
            "QHeaderView::section { padding-left: 8px; padding-right: 8px; }"
            "QHeaderView::section:horizontal {"
            f" background-color: {theme.CHROME}; color: {theme.INK}; font-weight: 600; }}"
        )
        setCustomStyleSheet(self, qss, qss)
        self.setAlternatingRowColors(False)
        self.setWordWrap(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(32)
        header = self.horizontalHeader()
        header.setSectionsClickable(False)
        header.setMinimumSectionSize(32)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)

    def set_content(self, columns, rows, colors=None, tooltips=None, inks=None, failed=None):
        self.content.set_content(columns, rows, colors, tooltips, inks, failed)
        self._fit_columns()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_columns()
        keep_scroll_bar_below_header(self)

    def _fit_columns(self):
        """Cột giãn chiếm phần còn lại; không đủ chỗ thì bảng cuộn ngang."""
        columns = self.content.columns
        spare = max(0, self.viewport().width() - sum(c.width for c in columns))
        spare //= max(1, sum(c.stretch for c in columns))
        for position, column in enumerate(columns):
            self.setColumnWidth(position, column.width + (spare if column.stretch else 0))


class FitGrid(Grid):
    """Bảng cao đúng bằng nội dung, không cuộn riêng và không chọn dòng."""

    def __init__(self, columns: list[Column], rows: list[list[str]], inks=None, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.horizontalHeader().setFixedHeight(34)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.set_content(columns, rows, inks=inks)
        row_height = self.verticalHeader().defaultSectionSize()
        self.setFixedHeight(34 + row_height * len(rows) + 3)
