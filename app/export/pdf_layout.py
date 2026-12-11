"""Dàn trang cho báo cáo PDF.

Nội dung được xếp thành các trang, mỗi trang là danh sách hình cần vẽ. Mọi kích thước tính
bằng point (1/72 inch), gốc ở góc trên bên trái tờ A4.
"""

from dataclasses import dataclass

from PyQt6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from app.analysis.report import Section, Stats, Table, Text
from app.shared_ui import theme

PAGE_WIDTH, PAGE_HEIGHT = 595, 842
LEFT, WIDTH = 51, 493
TOP, BOTTOM = 45, 788  # phần nội dung; dưới BOTTOM là chân trang
FOOTER_TOP = 800
RADIUS = 4

SIZE_SECTION = 13
SIZE_BODY = 9.5
SIZE_NOTE = 8.5
SIZE_LETTER = 11

_SECTION_GAP = 18
_MIN_GAP = 10  # khoảng cách ít nhất giữa hai mục xếp chồng trong một cột
_TITLE_GAP = 7  # từ tên mục tới nội dung của mục
_BLOCK_GAP = 6
_CELL_X, _CELL_Y = 6, 2.8
_COLUMN_GAP, _MIN_STRETCH = 20, 64
_STRIP_X, _STRIP_Y = 12, 8
_MIN_ROWS = 3  # bảng bị chia thì mỗi trang có ít nhất chừng này dòng

_FONT = "Segoe UI"
# Mỗi point chia nhỏ chừng này phần. Phông chữ chỉ nhận cỡ nguyên nên cần chia nhỏ để có 9,5pt.
_UNIT = 20

NORMAL, BOLD = QFont.Weight.Normal, QFont.Weight.DemiBold
_Align = Qt.AlignmentFlag
TOP_LEFT = _Align.AlignLeft | _Align.AlignTop
MIDDLE_LEFT = _Align.AlignLeft | _Align.AlignVCenter
MIDDLE_RIGHT = _Align.AlignRight | _Align.AlignVCenter
CENTER = _Align.AlignCenter


# ---- Đo chữ


def _font(size: float, weight: QFont.Weight) -> QFont:
    font = QFont(_FONT)
    font.setPixelSize(round(size * _UNIT))
    font.setWeight(weight)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return font


def text_width(text: str, size: float, weight=NORMAL) -> float:
    return QFontMetricsF(_font(size, weight)).horizontalAdvance(text) / _UNIT


def text_height(text: str, width: float, size: float, weight=NORMAL) -> float:
    """Chiều cao khi chữ tự xuống dòng trong `width`."""
    area = QRectF(0, 0, (width - 0.5) * _UNIT, 1e7)
    metrics = QFontMetricsF(_font(size, weight))
    wrap = Qt.TextFlag.TextWordWrap.value
    return max(metrics.boundingRect(area, wrap, text).height(), metrics.height()) / _UNIT


# ---- Các hình trên trang


def _scaled(rect: QRectF) -> QRectF:
    return QRectF(
        rect.x() * _UNIT, rect.y() * _UNIT, rect.width() * _UNIT, rect.height() * _UNIT
    )


@dataclass
class Words:
    rect: QRectF
    text: str
    size: float = SIZE_BODY
    color: str = theme.INK
    weight: QFont.Weight = NORMAL
    align: Qt.AlignmentFlag = TOP_LEFT

    def paint(self, painter: QPainter) -> None:
        painter.setFont(_font(self.size, self.weight))
        painter.setPen(QColor(self.color))
        flags = self.align.value | Qt.TextFlag.TextWordWrap.value | Qt.TextFlag.TextDontClip.value
        painter.drawText(_scaled(self.rect), flags, self.text)


@dataclass
class Frame:
    rect: QRectF
    fill: str | None = None
    border: str | None = None
    radius: float = 0

    def paint(self, painter: QPainter) -> None:
        pen = QPen(QColor(self.border), 0.7 * _UNIT) if self.border else Qt.PenStyle.NoPen
        painter.setPen(pen)
        painter.setBrush(QColor(self.fill) if self.fill else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(_scaled(self.rect), self.radius * _UNIT, self.radius * _UNIT)


@dataclass
class Line:
    x1: float
    y1: float
    x2: float
    y2: float

    def paint(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor(theme.LINE), 0.7 * _UNIT))
        painter.drawLine(
            QPointF(self.x1 * _UNIT, self.y1 * _UNIT), QPointF(self.x2 * _UNIT, self.y2 * _UNIT)
        )


@dataclass
class Picture:
    rect: QRectF
    image: QImage

    def paint(self, painter: QPainter) -> None:
        painter.drawImage(_scaled(self.rect), self.image)


Page = list[Words | Frame | Line | Picture]


# ---- Các khối nội dung: biết trước chiều cao, rồi mới đặt lên trang


class _TextBlock:
    def __init__(self, block: Text, width: float):
        self.text, self.width = block.text, width
        self.height = text_height(block.text, width, SIZE_BODY)

    def place(self, page: Page, x: float, y: float) -> None:
        rect = QRectF(x, y, self.width, self.height)
        page.append(Words(rect, self.text, color=theme.INK_MUTED))


class _StatsBlock:
    """Dải chỉ số trong khung, giống tab Phân tích."""

    def __init__(self, block: Stats, width: float):
        self.items, self.width, self.is_large = block.items, width, block.is_large
        self.value_size = 15 if block.is_large else 11.5
        self.label_height = text_height("Ấg", width, SIZE_NOTE)
        self.value_height = text_height("Ấg", width, self.value_size, BOLD)
        self.height = 2 * _STRIP_Y + self.label_height + self.value_height

    def place(self, page: Page, x: float, y: float) -> None:
        page.append(
            Frame(QRectF(x, y, self.width, self.height), theme.READ_ONLY, theme.LINE, RADIUS)
        )
        needed = [
            max(text_width(label, SIZE_NOTE), text_width(value, self.value_size, BOLD)) + 1
            for label, value in self.items
        ]
        inside = self.width - 2 * _STRIP_X
        if self.is_large and max(needed) < inside / len(needed) - _STRIP_X:
            needed = [inside / len(needed) - _STRIP_X] * len(needed)  # các cột rộng bằng nhau
        spare = (inside - sum(needed)) / len(needed)
        if not self.is_large:  # nhãn dài ngắn khác nhau: giãn đều tới sát mép phải
            spare = (inside - sum(needed)) / (len(needed) - 1)
        left, top = x + _STRIP_X, y + _STRIP_Y
        for position, ((label, value), width) in enumerate(zip(self.items, needed)):
            if position:
                line = left - spare / 2
                page.append(Line(line, y + _STRIP_Y, line, y + self.height - _STRIP_Y))
            page.append(
                Words(
                    QRectF(left, top, width, self.label_height), label, SIZE_NOTE, theme.INK_MUTED
                )
            )
            rect = QRectF(left, top + self.label_height, width, self.value_height)
            page.append(Words(rect, value, self.value_size, weight=BOLD))
            left += width + spare


def _column_widths(table: Table, width: float) -> list[float]:
    """Cột thường rộng vừa nội dung, cột giãn chiếm phần còn lại."""
    widths = [
        max(
            text_width(column.title, SIZE_BODY, BOLD),
            max((text_width(row[i], SIZE_BODY) for row in table.rows), default=0),
        )
        + 2 * _CELL_X
        + _COLUMN_GAP
        for i, column in enumerate(table.columns)
    ]
    fixed = sum(w for w, c in zip(widths, table.columns) if not c.stretch)
    stretched = sum(c.stretch for c in table.columns)
    if not stretched or (width - fixed) / stretched < _MIN_STRETCH:
        total = sum(c.width for c in table.columns)
        return [c.width / total * width for c in table.columns]
    return [
        (width - fixed) / stretched if c.stretch else w for w, c in zip(widths, table.columns)
    ]


class _TableBlock:
    def __init__(self, table: Table, width: float):
        self.table, self.width = table, width
        self.widths = _column_widths(table, width)
        titles = [c.title for c in table.columns]
        self.header = self._row_height(titles, BOLD) + 2
        self.rows = [self._row_height(row, NORMAL) for row in table.rows]
        self.height = self.header + sum(self.rows)

    def _row_height(self, texts: list[str], weight: QFont.Weight) -> float:
        lines = [
            text_height(text, width - 2 * _CELL_X, SIZE_BODY, weight)
            for text, width in zip(texts, self.widths)
        ]
        return max(lines) + 2 * _CELL_Y

    def place(self, page: Page, x: float, y: float) -> None:
        self.place_rows(page, x, y, 0, len(self.rows))

    def place_rows(self, page: Page, x: float, y: float, first: int, last: int) -> float:
        """Đặt hàng tiêu đề và các dòng [first, last). Trả về chiều cao đã dùng."""
        page.append(Frame(QRectF(x, y, self.width, self.header), theme.CHROME))
        self._place_cells(page, x, y, self.header, [c.title for c in self.table.columns], None)
        bottom = y + self.header
        for row in range(first, last):
            page.append(Line(x, bottom, x + self.width, bottom))
            self._place_cells(page, x, bottom, self.rows[row], self.table.rows[row], row)
            bottom += self.rows[row]
        page.append(Frame(QRectF(x, y, self.width, bottom - y), border=theme.LINE))
        return bottom - y

    def _place_cells(self, page, x, y, height, texts, row: int | None) -> None:
        """`row` là None với hàng tiêu đề."""
        for position, (column, width, text) in enumerate(
            zip(self.table.columns, self.widths, texts)
        ):
            size, color = SIZE_BODY, theme.INK
            weight = BOLD if row is None else NORMAL
            if row is not None and column.letter and text in theme.GRADE_TEXT:
                size, color, weight = SIZE_LETTER, theme.GRADE_TEXT[text], BOLD
            elif trend := self.table.trends.get((row, position)):
                color = theme.GOOD if trend > 0 else theme.BAD
            if text:
                rect = QRectF(x + _CELL_X, y, width - 2 * _CELL_X, height)
                align = MIDDLE_LEFT if column.left else CENTER
                page.append(Words(rect, text, size, color, weight, align))
            x += width

    def rows_that_fit(self, first: int, room: float) -> int:
        """Các dòng [first, kết quả) nằm vừa trong `room`, kể cả hàng tiêu đề."""
        used, last = self.header, first
        while last < len(self.rows) and used + self.rows[last] <= room:
            used += self.rows[last]
            last += 1
        return max(last, first + 1)


_BLOCKS = {Table: _TableBlock, Stats: _StatsBlock, Text: _TextBlock}


class _SectionBlock:
    def __init__(self, section: Section, width: float):
        self.title, self.width = section.title, width
        self.title_height = text_height(section.title, width, SIZE_SECTION, BOLD) + _TITLE_GAP
        self.blocks = [_BLOCKS[type(b)](b, width) for b in section.blocks]
        gaps = _BLOCK_GAP * (len(self.blocks) - 1)
        self.height = self.title_height + sum(b.height for b in self.blocks) + gaps

    def place_title(self, page: Page, x: float, y: float) -> None:
        rect = QRectF(x, y, self.width, self.title_height - _TITLE_GAP)
        page.append(Words(rect, self.title, SIZE_SECTION, weight=BOLD))

    def place(self, page: Page, x: float, y: float) -> None:
        self.place_title(page, x, y)
        y += self.title_height
        for block in self.blocks:
            block.place(page, x, y)
            y += block.height + _BLOCK_GAP


# ---- Xếp các khối vào trang


class Flow:
    """Xếp nội dung từ trên xuống, hết chỗ thì sang trang."""

    def __init__(self):
        self.pages: list[Page] = [[]]
        self.y = TOP

    @property
    def page(self) -> Page:
        return self.pages[-1]

    def new_page(self) -> None:
        self.pages.append([])
        self.y = TOP

    def _reserve(self, height: float) -> None:
        """Chừa khoảng cách với mục trước, hoặc sang trang nếu không đủ `height`."""
        if self.y == TOP:
            return
        self.y += _SECTION_GAP
        if self.y + height > BOTTOM:
            self.new_page()

    def section(self, section: Section) -> None:
        """Mục vừa một trang thì không bị cắt đôi, trừ bảng cả lớp và bảng dài hơn một trang."""
        block = _SectionBlock(section, WIDTH)
        is_long = any(isinstance(b, Table) and b.is_long for b in section.blocks)
        fits_here = self.y + _SECTION_GAP + block.height <= BOTTOM
        if fits_here or (block.height <= BOTTOM - TOP and not is_long):
            self._reserve(block.height)
            block.place(self.page, LEFT, self.y)
            self.y += block.height
            return
        table = block.blocks[0]
        self._reserve(block.title_height + table.header + sum(table.rows[:_MIN_ROWS]))
        block.place_title(self.page, LEFT, self.y)
        self.y += block.title_height
        for part in block.blocks:
            if isinstance(part, _TableBlock):
                self._long_table(part)
            else:
                self._reserve(part.height)
                part.place(self.page, LEFT, self.y)
                self.y += part.height

    def _long_table(self, table: _TableBlock) -> None:
        first = 0
        while first < len(table.rows):
            if first:
                self.new_page()
            last = table.rows_that_fit(first, BOTTOM - self.y)
            if last < len(table.rows):
                last = max(min(last, len(table.rows) - _MIN_ROWS), first + 1)
            self.y += table.place_rows(self.page, LEFT, self.y, first, last)
            first = last

    def side_by_side(self, left: list[Section], right: list[Section], gap: float = 22) -> None:
        width = (WIDTH - gap) / 2
        columns = [[_SectionBlock(s, width) for s in side] for side in (left, right)]
        full = max(
            sum(b.height for b in column) + _MIN_GAP * (len(column) - 1) for column in columns
        )
        self._reserve(full)
        for column, x in zip(columns, (LEFT, LEFT + width + gap)):
            # Giãn khoảng cách giữa các mục để hai bên thẳng đáy
            spare = full - sum(b.height for b in column)
            between = min(spare / max(len(column) - 1, 1), 2 * _SECTION_GAP)
            y = self.y
            for block in column:
                block.place(self.page, x, y)
                y += block.height + between
        self.y += full


def add_footers(pages: list[Page], text: str) -> None:
    for number, page in enumerate(pages, 1):
        page.append(Line(LEFT, FOOTER_TOP, LEFT + WIDTH, FOOTER_TOP))
        rect = QRectF(LEFT, FOOTER_TOP + 3, WIDTH, 16)
        for label, align in ((text, MIDDLE_LEFT), (f"Trang {number}/{len(pages)}", MIDDLE_RIGHT)):
            page.append(Words(rect, label, 8, theme.INK_MUTED, align=align))


def write_pages(writer: QPdfWriter, pages: list[Page]) -> None:
    writer.setResolution(72 * _UNIT)
    writer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF()
        )
    )
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Không nén kiểu ảnh chụp, kẻo chữ trong biểu đồ bị nhòe
    painter.setRenderHint(QPainter.RenderHint.LosslessImageRendering)
    for number, page in enumerate(pages):
        if number:
            writer.newPage()
        for item in page:
            item.paint(painter)
    painter.end()
