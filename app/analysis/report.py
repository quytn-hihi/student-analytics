"""Nội dung báo cáo phân tích, dùng chung cho tab 2 và file PDF.

Ở đây chỉ có chữ và số đã định dạng; cách trình bày do nơi hiển thị quyết định.
"""

from typing import NamedTuple

import pandas as pd

from app.analysis import stats
from app.analysis.stats import CourseAnalysis, Share
from app.common.numbers import format_number, format_percent
from app.analysis.saved_course import SavedCourse


class TableColumn(NamedTuple):
    title: str
    width: int  # điểm ảnh; cột giãn thì đây là chiều rộng nhỏ nhất
    left: bool = False  # căn trái, mặc định căn giữa
    stretch: bool = False
    letter: bool = False  # cột điểm chữ, có màu


class Table(NamedTuple):
    columns: list[TableColumn]
    rows: list[list[str]]
    is_long: bool = False  # bảng cả lớp
    trends: dict[tuple[int, int], int] = {}  # (dòng, cột) tốt lên: 1, kém đi: -1


class Stats(NamedTuple):
    items: list[tuple[str, str]]  # (nhãn, giá trị)
    is_large: bool = False


class Text(NamedTuple):
    text: str


class Section(NamedTuple):
    title: str
    blocks: list[Table | Stats | Text]


class Report(NamedTuple):
    """Các mục theo thứ tự G.1 đến G.8 của đặc tả."""

    summary: Section
    distribution: Section
    letters: Section
    pass_rate: Section
    concentration: Section
    components: Section
    top: Section
    bottom: Section
    ranking: Section
    outliers: Section
    gaps: Section
    comparison: Section


def build_report(history: list[SavedCourse]) -> Report:
    """`history`: môn đang mở, rồi các kỳ trước có cùng mã môn."""
    a = stats.analyze(history[0])
    return Report(
        summary=_summary(a),
        distribution=Section(
            "Phân bố theo khoảng điểm", [_shares("Khoảng điểm", a.distribution)]
        ),
        letters=Section("Kết quả theo điểm chữ", [_shares("Điểm chữ", a.letters, letter=True)]),
        pass_rate=Section("Tỷ lệ đạt", [_shares("Kết quả", [a.passed, a.failed])]),
        concentration=_concentration(a),
        components=_components(a),
        top=_top_ten("Top 10 điểm cao nhất", a.top),
        bottom=_top_ten("Top 10 điểm thấp nhất", a.bottom),
        ranking=Section("Xếp hạng cả lớp", [_people(a.ranking)._replace(is_long=True)]),
        outliers=_outliers(a),
        gaps=_gaps(a),
        comparison=_comparison(a, history),
    )


def _summary(a: CourseAnalysis) -> Section:
    s = a.summary
    items = [
        ("Sĩ số", str(s.count)),
        ("Trung bình", format_number(s.mean, 2)),
        ("Trung vị", format_number(s.median, 2)),
        ("Cao nhất", format_number(s.highest, 1)),
        ("Thấp nhất", format_number(s.lowest, 1)),
        ("Phương sai", format_number(s.variance, 2)),
        ("Độ lệch chuẩn", format_number(s.std, 2)),
    ]
    return Section("Điểm tổng kết", [Stats(items, is_large=True)])


def _shares(first: str, shares: list[Share], letter: bool = False) -> Table:
    return Table(
        [
            TableColumn(first, 120, stretch=True, letter=letter),
            TableColumn("Số sinh viên", 120),
            TableColumn("Tỷ lệ", 110),
        ],
        [[s.label, str(s.count), format_percent(s.percent)] for s in shares],
    )


def _concentration(a: CourseAnalysis) -> Section:
    def people(share: Share) -> str:
        return f"{share.count} ({format_percent(share.percent)})"

    c = a.concentration
    return Section(
        "Mức độ tập trung của điểm",
        [
            Stats(
                [
                    ("Điểm cao, từ 8,5", people(a.high)),
                    ("Điểm thấp, dưới 5,5", people(a.low)),
                    ("Hệ số biến thiên CV", "Không có" if c.cv is None else format_percent(c.cv)),
                    ("Khoảng tứ phân vị IQR", format_number(c.iqr, 2)),
                    ("Trong khoảng TB ± σ", format_percent(c.within_one_std)),
                ]
            ),
        ],
    )


def _components(a: CourseAnalysis) -> Section:
    return Section(
        "Điểm trung bình từng thành phần",
        [
            Table(
                [
                    TableColumn("Thành phần", 200, left=True, stretch=True),
                    TableColumn("Trọng số", 120),
                    TableColumn("Điểm trung bình", 160),
                    TableColumn("So với các thành phần khác", 220),
                ],
                [
                    [
                        c.label,
                        f"{c.weight}%",
                        "Không dùng" if c.mean is None else format_number(c.mean, 2),
                        c.note,
                    ]
                    for c in a.components
                ],
            )
        ],
    )


def _people(frame: pd.DataFrame) -> Table:
    return Table(
        [
            TableColumn("Hạng", 56),
            TableColumn("MSSV", 88, left=True),
            TableColumn("Họ tên", 120, left=True, stretch=True),
            TableColumn("Tổng kết", 80),
            TableColumn("Điểm chữ", 80, letter=True),
        ],
        [
            [str(r.rank), r.code, r.name, format_number(r.total, 1), r.letter]
            for r in frame.itertuples(index=False)
        ],
    )


def _top_ten(title: str, frame: pd.DataFrame) -> Section:
    blocks: list = [_people(frame)]
    if len(frame) > stats.TOP_COUNT:
        blocks.append(Text("Gồm cả các sinh viên đồng điểm ở vị trí thứ 10."))
    return Section(title, blocks)


def _outliers(a: CourseAnalysis) -> Section:
    if a.outliers is None:
        block = Text(
            f"Lớp có {a.summary.count} sinh viên, cần ít nhất"
            f" {stats.MIN_CLASS_FOR_OUTLIERS} sinh viên để xét điểm bất thường."
        )
    elif not a.outliers:
        block = Text("Không có sinh viên nào lệch từ 2 độ lệch chuẩn trở lên.")
    else:
        block = Table(
            [
                TableColumn("MSSV", 100, left=True),
                TableColumn("Họ tên", 200, left=True, stretch=True),
                TableColumn("Tổng kết", 100),
                TableColumn("Z-score", 100),
                TableColumn("Nhận xét", 160),
            ],
            [
                [o.code, o.name, format_number(o.total, 1), format_number(o.z, 2), o.kind]
                for o in a.outliers
            ],
        )
    return Section("Sinh viên có điểm bất thường", [block])


def _gaps(a: CourseAnalysis) -> Section:
    if not a.gaps:
        block = Text("Không có sinh viên nào chênh từ 4 điểm trở lên.")
    else:
        block = Table(
            [
                TableColumn("MSSV", 100, left=True),
                TableColumn("Họ tên", 200, left=True, stretch=True),
                TableColumn("Cao nhất", 160),
                TableColumn("Thấp nhất", 160),
                TableColumn("Chênh lệch", 100),
            ],
            [[g.code, g.name, g.highest, g.lowest, format_number(g.difference, 1)] for g in a.gaps],
        )
    return Section("Chênh lệch lớn giữa các thành phần", [block])


def _comparison(a: CourseAnalysis, history: list[SavedCourse]) -> Section:
    earlier = stats.complete_terms(history[1:])
    if not earlier:
        block = Text(
            f"Không có dữ liệu để so sánh: chưa có kỳ nào trước đây dạy môn {a.course.code}"
            " mà mọi sinh viên đã đủ điểm."
        )
    else:
        previous = stats.analyze(earlier[0])
        rows = stats.compare(a, previous)
        block = Table(
            [
                TableColumn("Chỉ số", 200, left=True, stretch=True),
                TableColumn(previous.course.term, 190),
                TableColumn(f"{a.course.term} (kỳ này)", 250),
                TableColumn("Tăng, giảm", 140),
            ],
            [[r.label, r.previous, r.current, r.change] for r in rows],
            trends={(i, 3): r.trend for i, r in enumerate(rows) if r.trend},
        )
    return Section("So sánh với lần dạy trước", [block])
