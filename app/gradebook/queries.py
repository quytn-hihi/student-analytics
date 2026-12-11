"""Tải và lưu bảng điểm của một môn. Mọi câu lệnh đều lọc theo user_id."""

from typing import NamedTuple

from app.courses.rules import format_year
from app.gradebook.gradebook import Gradebook, Snapshot, StudentRow
from app.gradebook.grading import KEYS
from app.common.database import Database, DatabaseError, NotFoundError

_WEIGHTS = ", ".join(f"c.weight_{key}" for key in KEYS)
_SCORES = ", ".join(KEYS)


class CourseInfo(NamedTuple):
    id: int
    code: str
    name: str
    credits: int
    start_year: int
    semester: int

    @property
    def year_name(self) -> str:
        return format_year(self.start_year)


class CourseData(NamedTuple):
    info: CourseInfo
    gradebook: Gradebook


def load(db: Database, user_id: int, course_id: int) -> CourseData:
    with db.transaction() as conn:
        course = conn.execute(
            "select c.id, c.code, c.name, c.credits, y.start_year, s.number as semester,"
            f" {_WEIGHTS}"
            " from public.courses c"
            " join public.semesters s on s.id = c.semester_id"
            " join public.academic_years y on y.id = s.academic_year_id"
            " where c.id = %s and c.user_id = %s",
            (course_id, user_id),
        ).fetchone()
        if course is None:
            raise NotFoundError()
        students = conn.execute(
            f"select s.student_code, s.full_name, {_SCORES}"
            " from public.enrollments e"
            " join public.students s on s.id = e.student_id"
            " where e.course_id = %s and e.user_id = %s"
            " order by s.student_code",
            (course_id, user_id),
        ).fetchall()
        known = conn.execute(
            "select s.student_code, s.full_name from public.students s"
            " where s.user_id = %s and exists ("
            "  select 1 from public.enrollments e"
            "  where e.student_id = s.id and e.course_id <> %s)",
            (user_id, course_id),
        ).fetchall()

    weights = {key: course.pop(f"weight_{key}") for key in KEYS}
    rows = [
        StudentRow(s["student_code"], s["full_name"], {key: s[key] for key in KEYS})
        for s in students
    ]
    names = {k["student_code"]: k["full_name"] for k in known}
    return CourseData(CourseInfo(**course), Gradebook(weights, rows, names))


def save(db: Database, user_id: int, course_id: int, snapshot: Snapshot) -> None:
    """Ghi cả bảng điểm trong một giao dịch: hoặc lưu hết, hoặc không lưu gì."""
    students = snapshot.students
    codes = [s.code for s in students]
    names = [s.name for s in students]
    score_columns = [[s.scores[i] for s in students] for i in range(len(KEYS))]

    with db.transaction() as conn:
        course = conn.execute(
            f"select {_WEIGHTS}, exists ("
            "  select 1 from public.enrollments e"
            f" where e.course_id = c.id and coalesce({_SCORES}) is not null) as has_scores"
            " from public.courses c where c.id = %s and c.user_id = %s for update",
            (course_id, user_id),
        ).fetchone()
        if course is None:
            raise NotFoundError()
        current = tuple(course[f"weight_{key}"] for key in KEYS)
        if course["has_scores"] and current != snapshot.weights:
            raise DatabaseError(
                "Không đổi được trọng số vì môn đã có điểm được lưu. Hãy mở lại môn học."
            )

        conn.execute(
            f"update public.courses set {', '.join(f'weight_{key} = %s' for key in KEYS)}"
            " where id = %s and user_id = %s",
            (*snapshot.weights, course_id, user_id),
        )
        conn.execute(
            "insert into public.students as s (user_id, student_code, full_name)"
            " select %s, t.code, t.name from unnest(%s::text[], %s::text[]) as t (code, name)"
            " on conflict (user_id, student_code) do update"
            " set full_name = excluded.full_name where s.full_name <> excluded.full_name",
            (user_id, codes, names),
        )
        conn.execute(
            "delete from public.enrollments e using public.students s"
            " where s.id = e.student_id and e.course_id = %s and e.user_id = %s"
            " and s.student_code <> all(%s::text[])",
            (course_id, user_id, codes),
        )
        arrays = ", ".join(["%s::numeric[]"] * len(KEYS))
        updates = ", ".join(f"{key} = excluded.{key}" for key in KEYS)
        conn.execute(
            f"insert into public.enrollments (user_id, course_id, student_id, {_SCORES})"
            f" select %s, %s, s.id, {', '.join(f't.{key}' for key in KEYS)}"
            f" from unnest(%s::text[], {arrays}) as t (code, {_SCORES})"
            " join public.students s on s.user_id = %s and s.student_code = t.code"
            f" on conflict (course_id, student_id) do update set {updates}",
            (user_id, course_id, codes, *score_columns, user_id),
        )
