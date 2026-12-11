"""Tab biểu đồ trên giao diện."""

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QApplication

from app.charts.charts_tab import ChartsTab
from app.charts.chart_view import ChartFrame, ChartWindow
from tests.helpers import destroy, wait_until
from tests.test_analysis_tab import history  # noqa: F401
from tests.test_charts import history as make_history
from tests.test_course_page import store, window  # noqa: F401


@pytest.fixture
def charts(qt_app):
    tab = ChartsTab()
    tab.resize(930, 560)
    tab.show()
    tab.show_history(make_history(3))
    wait_until(qt_app, lambda: tab.scroll.verticalScrollBar().maximum() > 1500)
    yield tab
    destroy(qt_app, tab)


def frames(tab):
    return tab.scroll.widget().findChildren(ChartFrame)


def test_two_column_grid(qt_app, charts):
    found = frames(charts)
    assert len(found) == 12
    for left, right in zip(found[::2], found[1::2]):
        assert left.y() == right.y() and left.x() < right.x()
        assert abs(left.width() - right.width()) <= 1


@pytest.mark.parametrize("width", [850, 930, 1100, 1400])
def test_charts_in_a_row_start_at_the_same_height(qt_app, charts, width):
    """Kể cả khi tiêu đề một bên dài hai dòng."""
    charts.resize(width, 560)
    for _ in range(3):
        qt_app.processEvents()
    for left, right in zip(frames(charts)[::2], frames(charts)[1::2]):
        assert left.canvas.y() == right.canvas.y() and left.title.y() == right.title.y()


@pytest.mark.parametrize("terms, shown", [(1, 8), (2, 0)])
def test_notice_is_a_subtitle_under_the_title(qt_app, charts, terms, shown):
    charts.show_history(make_history(terms))
    for _ in range(3):
        qt_app.processEvents()
    visible = [f for f in frames(charts) if f.subtitle.isVisible()]
    assert len(visible) == shown
    for frame in visible:
        assert frame.subtitle.text() == "Cần ít nhất 2 kỳ để thấy xu hướng"
        assert frame.subtitle.x() == frame.title.x()
        bottom = frame.subtitle.mapTo(frame, frame.subtitle.rect().bottomLeft()).y()
        title = frame.title.mapTo(frame, frame.title.rect().bottomLeft()).y()
        assert title < bottom < frame.canvas.y()


def test_chart_leaves_the_wheel_to_the_page(charts):
    # Sự kiện giả lập không được Qt truyền lên widget cha như chuột thật, nên chỉ kiểm tra
    # rằng biểu đồ không giữ sự kiện lại.
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    frames(charts)[0].canvas.wheelEvent(event)
    assert not event.isAccepted()


def test_charts_out_of_view_are_not_drawn_yet(qt_app, charts):
    """Vẽ cả 12 hình cùng lúc làm giao diện khựng lại."""
    first, last = frames(charts)[0].canvas, frames(charts)[-1].canvas
    wait_until(qt_app, lambda: hasattr(first, "renderer"))
    qt_app.processEvents()
    assert not hasattr(last, "renderer")
    charts.scroll.verticalScrollBar().setValue(10_000)
    wait_until(qt_app, lambda: hasattr(last, "renderer"))


def test_zoom_window_covers_most_of_the_screen(qt_app, charts):
    seen = []

    def check():
        dialog = next(
            (w for w in QApplication.topLevelWidgets() if isinstance(w, ChartWindow)), None
        )
        if dialog is None or not dialog.isVisible():
            QTimer.singleShot(20, check)
            return
        area = dialog.screen().availableGeometry()
        seen.append((dialog.windowTitle(), dialog.width() / area.width()))
        dialog.close()

    QTimer.singleShot(0, check)
    frame = frames(charts)[3]
    frame.zoom_button.click()
    assert seen[0][0] == frame.chart.title
    assert seen[0][1] > 0.9


def test_tooltip_names_the_student(qt_app, charts, monkeypatch):
    from matplotlib.backend_bases import MouseEvent
    from PyQt6.QtWidgets import QToolTip

    shown = []
    monkeypatch.setattr(QToolTip, "showText", lambda pos, text, widget: shown.append(text))
    canvas = next(f for f in frames(charts) if "tương quan" in f.chart.title).canvas
    canvas.draw()
    axes = canvas.figure.axes[0]
    x, y = axes.transData.transform((9, 9))
    canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", canvas, x, y))
    assert shown == ["SV 0 (23NS000): giữa kỳ 9,0, cuối kỳ 9,0"]


def test_charts_are_built_only_when_the_tab_is_opened(qt_app, history, window):  # noqa: F811
    page = window.courses_section.course_page
    history.value = make_history(2)
    page.tab_switch.widget("analysis").click()
    wait_until(qt_app, lambda: page.analysis_tab.scroll.isVisible())
    assert page.charts_tab.scroll.widget() is None
    page.tab_switch.widget("charts").click()
    assert len(frames(page.charts_tab)) == 12
    assert history.calls == 1


def test_missing_scores_block_charts(qt_app, history, window):  # noqa: F811
    from tests.test_stats import make_course

    page = window.courses_section.course_page
    history.value = [make_course((8, 8, 8, None), 7)]
    page.tab_switch.widget("charts").click()
    wait_until(qt_app, lambda: page.charts_tab.missing_table.isVisible())
    assert page.charts_tab.status.text() == "Còn 1 sinh viên chưa đủ điểm, chưa thể phân tích."
