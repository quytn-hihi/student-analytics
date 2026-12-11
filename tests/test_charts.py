import warnings

import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from app.charts import figures
from app.gradebook.grading import KEYS
from tests.test_stats import make_course

ALL = figures.STATISTICS + figures.COMPARISONS


def history(count):
    """`count` kỳ, kỳ đang mở đứng đầu."""
    return [
        make_course(9, 8, 7.5, 6, 4, 3 + i / 10, year=2025 - i // 2, semester=2 - i % 2)
        for i in range(count)
    ]


def render(chart, terms, size=(4.4, 3.2)):
    figure = Figure(figsize=size, dpi=100)
    FigureCanvasAgg(figure)
    hover = chart.render(figure, terms)
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # thiếu phông chữ, bố cục không đủ chỗ…
        figure.canvas.draw()
    return figure, hover


def chart_named(text):
    return next(c for c in ALL if text in c.title)


def texts(figure):
    return [t.get_text() for ax in figure.axes for t in ax.texts]


def test_four_statistics_and_eight_comparisons():
    assert (len(figures.STATISTICS), len(figures.COMPARISONS)) == (4, 8)
    assert len({c.title for c in ALL}) == 12


def test_at_most_five_terms_current_last():
    terms = figures.build_terms(history(7))
    assert len(terms.items) == 5
    assert terms.current.course == history(1)[0]
    years = [(a.course.start_year, a.course.semester) for a in terms.items]
    assert years == sorted(years)


def test_incomplete_terms_do_not_use_up_the_limit():
    courses = history(7)
    courses[1] = make_course((8, 8, 8, None), year=2025)
    terms = figures.build_terms(courses)
    assert len(terms.items) == 5
    assert courses[1] not in [a.course for a in terms.items]


@pytest.mark.parametrize("count", [1, 2, 5])
@pytest.mark.parametrize("chart", ALL, ids=lambda c: c.draw.__name__)
def test_every_chart_draws(chart, count):
    render(chart, figures.build_terms(history(count)))


@pytest.mark.parametrize("chart", ALL, ids=lambda c: c.draw.__name__)
@pytest.mark.parametrize(
    "course",
    [
        make_course(7),  # một sinh viên
        make_course(*[10] * 3),  # ai cũng đạt, điểm bằng nhau
        make_course(0, 0),  # không ai đạt
        make_course((None, None, 5, 6), (None, None, 7, 8), weights=dict(zip(KEYS, (0, 0, 40, 60)))),
        make_course((8, None, None, None), weights=dict(zip(KEYS, (100, 0, 0, 0)))),
    ],
    ids=["mot-sv", "tat-ca-10", "tat-ca-0", "bo-cot", "mot-cot"],
)
def test_edge_cases_draw(chart, course):
    render(chart, figures.build_terms([course]))


def test_single_term_subtitle():
    one, two = (figures.build_terms(history(count)) for count in (1, 2))
    assert {c.subtitle(one) for c in figures.COMPARISONS} == {figures.NEED_TWO_TERMS}
    assert {c.subtitle(two) for c in figures.COMPARISONS} == {""}
    # Biểu đồ của riêng kỳ này thì không cần so sánh
    assert {c.subtitle(one) for c in figures.STATISTICS} == {""}


def test_histogram_counts():
    terms = figures.build_terms([make_course(0.5, 8.9, 9, 10)])
    figure, _ = render(chart_named("phân bố"), terms)
    assert [p.get_height() for p in figure.axes[0].patches] == [1, 0, 0, 0, 0, 0, 0, 0, 1, 2]
    labels = [t.get_text() for t in figure.axes[0].get_xticklabels()]
    assert (labels[0], labels[-1]) == ("0–1", "9–10")


def test_letter_colors_follow_the_spec():
    terms = figures.build_terms([make_course(9, 7, 6, 4, 1)])
    figure, _ = render(chart_named("theo điểm chữ"), terms)
    from matplotlib.colors import to_hex

    from app.shared_ui import theme

    colors = [to_hex(p.get_facecolor()).upper() for p in figure.axes[0].patches]
    assert colors == [theme.GRADE_COLORS[x].upper() for x in "ABCDF"]


def test_scatter_without_midterm_explains_why():
    weights = dict(zip(KEYS, (10, 40, 0, 50)))
    terms = figures.build_terms([make_course((8, 8, None, 8), weights=weights)])
    figure, hover = render(chart_named("tương quan"), terms)
    assert "Môn này không dùng cột điểm Giữa kỳ" in texts(figure)
    assert hover == []


@pytest.mark.parametrize("scores, has_edge", [((8, 9), False), ((1, 2), False), ((8, 2), True)])
def test_full_pie_has_no_dividing_line(scores, has_edge):
    figure, _ = render(chart_named("Biểu đồ tỷ lệ đạt và không đạt"), figures.build_terms([make_course(*scores)]))
    assert all((wedge.get_linewidth() > 0) == has_edge for wedge in figure.axes[0].patches)


def test_scatter_has_a_single_zero_at_the_origin():
    figure, _ = render(chart_named("tương quan"), figures.build_terms(history(1)))
    ax = figure.axes[0]
    labels = [t.get_text() for t in (*ax.get_xticklabels(), *ax.get_yticklabels(), *ax.texts)]
    assert labels.count("0") == 1 and labels.count("10") == 2


def test_stacked_columns_reach_one_hundred():
    terms = figures.build_terms(history(3))
    for name in ("tỷ lệ đạt và không đạt qua", "cơ cấu điểm chữ"):
        figure, _ = render(chart_named(name), terms)
        tops = np.zeros(3)
        for container in figure.axes[0].containers:
            tops += [bar.get_height() for bar in container]
        assert tops == pytest.approx([100] * 3)


def test_pass_trend_has_average_line():
    courses = [make_course(5, 5), make_course(5, 1, year=2024)]  # 100% và 50%
    figure, _ = render(chart_named("xu hướng tỷ lệ đạt"), figures.build_terms(courses))
    average, rates = figure.axes[0].lines
    assert set(average.get_ydata()) == {75}
    assert average.get_linestyle() == "--"
    assert list(rates.get_ydata()) == [50, 100]


@pytest.mark.parametrize("chart", figures.COMPARISONS, ids=lambda c: c.draw.__name__)
def test_lines_use_round_markers_and_different_colors(chart):
    figure, _ = render(chart, figures.build_terms(history(3)))
    lines = [line for ax in figure.axes for line in ax.lines if line.get_marker() != "None"]
    assert {line.get_marker() for line in lines} <= {"o"}
    assert len({line.get_color() for line in lines}) == len(lines)


def test_component_keeps_its_color_when_another_is_unused():
    full = figures.build_terms([make_course(8)])
    part = figures.build_terms([make_course((None, 8, 8, 8), weights=dict(zip(KEYS, (0, 20, 30, 50))))])
    chart = chart_named("từng cột thành phần")

    def colors(terms):
        figure, _ = render(chart, terms)
        return {line.get_label(): line.get_color() for line in figure.axes[0].lines}

    assert colors(part) == {k: v for k, v in colors(full).items() if k != "Chuyên cần"}


def test_size_and_pass_rate_use_two_axes():
    figure, _ = render(chart_named("sĩ số"), figures.build_terms(history(2)))
    left, right = figure.axes
    assert [p.get_height() for p in left.patches] == [6, 6]
    assert len(right.lines) == 1 and right.get_ylim()[0] == 0


def size_and_pass_chart(*terms):
    """Mỗi kỳ là (số sinh viên đạt, số không đạt), kỳ cũ đứng đầu. Trả về (hình, nhãn %, cột)."""
    courses = [
        make_course(*[8] * passed, *[2] * failed, year=2020 + i // 2, semester=1 + i % 2)
        for i, (passed, failed) in enumerate(terms)
    ]
    figure, _ = render(chart_named("sĩ số"), figures.build_terms(courses[::-1]), size=(4.2, 3.1))
    left, right = figure.axes
    return figure, [t for t in right.texts if "%" in t.get_text()], left.patches


def test_pass_rate_labels_stay_clear_of_the_bars():
    figure, labels, bars = size_and_pass_chart((12, 2), (10, 2), (7, 4))
    renderer = figure.canvas.get_renderer()
    for label, bar in zip(labels, bars, strict=True):
        assert label.get_window_extent(renderer).y0 > bar.get_window_extent(renderer).y1


def test_low_pass_rate_label_has_no_white_box_on_the_bar():
    figure, [label], [bar] = size_and_pass_chart((4, 10))
    renderer = figure.canvas.get_renderer()
    assert label.get_window_extent(renderer).y0 < bar.get_window_extent(renderer).y1
    assert label.get_bbox_patch() is None


@pytest.mark.parametrize("seed", range(12))
def test_pass_rate_labels_never_cover_bars_or_other_numbers(seed):
    """Số sinh viên và tỷ lệ đạt bất kỳ: nền trắng không chạm cột, các số không đè nhau."""
    random = np.random.default_rng(seed)
    terms = [
        (passed := int(random.integers(0, size + 1)), size - passed)
        for size in (int(n) for n in random.integers(1, 61, size=random.integers(1, 6)))
    ]
    figure, labels, bars = size_and_pass_chart(*terms)
    renderer = figure.canvas.get_renderer()
    for label in labels:
        if patch := label.get_bbox_patch():
            white = patch.get_window_extent(renderer)
            for bar in bars:
                box = bar.get_window_extent(renderer)
                touch_x = min(white.x1, box.x1) - max(white.x0, box.x0)
                assert touch_x <= 0 or white.y0 >= box.y1 - 0.5, f"{label.get_text()} khoét cột {terms}"
    numbers = [(t.get_text(), t.get_window_extent(renderer)) for t in figure.axes[1].texts]
    for i, (text, box) in enumerate(numbers):
        for other, other_box in numbers[i + 1 :]:
            width = min(box.x1, other_box.x1) - max(box.x0, other_box.x0)
            height = min(box.y1, other_box.y1) - max(box.y0, other_box.y0)
            assert width <= 0 or height <= 1, f"{text} đè lên {other} {terms}"


@pytest.mark.parametrize("passed", range(0, 11))
def test_class_size_and_pass_rate_do_not_overlap(passed):
    figure, [label], _ = size_and_pass_chart((passed, 10 - passed))
    renderer = figure.canvas.get_renderer()
    [size] = [t for t in figure.axes[1].texts if t is not label]
    assert size.get_text() == "10"
    assert not label.get_window_extent(renderer).overlaps(size.get_window_extent(renderer))


@pytest.mark.parametrize(
    "size, ticks",
    [
        (4, [0, 1, 2, 3, 4, 5]),
        (14, [0, 5, 10, 15, 20, 25]),
        (45, [0, 10, 20, 30, 40, 50]),
        (60, [0, 20, 40, 60, 80, 100]),
        (120, [0, 30, 60, 90, 120, 150]),
    ],
)
def test_both_axes_share_grid_lines(size, ticks):
    figure, _, _ = size_and_pass_chart((size - 1, 1), (size // 2, 1))
    left, right = figure.axes
    assert list(left.get_yticks()) == ticks
    assert list(right.get_yticks()) == [0, 20, 40, 60, 80, 100]
    heights = [[ax.transData.transform((0, y))[1] for y in ax.get_yticks()] for ax in (left, right)]
    assert heights[0] == pytest.approx(heights[1])


@pytest.mark.parametrize("value, step", [(0.4, 1), (1.1, 2), (4.3, 5), (9, 10), (12, 20), (24, 30), (30, 30), (70, 80), (90, 100)])
def test_round_step(value, step):
    assert figures._round_step(value) == step


@pytest.mark.parametrize("count", [1, 3, 5])
@pytest.mark.parametrize("chart", ALL, ids=lambda c: c.draw.__name__)
def test_labels_do_not_overlap(chart, count):
    """Chữ trong biểu đồ không được đè lên nhau, kể cả ở cửa sổ nhỏ nhất."""
    figure, _ = render(chart, figures.build_terms(history(count)), size=(4.2, 3.1))
    renderer = figure.canvas.get_renderer()
    items = []
    for ax in figure.axes:
        items += [t for t in ax.texts if t.get_text()]
        for axis in (ax.xaxis, ax.yaxis):
            if ax.axison and axis.get_visible():
                items += [*axis.get_ticklabels(), axis.label]
    for legend in figure.legends:
        items += legend.get_texts()
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in items if t.get_text()]
    for i, (text, box) in enumerate(boxes):
        assert 0 <= box.x0 and box.x1 <= figure.bbox.x1 + 0.5, f"{text!r} tràn khỏi hình"
        for other, other_box in boxes[i + 1 :]:
            width = min(box.x1, other_box.x1) - max(box.x0, other_box.x0)
            height = min(box.y1, other_box.y1) - max(box.y0, other_box.y0)
            assert width <= 1 or height <= 2, f"{text!r} đè lên {other!r}"
