"""Tải môn học đã lưu cùng các lần dạy trước của môn đó."""

from app.gradebook.gradebook import StudentRow
from app.gradebook.grading import KEYS
from app.analysis.saved_course import SavedCourse
from app.common.database import Database, NotFoundError

_WEIGHTS = ", ".join(f"c.weight_{key}" for key in KEYS)
_SCORES = ", ".join(f"e.{key}" for key in KEYS)


def load_history(db: Database, user_id: int, course_id: int) -> list[SavedCourse]:
    """Môn đang mở đứng đầu, sau đó là các kỳ trước có cùng mã môn, kỳ gần nhất trước."""
    with db.transaction() as conn:
        courses = conn.execute(
            f"""
            with opened as (
                select c.code, y.start_year, s.number
                from public.courses c
                join public.semesters s on s.id = c.semester_id
                join public.academic_years y on y.id = s.academic_year_id
                where c.id = %(course)s and c.user_id = %(user)s
            )
            select c.id, c.code, c.name, c.credits, y.start_year, s.number as semester, {_WEIGHTS}
            from opened o
            join public.courses c on c.code = o.code and c.user_id = %(user)s
            join public.semesters s on s.id = c.semester_id
            join public.academic_years y on y.id = s.academic_year_id
            where (y.start_year, s.number) <= (o.start_year, o.number)
            order by y.start_year desc, s.number desc
            """,
            {"course": course_id, "user": user_id},
        ).fetchall()
        if not courses:
            raise NotFoundError()
        students = conn.execute(
            f"select e.course_id, s.student_code, s.full_name, {_SCORES}"
            " from public.enrollments e"
            " join public.students s on s.id = e.student_id"
            " where e.course_id = any(%s) and e.user_id = %s"
            " order by s.student_code",
            ([c["id"] for c in courses], user_id),
        ).fetchall()

    rows: dict[int, list[StudentRow]] = {c["id"]: [] for c in courses}
    for student in students:
        rows[student["course_id"]].append(
            StudentRow(
                student["student_code"],
                student["full_name"],
                {key: student[key] for key in KEYS},
            )
        )
    result = []
    for course in courses:
        weights = {key: course.pop(f"weight_{key}") for key in KEYS}
        result.append(SavedCourse(**course, weights=weights, students=rows[course["id"]]))
    return result
