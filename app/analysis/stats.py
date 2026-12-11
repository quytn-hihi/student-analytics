"""Phân tích kết quả của một môn bằng Pandas và NumPy (phần G của đặc tả).

Điểm tổng kết luôn tính bằng Decimal ở app/gradebook/grading.py rồi mới đưa vào DataFrame.
"""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
import pandas as pd

from app.gradebook.grading import COMPONENTS, KEYS, final_score, grade_of
from app.common.numbers import format_number, format_percent, rounded
from app.analysis.saved_course import SavedCourse

LETTERS = ("A", "B", "C", "D", "F")
HIGH_SCORE = 8.5
LOW_SCORE = 5.5
TOP_COUNT = 10
MIN_CLASS_FOR_OUTLIERS = 10
OUTLIER_Z = 2
LARGE_GAP = 4
_EPSILON = 1e-9  # sai số của float khi so với ngưỡng


# ---- Kiểu kết quả


class Summary(NamedTuple):
    count: int
    mean: float
    median: float
    highest: float
    lowest: float
    variance: float
    std: float


class Share(NamedTuple):
    """Một nhóm sinh viên: số lượng và tỷ lệ phần trăm (0–100)."""

    label: str
    count: int
    percent: float


class Concentration(NamedTuple):
    cv: float | None  # phần trăm; None khi điểm trung bình bằng 0
    iqr: float
    within_one_std: float  # phần trăm sinh viên trong [TB − σ, TB + σ]


class ComponentMean(NamedTuple):
    key: str
    label: str
    weight: int
    mean: float | None  # None nếu cột không dùng
    note: str  # "Cao nhất", "Thấp nhất" hoặc rỗng


class Outlier(NamedTuple):
    code: str
    name: str
    total: float
    z: float

    @property
    def kind(self) -> str:
        return "Cao bất thường" if self.z > 0 else "Thấp bất thường"


class Gap(NamedTuple):
    code: str
    name: str
    highest: str  # ví dụ "Chuyên cần 9,0"
    lowest: str
    difference: float


class ComparisonRow(NamedTuple):
    label: str
    previous: str
    current: str
    change: str
    trend: int  # 1: tốt lên, -1: kém đi, 0: không đổi


@dataclass(frozen=True)
class CourseAnalysis:
    course: SavedCourse
    frame: pd.DataFrame  # mỗi dòng một sinh viên, xem build_frame()
    summary: Summary
    distribution: list[Share]  # 10 khoảng điểm
    high: Share
    low: Share
    concentration: Concentration
    letters: list[Share]
    passed: Share
    failed: Share
    components: list[ComponentMean]
    ranking: pd.DataFrame  # cả lớp, hạng 1 đứng đầu
    top: pd.DataFrame
    bottom: pd.DataFrame
    outliers: list[Outlier] | None  # None khi lớp dưới 10 sinh viên
    gaps: list[Gap]


# ---- Phân tích


def build_frame(course: SavedCourse) -> pd.DataFrame:
    """Cột: code, name, bốn điểm thành phần, total, letter, passed, rank."""
    rows = []
    for student in course.students:
        total = final_score(student.scores, course.weights)
        grade = grade_of(total)
        scores = {
            key: float(student.scores[key]) if course.weights[key] > 0 else np.nan for key in KEYS
        }
        rows.append(
            {
                "code": student.code,
                "name": student.name,
                **scores,
                "total": float(total),
                "letter": grade.letter,
                "passed": grade.passed,
            }
        )
    frame = pd.DataFrame(rows)
    # Đồng điểm thì cùng hạng: 1, 2, 2, 4
    frame["rank"] = frame["total"].rank(method="min", ascending=False).astype(int)
    return frame


def analyze(course: SavedCourse) -> CourseAnalysis:
    """Phân tích một môn mà mọi sinh viên đã đủ điểm."""
    if not course.is_complete:
        raise ValueError("Chỉ phân tích được khi mọi sinh viên đã đủ điểm")
    frame = build_frame(course)
    total = frame["total"]
    ranking = frame.sort_values(["rank", "code"]).reset_index(drop=True)
    from_bottom = total.rank(method="min", ascending=True)
    bottom = frame[from_bottom <= TOP_COUNT].sort_values(["total", "code"])
    return CourseAnalysis(
        course=course,
        frame=frame,
        summary=summarize(total),
        distribution=score_distribution(total),
        high=_share("Điểm cao", total >= HIGH_SCORE),
        low=_share("Điểm thấp", total < LOW_SCORE),
        concentration=concentration(total),
        letters=[_share(letter, frame["letter"] == letter) for letter in LETTERS],
        passed=_share("Đạt", frame["passed"]),
        failed=_share("Không đạt", ~frame["passed"]),
        components=component_means(frame, course),
        ranking=ranking,
        top=ranking[ranking["rank"] <= TOP_COUNT],
        bottom=bottom.reset_index(drop=True),
        outliers=find_outliers(frame),
        gaps=find_gaps(frame, course),
    )


def _share(label: str, mask: pd.Series) -> Share:
    return Share(label, int(mask.sum()), float(mask.mean() * 100))


def summarize(total: pd.Series) -> Summary:
    """Phương sai và độ lệch chuẩn tính theo tổng thể (ddof = 0)."""
    values = total.to_numpy()
    return Summary(
        count=len(values),
        mean=float(np.mean(values)),
        median=float(np.median(values)),
        highest=float(np.max(values)),
        lowest=float(np.min(values)),
        variance=float(np.var(values)),
        std=float(np.std(values)),
    )


def score_distribution(total: pd.Series) -> list[Share]:
    """Khoảng [a, b), riêng khoảng cuối là [9, 10]."""
    counts, _ = np.histogram(total, bins=np.arange(11))
    return [
        Share(f"{start}–{start + 1}", int(count), float(count / len(total) * 100))
        for start, count in enumerate(counts)
    ]


def concentration(total: pd.Series) -> Concentration:
    values = total.to_numpy()
    mean, std = np.mean(values), np.std(values)
    q1, q3 = np.percentile(values, [25, 75])
    inside = np.abs(values - mean) <= std + _EPSILON
    cv = float(std / mean * 100) if mean > 0 else None
    return Concentration(cv, float(q3 - q1), float(inside.mean() * 100))


def component_means(frame: pd.DataFrame, course: SavedCourse) -> list[ComponentMean]:
    means = {c.key: float(frame[c.key].mean()) for c in course.active}
    highest, lowest = max(means.values()), min(means.values())
    result = []
    for component in COMPONENTS:
        mean = means.get(component.key)
        note = ""
        if mean is not None and highest - lowest > _EPSILON:
            if highest - mean <= _EPSILON:
                note = "Cao nhất"
            elif mean - lowest <= _EPSILON:
                note = "Thấp nhất"
        weight = course.weights[component.key]
        result.append(ComponentMean(component.key, component.label, weight, mean, note))
    return result


def find_outliers(frame: pd.DataFrame) -> list[Outlier] | None:
    """Sinh viên có z-score của điểm tổng kết ≤ −2 hoặc ≥ 2."""
    if len(frame) < MIN_CLASS_FOR_OUTLIERS:
        return None
    total = frame["total"].to_numpy()
    std = np.std(total)
    if std <= _EPSILON:
        return []
    z = (total - np.mean(total)) / std
    found = frame.assign(z=z)[np.abs(z) >= OUTLIER_Z - _EPSILON].sort_values(["z", "code"])
    return [Outlier(r.code, r.name, r.total, r.z) for r in found.itertuples(index=False)]


def find_gaps(frame: pd.DataFrame, course: SavedCourse) -> list[Gap]:
    """Sinh viên có thành phần cao nhất và thấp nhất chênh từ 4 điểm."""
    keys = [c.key for c in course.active]
    labels = {c.key: c.label for c in course.active}
    # Tính theo phần mười nguyên, vì 8.3 − 4.3 bằng float có thể ra 3.9999…
    tenths = (frame[keys] * 10).round().astype(int)
    gaps = tenths.max(axis=1) - tenths.min(axis=1)
    found = frame.assign(
        gap=gaps, high_key=tenths.idxmax(axis=1), low_key=tenths.idxmin(axis=1)
    )[gaps >= LARGE_GAP * 10].sort_values(["gap", "code"], ascending=[False, True])

    def text(row: dict, key: str) -> str:
        return f"{labels[key]} {format_number(row[key], 1)}"

    return [
        Gap(r["code"], r["name"], text(r, r["high_key"]), text(r, r["low_key"]), r["gap"] / 10)
        for r in found.to_dict("records")
    ]


# ---- So sánh với lần dạy trước


def complete_terms(history: list[SavedCourse]) -> list[SavedCourse]:
    """Các kỳ mà mọi sinh viên đã đủ điểm, giữ nguyên thứ tự."""
    return [course for course in history if course.is_complete]


def compare(current: CourseAnalysis, previous: CourseAnalysis) -> list[ComparisonRow]:
    def letter(analysis: CourseAnalysis, name: str) -> int:
        return analysis.letters[LETTERS.index(name)].count

    # `good`: 1 nếu tăng là tốt, -1 nếu tăng là xấu
    def count(label: str, before: int, now: int, good: int) -> ComparisonRow:
        change, sign = _change(before, now, 0, "")
        return ComparisonRow(label, str(before), str(now), change, sign * good)

    def score(label: str, before: float, now: float, digits: int) -> ComparisonRow:
        change, sign = _change(before, now, digits, "")
        return ComparisonRow(
            label, format_number(before, digits), format_number(now, digits), change, sign
        )

    def percent(label: str, before: float, now: float, good: int) -> ComparisonRow:
        change, sign = _change(before, now, 1, "%")
        return ComparisonRow(
            label, format_percent(before), format_percent(now), change, sign * good
        )

    old, new = previous.summary, current.summary
    return [
        count("Tổng số sinh viên", old.count, new.count, 1),
        score("Điểm trung bình", old.mean, new.mean, 2),
        score("Điểm trung vị", old.median, new.median, 2),
        score("Điểm cao nhất", old.highest, new.highest, 1),
        score("Điểm thấp nhất", old.lowest, new.lowest, 1),
        percent("Tỷ lệ đạt", previous.passed.percent, current.passed.percent, 1),
        percent("Tỷ lệ không đạt", previous.failed.percent, current.failed.percent, -1),
        count("Số sinh viên đạt A", letter(previous, "A"), letter(current, "A"), 1),
        count("Số sinh viên đạt F", letter(previous, "F"), letter(current, "F"), -1),
    ]


def _change(before: float, now: float, digits: int, unit: str) -> tuple[str, int]:
    """Chữ mô tả mức thay đổi, và dấu của nó: 1 tăng, -1 giảm, 0 không đổi."""
    # Trừ hai số đã làm tròn, để khớp với hai cột bên cạnh
    difference = rounded(now, digits) - rounded(before, digits)
    if difference == 0:
        return "Không đổi", 0
    word, sign = ("Tăng", 1) if difference > 0 else ("Giảm", -1)
    return f"{word} {format_number(abs(difference), digits)}{unit}", sign
