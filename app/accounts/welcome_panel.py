"""Nửa trái của trang đăng nhập: nền màu chính và hình minh họa."""

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget
from qfluentwidgets import getFont

from app.shared_ui import theme

WHITE = "#FFFFFF"


class GradeSteps(QWidget):
    """Hình nét mảnh: các cột điểm F, D, C, B, A cao dần, mũ tốt nghiệp trên cột A."""

    BASE = QSize(440, 320)  # toạ độ bên dưới tính theo khung này rồi phóng theo chỗ trống

    GROUND = 286
    BAR_WIDTH, BAR_GAP, FIRST_BAR, STEP = 48, 18, 64, 40
    CROSSES = ((36, 70), (104, 34), (72, 158), (176, 92), (206, 24), (262, 62), (138, 128), (418, 150))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(self.BASE * 0.7)
        self.setMaximumHeight(round(self.BASE.height() * 1.25))

    def sizeHint(self) -> QSize:
        return self.BASE

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / self.BASE.width(), self.height() / self.BASE.height())
        painter.translate(
            (self.width() - self.BASE.width() * scale) / 2,
            (self.height() - self.BASE.height() * scale) / 2,
        )
        painter.scale(scale, scale)
        self._draw_ground(painter)
        for position, letter in enumerate("FDCBA"):
            self._draw_bar(painter, position, letter)
        self._draw_cap(painter, self._bar_left(4) + self.BAR_WIDTH / 2, 46)
        painter.setPen(self._pen(1.8, 0.7))
        for x, y in self.CROSSES:
            painter.drawLine(QPointF(x - 4, y - 4), QPointF(x + 4, y + 4))
            painter.drawLine(QPointF(x - 4, y + 4), QPointF(x + 4, y - 4))

    @staticmethod
    def _pen(width: float = 2.2, opacity: float = 1) -> QPen:
        color = QColor(WHITE)
        color.setAlphaF(opacity)
        return QPen(
            color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
        )

    def _bar_left(self, position: int) -> float:
        return self.FIRST_BAR + position * (self.BAR_WIDTH + self.BAR_GAP)

    def _draw_ground(self, painter: QPainter):
        for y, inset, opacity in ((self.GROUND, 20, 0.7), (self.GROUND + 16, 64, 0.4)):
            painter.setPen(self._pen(2, opacity))
            painter.drawLine(QPointF(inset, y), QPointF(self.BASE.width() - inset, y))

    def _draw_bar(self, painter: QPainter, position: int, letter: str):
        left, right = self._bar_left(position), self._bar_left(position) + self.BAR_WIDTH
        top, radius = self.GROUND - (position + 1) * self.STEP, 6
        path = QPainterPath(QPointF(left, self.GROUND))
        path.lineTo(left, top + radius)
        path.quadTo(left, top, left + radius, top)
        path.lineTo(right - radius, top)
        path.quadTo(right, top, right, top + radius)
        path.lineTo(right, self.GROUND)
        painter.fillPath(path, QColor(255, 255, 255, 26))
        painter.setPen(self._pen())
        painter.drawPath(path)
        painter.setFont(getFont(16, QFont.Weight.DemiBold))
        painter.drawText(
            QRectF(left, self.GROUND - 36, self.BAR_WIDTH, 32), Qt.AlignmentFlag.AlignCenter, letter
        )

    def _draw_cap(self, painter: QPainter, x: float, y: float):
        """Mũ tốt nghiệp, tâm mặt mũ ở (x, y)."""
        painter.setPen(self._pen())
        # Nền đặc để mặt mũ che phần thân mũ phía sau
        painter.setBrush(QColor(theme.ACCENT))
        body = QPainterPath(QPointF(x - 27, y + 8))
        body.lineTo(x - 27, y + 27)
        body.quadTo(x, y + 43, x + 27, y + 27)
        body.lineTo(x + 27, y + 8)
        painter.drawPath(body)
        painter.drawPolygon(
            QPolygonF(
                [QPointF(x, y - 21), QPointF(x + 50, y), QPointF(x, y + 21), QPointF(x - 50, y)]
            )
        )
        tassel = QPainterPath(QPointF(x, y))
        tassel.lineTo(x + 38, y + 6)
        tassel.lineTo(x + 38, y + 30)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(tassel)
        painter.setBrush(QColor(WHITE))
        painter.drawEllipse(QPointF(x + 38, y + 33), 2.5, 2.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)


class WelcomePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.addStretch(1)
        layout.addWidget(GradeSteps(self), 6)
        layout.addStretch(1)

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(theme.ACCENT))
