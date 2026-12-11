"""Xuất báo cáo phân tích và toàn bộ biểu đồ của một môn ra PDF.

Số liệu lấy từ build_report() và biểu đồ vẽ bằng đúng các hàm của tab 3, nên báo cáo luôn
khớp với những gì thấy trên ứng dụng.
"""

import io
from datetime import date

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import QBuffer, QIODevice, QRectF
from PyQt6.QtGui import QImage, QPdfWriter

from app.analysis.report import build_report
from app.charts.figures import COMPARISONS, STATISTICS, Chart, Terms, build_terms
from app.courses.rules import format_year
from app.analysis.saved_course import SavedCourse
from app.export.pdf_layout import (
    BOLD,
    LEFT,
    PAGE_WIDTH,
    RADIUS,
    SIZE_BODY,
    SIZE_NOTE,
    SIZE_SECTION,
    TOP,
    WIDTH,
    Flow,
    Frame,
    Page,
    Picture,
    Words,
    add_footers,
    text_height,
    write_pages,
)
from app.shared_ui import theme

_WHITE = "#FFFFFF"
_TITLE = "Báo cáo phân tích kết quả học tập"

_CHARTS_PER_PAGE = 2
_CHART_DPI = 200
_CARD_HEIGHT, _CARD_GAP, _CARD_PADDING = 352, 14, 10
_CARD_TITLE, _CARD_SUBTITLE = 18, 13


def export_report(history: list[SavedCourse], teacher: str, today: date) -> bytes:
    """`history`: môn đang mở (mọi sinh viên đã đủ điểm), rồi các kỳ trước có cùng mã môn."""
    course = history[0]
    pages = lay_out(history, teacher, today)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setTitle(f"Báo cáo phân tích {course.code} {course.name}, {course.term}")
    write_pages(writer, pages)
    return bytes(buffer.data())


def lay_out(history: list[SavedCourse], teacher: str, today: date) -> list[Page]:
    course, report = history[0], build_report(history)
    flow = Flow()
    _cover(flow, course, teacher, today)
    flow.section(report.summary)
    flow.side_by_side([report.distribution], [report.letters, report.pass_rate])
    flow.section(report.concentration)
    for section in (
        report.components, report.top, report.bottom, report.outliers, report.gaps,
        report.comparison, report.ranking,
    ):
        flow.section(section)
    _charts(flow, build_terms(history))
    add_footers(flow.pages, f"{course.code} {course.name}, {course.term}")
    return flow.pages


def _cover(flow: Flow, course: SavedCourse, teacher: str, today: date) -> None:
    """Dải màu đầu trang với tên báo cáo và tên môn, bên dưới là thông tin chung."""
    subtitle = (
        f"{course.code} {course.name}, học kỳ {course.semester},"
        f" năm học {format_year(course.start_year)}"
    )
    title_height = text_height(_TITLE, WIDTH, 22, BOLD)
    subtitle_height = text_height(subtitle, WIDTH, 12)
    band = 28 + title_height + 2 + subtitle_height + 22
    flow.page.extend(
        (
            Frame(QRectF(0, 0, PAGE_WIDTH + 1, band), theme.ACCENT),
            Words(QRectF(LEFT, 28, WIDTH, title_height), _TITLE, 22, _WHITE, BOLD),
            Words(QRectF(LEFT, 30 + title_height, WIDTH, subtitle_height), subtitle, 12, _WHITE),
        )
    )
    weights = ", ".join(f"{c.label} {course.weights[c.key]}%" for c in course.active)
    flow.y = band + 16
    for row in (
        (("Giảng viên", teacher), ("Số tín chỉ", str(course.credits))),
        (("Trọng số", weights), ("Ngày xuất", f"{today:%d/%m/%Y}")),
    ):
        x, height = LEFT, 0
        for (label, value), label_width, width in zip(row, (60, 56), (345, WIDTH - 345)):
            value_width = width - label_width - 6
            value_height = text_height(value, value_width, SIZE_BODY)
            flow.page.append(
                Words(QRectF(x, flow.y, label_width, value_height), label, color=theme.INK_MUTED)
            )
            rect = QRectF(x + label_width, flow.y, value_width, value_height)
            flow.page.append(Words(rect, value))
            x, height = x + width, max(height, value_height)
        flow.y += height + 4


def _charts(flow: Flow, terms: Terms) -> None:
    for title, charts in (
        ("Biểu đồ thống kê kết quả học tập", STATISTICS),
        ("Biểu đồ phân tích và so sánh qua các kỳ", COMPARISONS),
    ):
        for position, chart in enumerate(charts):
            if position % _CHARTS_PER_PAGE == 0:
                flow.new_page()
            if position == 0:
                height = text_height(title, WIDTH, SIZE_SECTION, BOLD)
                flow.page.append(
                    Words(QRectF(LEFT, TOP, WIDTH, height), title, SIZE_SECTION, weight=BOLD)
                )
                flow.y += height + 8
            _chart_card(flow, chart, terms)


def _chart_card(flow: Flow, chart: Chart, terms: Terms) -> None:
    card = QRectF(LEFT, flow.y, WIDTH, _CARD_HEIGHT)
    inside = card.adjusted(_CARD_PADDING, _CARD_PADDING, -_CARD_PADDING, -_CARD_PADDING)
    title = QRectF(inside.x(), inside.y(), inside.width(), _CARD_TITLE)
    flow.page.extend(
        (
            Frame(card, theme.SURFACE, theme.LINE, RADIUS),
            Words(title, chart.title, 10.5, weight=BOLD),
        )
    )
    picture = inside.adjusted(0, _CARD_TITLE, 0, 0)
    if subtitle := chart.subtitle(terms):
        rect = QRectF(inside.x(), title.bottom() - 2, inside.width(), _CARD_SUBTITLE)
        flow.page.append(Words(rect, subtitle, SIZE_NOTE, theme.INK_MUTED))
        picture.setTop(picture.top() + _CARD_SUBTITLE)
    image = _chart_image(chart, terms, picture.width(), picture.height())
    flow.page.append(Picture(picture, image))
    flow.y += _CARD_HEIGHT + _CARD_GAP


def _chart_image(chart: Chart, terms: Terms, width: float, height: float) -> QImage:
    figure = Figure(figsize=(width / 72, height / 72), dpi=_CHART_DPI)
    FigureCanvasAgg(figure)
    chart.render(figure, terms)
    content = io.BytesIO()
    figure.savefig(content, format="png")
    return QImage.fromData(content.getvalue()).convertToFormat(QImage.Format.Format_RGB888)
