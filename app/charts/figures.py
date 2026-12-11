"""Mười hai biểu đồ của một môn (phần H của đặc tả), vẽ bằng Matplotlib.

Mỗi hàm vẽ nhận một Figure trống và danh sách các kỳ, kỳ cũ nhất đứng đầu và kỳ
đang mở đứng cuối. Tiêu đề không nằm trong hình, để nơi hiển thị tự trình bày.
"""

from typing import Callable, NamedTuple

import matplotlib
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patheffects import withStroke
from matplotlib.ticker import FuncFormatter, MaxNLocator

from app.analysis.stats import LETTERS, CourseAnalysis, analyze, complete_terms
from app.gradebook.grading import COMPONENTS
from app.common.numbers import format_number, format_percent
from app.analysis.saved_course import SavedCourse
from app.shared_ui import theme

MAX_TERMS = 5
NEED_TWO_TERMS = "Cần ít nhất 2 kỳ để thấy xu hướng"

# Bốn màu này đã kiểm tra phân biệt được với cả người mù màu. Thứ tự cố định theo
# COMPONENTS, để mỗi cột điểm luôn giữ một màu dù môn có bỏ bớt cột.
SERIES = ("#00839B", "#CC7A1A", "#6FB1F2", "#9C4A2F")
COMPONENT_COLORS = {c.key: color for c, color in zip(COMPONENTS, SERIES)}
MEAN_COLOR, MEDIAN_COLOR = SERIES[0], SERIES[1]
PASS_COLOR, FAIL_COLOR = SERIES[0], theme.GRADE_COLORS["F"]
SIZE_COLOR = "#B9CDD1"  # cột sĩ số

_BASE_SIZE = 9  # cỡ chữ (pt) ở kích thước thường
_MIN_SHARE_FOR_LABEL = 7  # phần nhỏ hơn 7% không đủ chỗ ghi số bên trong

matplotlib.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "text.color": theme.INK,
        "axes.labelcolor": theme.INK_MUTED,
        "axes.edgecolor": theme.LINE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
        "grid.color": "#E6EBEC",
        "grid.linewidth": 0.8,
        "xtick.color": theme.INK_MUTED,
        "ytick.color": theme.INK_MUTED,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "lines.linewidth": 2,
        "lines.markersize": 7,
        "legend.frameon": False,
        "figure.facecolor": theme.SURFACE,
        "axes.facecolor": theme.SURFACE,
    }
)


class Terms(NamedTuple):
    """Dữ liệu cho mọi biểu đồ. `items` tối đa 5 kỳ, kỳ đang mở đứng cuối."""

    items: list[CourseAnalysis]

    @property
    def current(self) -> CourseAnalysis:
        return self.items[-1]

    @property
    def labels(self) -> list[str]:
        """Nhãn trục hoành, viết gọn để 5 kỳ không chạm nhau: HK1, 2025–26."""
        return [
            f"HK{a.course.semester}\n{a.course.start_year}–{(a.course.start_year + 1) % 100:02}"
            for a in self.items
        ]

    @property
    def names(self) -> list[str]:
        return [a.course.term for a in self.items]


def build_terms(history: list[SavedCourse]) -> Terms:
    """`history`: môn đang mở rồi các kỳ trước. Bỏ qua kỳ còn sinh viên thiếu điểm."""
    courses = complete_terms(history)[:MAX_TERMS]
    return Terms([analyze(course) for course in reversed(courses)])


class HoverItem(NamedTuple):
    """Một hình vẽ có chú thích khi rê chuột. `texts` theo thứ tự điểm hoặc một phần tử."""

    artist: object
    texts: list[str]


class Chart(NamedTuple):
    title: str
    draw: Callable[["Canvas", Terms], None]
    compares_terms: bool = False

    def subtitle(self, terms: Terms) -> str:
        """Dòng phụ dưới tiêu đề, rỗng nếu không cần."""
        return NEED_TWO_TERMS if self.compares_terms and len(terms.items) == 1 else ""

    def render(self, figure: Figure, terms: Terms, scale: float = 1) -> list[HoverItem]:
        """Vẽ vào `figure`. `scale` phóng to chữ và nét. Trả về các chú thích khi rê chuột."""
        figure.set_layout_engine("constrained", w_pad=0.08, h_pad=0.06)
        canvas = Canvas(figure, scale)
        self.draw(canvas, terms)
        return canvas.hover


class Canvas:
    """Công cụ vẽ dùng chung, giữ mọi biểu đồ cùng một kiểu."""

    def __init__(self, figure: Figure, scale: float):
        self.figure = figure
        self.scale = scale
        self.hover: list[HoverItem] = []
        self.ax: Axes = figure.add_subplot()
        self.ax.grid(True, axis="y")
        self.ax.spines["left"].set_visible(False)
        self._style(self.ax)

    def size(self, points: float = _BASE_SIZE) -> float:
        return points * self.scale

    def _style(self, ax: Axes):
        ax.tick_params(labelsize=self.size(), pad=5 * self.scale)

    def second_axis(self) -> Axes:
        ax = self.ax.twinx()
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.grid(False)
        self._style(ax)
        return ax

    def axis_labels(self, x: str, y: str):
        self.ax.set_xlabel(x, fontsize=self.size(), labelpad=6)
        self.ax.set_ylabel(y, fontsize=self.size(), labelpad=6)

    # ---- Trục tung

    def count_axis(self, highest: int):
        """Số sinh viên: chỉ vạch số nguyên, chừa chỗ cho số trên đầu cột."""
        self.ax.set_ylim(0, max(highest, 1) * 1.15)
        self.ax.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))

    def score_axis(self):
        self.ax.set_ylim(0, 10.6)
        self.ax.set_yticks(range(0, 11, 2))

    def percent_axis(self, ax: Axes | None = None, top: float = 100):
        ax = ax or self.ax
        ax.set_ylim(0, top)
        ax.set_yticks(range(0, 101, 20))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0f}%"))

    def term_axis(self, terms: Terms):
        count = len(terms.items)
        self.ax.set_xticks(range(count), terms.labels)
        # Ít kỳ thì cột không phình ra hết chiều ngang
        half = max(count / 2, 1.3)
        middle = (count - 1) / 2
        self.ax.set_xlim(middle - half, middle + half)

    # ---- Chữ

    def legend(self, handles=None, labels=None):
        if handles is None:
            handles, labels = self.ax.get_legend_handles_labels()
        self.figure.legend(
            handles,
            labels,
            loc="outside upper center",
            ncols=len(labels),
            fontsize=self.size(),
            handlelength=1.4,
            columnspacing=1.4,
        )

    def message(self, text: str):
        """Thay biểu đồ bằng một dòng chữ khi không vẽ được."""
        self.ax.set_axis_off()
        self.ax.text(
            0.5, 0.5, text, transform=self.ax.transAxes, ha="center", va="center",
            fontsize=self.size(10), color=theme.INK_MUTED, wrap=True,
        )

    def text_above(
        self, x, y, text, ax=None, below=False, size=_BASE_SIZE, rotation=0, boxed=False,
        behind: str | None = theme.SURFACE,
    ):
        """Ghi số cạnh một điểm.

        `boxed`: dành cho đường, cách xa điểm hơn và có nền trắng. `behind`: màu phía sau số; nếu
        là màu cột thì số chỉ có viền cùng màu, None thì để trơn, kẻo nền trắng khoét vào cột.
        """
        distance = 8 if boxed else 4
        label = (ax or self.ax).annotate(
            text,
            (x, y),
            xytext=(0, (-distance if below else distance) * self.scale),
            textcoords="offset points",
            ha="center",
            va="top" if below else "bottom",
            fontsize=self.size(size),
            rotation=rotation,
            bbox={"facecolor": theme.SURFACE, "edgecolor": "none", "pad": 0.6}
            if boxed and behind == theme.SURFACE
            else None,
        )
        if behind not in (None, theme.SURFACE):
            label.set_path_effects([withStroke(linewidth=3 * self.scale, foreground=behind)])

    # ---- Hình

    def bars(self, x, heights, width, color, label=None, texts=None, hover=None, **text_style):
        """Cột có số trên đầu. Giá trị NaN thì bỏ qua."""
        colors = color if isinstance(color, list) else [color] * len(heights)
        first = True
        for i, height in enumerate(heights):
            if np.isnan(height):
                continue
            [bar] = self.ax.bar(
                x[i], height, width, color=colors[i], label=label if first else None, zorder=2
            )
            first = False
            if texts and texts[i]:
                self.text_above(x[i], height, texts[i], **text_style)
            if hover:
                self.hover.append(HoverItem(bar, [hover[i]]))

    def line(self, values, color, label, hover, ax=None):
        """Đường có chấm tròn ở mỗi kỳ; các đường chỉ phân biệt bằng màu."""
        ax = ax or self.ax
        points = [(i, v) for i, v in enumerate(values) if not np.isnan(v)]
        if not points:
            return
        xs, ys = zip(*points)
        [line] = ax.plot(
            xs, ys, color=color, marker="o", label=label,
            linewidth=2 * self.scale, markersize=7 * self.scale,
            markeredgecolor=theme.SURFACE, markeredgewidth=1.2 * self.scale, zorder=3,
        )
        self.hover.append(HoverItem(line, [hover[i] for i in xs]))

    def stacked(self, terms: Terms, parts: list[tuple[str, str, str, list[float], list[str]]]):
        """Cột chồng 100%. Mỗi phần: (tên, màu nền, màu chữ, các tỷ lệ, chú thích)."""
        bottom = np.zeros(len(terms.items))
        for name, color, ink, shares, hover in parts:
            container = self.ax.bar(
                range(len(shares)), shares, 0.5, bottom=bottom, color=color, label=name,
                edgecolor=theme.SURFACE, linewidth=1.5 * self.scale, zorder=2,
            )
            for i, bar in enumerate(container):
                if shares[i] >= _MIN_SHARE_FOR_LABEL:
                    self.ax.text(
                        i, bottom[i] + shares[i] / 2, format_percent(shares[i]),
                        ha="center", va="center", color=ink, fontsize=self.size(8.5), zorder=4,
                    )
                if shares[i] > 0:
                    self.hover.append(HoverItem(bar, [hover[i]]))
            bottom += np.array(shares)
        self.percent_axis()
        self.term_axis(terms)
        self.axis_labels("Học kỳ", "Tỷ lệ sinh viên")
        self.legend()


# ---- Nhóm 1: thống kê kết quả học tập


def draw_distribution(c: Canvas, terms: Terms):
    shares = terms.current.distribution
    counts = [s.count for s in shares]
    c.bars(
        np.arange(10), counts, 0.92, PASS_COLOR,
        texts=[str(n) if n else "" for n in counts],
        hover=[f"Điểm {s.label}: {s.count} sinh viên ({format_percent(s.percent)})" for s in shares],
    )
    c.ax.set_xticks(range(10), [s.label for s in shares])
    c.count_axis(max(counts))
    c.axis_labels("Khoảng điểm", "Số sinh viên")


def draw_letters(c: Canvas, terms: Terms):
    shares = terms.current.letters
    counts = [s.count for s in shares]
    c.bars(
        np.arange(5), counts, 0.55, [theme.GRADE_COLORS[s.label] for s in shares],
        texts=[str(n) for n in counts],
        hover=[f"Điểm {s.label}: {s.count} sinh viên ({format_percent(s.percent)})" for s in shares],
    )
    c.ax.set_xticks(range(5), LETTERS)
    c.count_axis(max(counts))
    c.axis_labels("Điểm chữ", "Số sinh viên")


def draw_pass_pie(c: Canvas, terms: Terms):
    a = terms.current
    parts = [(a.passed, PASS_COLOR), (a.failed, FAIL_COLOR)]
    labels = [f"{s.label}: {s.count} sinh viên ({format_percent(s.percent)})" for s, _ in parts]
    # Vạch trắng ngăn hai phần; chỉ có một phần thì bỏ, kẻo vạch cắt ngang hình tròn
    edge = 2 * c.scale if a.passed.count and a.failed.count else 0
    wedges, _ = c.ax.pie(
        [s.count for s, _ in parts],
        colors=[color for _, color in parts],
        startangle=90,
        counterclock=False,
        radius=1.1,
        wedgeprops={"edgecolor": theme.SURFACE, "linewidth": edge},
    )
    for wedge, (share, _), label in zip(wedges, parts, labels):
        if share.percent >= _MIN_SHARE_FOR_LABEL:
            angle = np.deg2rad((wedge.theta1 + wedge.theta2) / 2)
            radius = 0.0 if share.percent > 99.9 else 0.66
            c.ax.text(
                radius * np.cos(angle), radius * np.sin(angle), format_percent(share.percent),
                ha="center", va="center", color="white", fontsize=c.size(11), fontweight="bold",
            )
        if share.count:
            c.hover.append(HoverItem(wedge, [label]))
    c.legend(wedges, labels)


def draw_midterm_final(c: Canvas, terms: Terms):
    a = terms.current
    unused = [
        component.label for component in COMPONENTS
        if component.key in ("midterm", "final") and a.course.weights[component.key] == 0
    ]
    if unused:
        c.message(f"Môn này không dùng cột điểm {' và '.join(unused)}")
        return
    x, y = a.frame["midterm"].to_numpy(), a.frame["final"].to_numpy()
    points = c.ax.scatter(
        x, y, s=46 * c.scale**2, color=PASS_COLOR, alpha=0.65,
        edgecolors=theme.SURFACE, linewidths=0.8 * c.scale, zorder=3, clip_on=False,
    )
    c.hover.append(
        HoverItem(
            points,
            [
                f"{r.name} ({r.code}): giữa kỳ {format_number(r.midterm, 1)},"
                f" cuối kỳ {format_number(r.final, 1)}"
                for r in a.frame.itertuples(index=False)
            ],
        )
    )
    c.ax.set_xlim(0, 10.2)
    c.ax.set_ylim(0, 10.2)
    # Hai trục cùng bắt đầu từ 0: chỉ ghi một số 0 ở góc
    ticks = range(0, 11, 2)
    labels = ["", *map(str, ticks[1:])]
    c.ax.set_xticks(ticks, labels)
    c.ax.set_yticks(ticks, labels)
    c.ax.annotate(
        "0", (0, 0), xytext=(-5 * c.scale, -5 * c.scale), textcoords="offset points",
        ha="right", va="top", fontsize=c.size(), color=theme.INK_MUTED,
    )
    c.ax.grid(True, axis="both")
    c.axis_labels("Điểm giữa kỳ", "Điểm cuối kỳ")


# ---- Nhóm 2: phân tích và so sánh qua các kỳ


def draw_mean_median_bars(c: Canvas, terms: Terms):
    x = np.arange(len(terms.items))
    width = 0.32
    for offset, name, color, values in (
        (-0.5, "Trung bình", MEAN_COLOR, [a.summary.mean for a in terms.items]),
        (0.5, "Trung vị", MEDIAN_COLOR, [a.summary.median for a in terms.items]),
    ):
        texts = [format_number(v, 2) for v in values]
        c.bars(
            x + offset * (width + 0.03), values, width, color, name, texts, size=8.5,
            hover=[f"{term}\n{name}: {text}" for term, text in zip(terms.names, texts)],
        )
    c.score_axis()
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Điểm")
    c.legend()


def draw_pass_stack(c: Canvas, terms: Terms):
    def part(name, color, shares):
        return (
            name, color, "white", [s.percent for s in shares],
            [
                f"{term}\n{name}: {s.count} sinh viên ({format_percent(s.percent)})"
                for term, s in zip(terms.names, shares)
            ],
        )

    c.stacked(
        terms,
        [
            part("Đạt", PASS_COLOR, [a.passed for a in terms.items]),
            part("Không đạt", FAIL_COLOR, [a.failed for a in terms.items]),
        ],
    )


def draw_letter_stack(c: Canvas, terms: Terms):
    parts = []
    for i, letter in enumerate(LETTERS):
        shares = [a.letters[i] for a in terms.items]
        parts.append(
            (
                letter,
                theme.GRADE_COLORS[letter],
                theme.INK if letter == "D" else "white",
                [s.percent for s in shares],
                [
                    f"{term}\nĐiểm {letter}: {s.count} sinh viên ({format_percent(s.percent)})"
                    for term, s in zip(terms.names, shares)
                ],
            )
        )
    c.stacked(terms, parts)


def _component_values(terms: Terms):
    """Các cột điểm có dùng ở ít nhất một kỳ: (cột, điểm trung bình từng kỳ, NaN nếu không dùng)."""
    for i, component in enumerate(COMPONENTS):
        means = [a.components[i].mean for a in terms.items]
        if any(mean is not None for mean in means):
            yield component, [np.nan if mean is None else mean for mean in means]


def draw_component_bars(c: Canvas, terms: Terms):
    series = list(_component_values(terms))
    x = np.arange(len(terms.items))
    slot = 0.8 / len(series)
    # Nhiều cột hẹp thì xoay dọc số; hình phóng to đủ chỗ nên không cần
    crowded = len(series) * len(terms.items) > 8 and c.scale == 1
    for i, (component, means) in enumerate(series):
        texts = ["" if np.isnan(m) else format_number(m, 2) for m in means]
        c.bars(
            x + (i - (len(series) - 1) / 2) * slot, means, slot * 0.88,
            COMPONENT_COLORS[component.key], component.label, texts,
            hover=[f"{t}\n{component.label}: {text}" for t, text in zip(terms.names, texts)],
            size=8, rotation=90 if crowded else 0,
        )
    c.score_axis()
    c.ax.set_ylim(0, 11.6 if crowded else 10.6)  # số xoay dọc cần thêm chỗ
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Điểm trung bình")
    c.legend()


def draw_pass_trend(c: Canvas, terms: Terms):
    rates = [a.passed.percent for a in terms.items]
    average = float(np.mean(rates))
    c.ax.axhline(
        average, color=theme.INK_MUTED, linestyle=(0, (5, 4)), linewidth=1.2 * c.scale,
        label=f"Trung bình các kỳ: {format_percent(average)}", zorder=1,
    )
    c.line(
        rates, PASS_COLOR, "Tỷ lệ đạt",
        [f"{t}\nTỷ lệ đạt: {format_percent(r)}" for t, r in zip(terms.names, rates)],
    )
    for i, rate in enumerate(rates):
        # Điểm trên đường trung bình ghi số phía trên, điểm dưới ghi phía dưới
        c.text_above(i, rate, format_percent(rate), below=rate < average and rate > 12, boxed=True)
    c.percent_axis(top=112)
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Tỷ lệ đạt")
    handles, labels = c.ax.get_legend_handles_labels()
    c.legend(handles[::-1], labels[::-1])


def draw_component_trend(c: Canvas, terms: Terms):
    for component, means in _component_values(terms):
        c.line(
            means, COMPONENT_COLORS[component.key], component.label,
            [
                "" if np.isnan(m) else f"{t}\n{component.label}: {format_number(m, 2)}"
                for t, m in zip(terms.names, means)
            ],
        )
    c.score_axis()
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Điểm trung bình")
    c.legend()


def draw_total_trend(c: Canvas, terms: Terms):
    means = [a.summary.mean for a in terms.items]
    medians = [a.summary.median for a in terms.items]
    for name, color, values in (
        ("Trung bình", MEAN_COLOR, means),
        ("Trung vị", MEDIAN_COLOR, medians),
    ):
        c.line(
            values, color, name,
            [f"{t}\n{name}: {format_number(v, 2)}" for t, v in zip(terms.names, values)],
        )
    for i, (mean, median) in enumerate(zip(means, medians)):
        # Hai đường thường sát nhau: số của đường cao ghi phía trên, đường thấp ghi phía dưới
        c.text_above(i, mean, format_number(mean, 2), below=mean < median, boxed=True)
        c.text_above(i, median, format_number(median, 2), below=mean >= median, boxed=True)
    c.score_axis()
    c.ax.set_ylim(0, 11)
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Điểm")
    c.legend()


def _round_step(value: float) -> int:
    """Số tròn (1, 2, 5, 10, 20, 30, 40, 50, 60, 80, 100, 200…) nhỏ nhất không dưới `value`."""
    scale = 1
    while True:
        for step in (1, 2, 5) if scale == 1 else (1, 2, 3, 4, 5, 6, 8):
            if step * scale >= value:
                return step * scale
        scale *= 10


def draw_size_and_pass(c: Canvas, terms: Terms):
    counts = [a.summary.count for a in terms.items]
    rates = [a.passed.percent for a in terms.items]
    x = np.arange(len(counts))
    c.bars(
        x, counts, 0.45, SIZE_COLOR, "Sĩ số",
        hover=[f"{t}\nSĩ số: {n}" for t, n in zip(terms.names, counts)],
    )
    # Mỗi vạch 20% ứng với `step` sinh viên, để hai trục chung đường kẻ ngang
    step = _round_step(max(counts) / 5)
    c.ax.set_ylim(0, 112 / 20 * step)
    c.ax.set_yticks([step * i for i in range(6)])
    right = c.second_axis()
    c.line(
        rates, PASS_COLOR, "Tỷ lệ đạt",
        [f"{t}\nTỷ lệ đạt: {format_percent(r)}" for t, r in zip(terms.names, rates)], ax=right,
    )
    for i, (count, rate) in enumerate(zip(counts, rates)):
        # Đường đi lên ở hai phía thì ghi phía dưới, để đường không cắt qua số
        neighbors = rates[max(i - 1, 0) : i] + rates[i + 1 : i + 2]
        below = rate >= 35 and bool(neighbors) and min(neighbors) > rate + 10
        # Khoảng trên trục % mà số chiếm chỗ, so với đỉnh cột
        low, high = (rate - 20, rate) if below else (rate, rate + 20)
        top = count / step * 20
        behind = theme.SURFACE if top <= low else SIZE_COLOR if top >= high else None
        c.text_above(
            i, rate, format_percent(rate), ax=right, below=below, boxed=True, behind=behind
        )
        # Sĩ số ghi ở chân cột; tỷ lệ đạt quá thấp thì nhường chỗ, ghi phía trên tỷ lệ
        c.text_above(i, 0 if rate >= 20 else rate + 18, str(count), ax=right)
    c.percent_axis(right, top=112)
    right.set_ylabel("Tỷ lệ đạt", fontsize=c.size(), labelpad=6)
    c.term_axis(terms)
    c.axis_labels("Học kỳ", "Số sinh viên")
    bars, bar_labels = c.ax.get_legend_handles_labels()
    lines, line_labels = right.get_legend_handles_labels()
    c.legend(bars + lines, bar_labels + line_labels)


STATISTICS = (
    Chart("Biểu đồ phân bố điểm tổng kết", draw_distribution),
    Chart("Biểu đồ số lượng sinh viên theo điểm chữ", draw_letters),
    Chart("Biểu đồ tỷ lệ đạt và không đạt", draw_pass_pie),
    Chart("Biểu đồ tương quan giữa điểm giữa kỳ và điểm cuối kỳ", draw_midterm_final),
)
COMPARISONS = tuple(
    Chart(title, draw, compares_terms=True)
    for title, draw in (
        (
            "Biểu đồ so sánh điểm tổng kết trung bình và điểm trung vị qua các kỳ",
            draw_mean_median_bars,
        ),
        ("Biểu đồ so sánh tỷ lệ đạt và không đạt qua các kỳ", draw_pass_stack),
        ("Biểu đồ so sánh cơ cấu điểm chữ qua các kỳ", draw_letter_stack),
        (
            "Biểu đồ so sánh điểm trung bình các cột điểm thành phần qua các kỳ",
            draw_component_bars,
        ),
        ("Biểu đồ xu hướng tỷ lệ đạt (%) qua các kỳ", draw_pass_trend),
        ("Biểu đồ xu hướng điểm trung bình từng cột thành phần qua các kỳ", draw_component_trend),
        ("Biểu đồ xu hướng điểm trung bình tổng kết qua các kỳ", draw_total_trend),
        ("Biểu đồ xu hướng sĩ số và tỷ lệ đạt qua các kỳ", draw_size_and_pass),
    )
)
