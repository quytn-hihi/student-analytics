"""Tải mọi sinh viên ở mọi môn của giảng viên, cho trang Tìm kiếm."""

from app.gradebook.grading import KEYS, final_score
from app.search.rules import SearchRow
from app.common.database import Database

_WEIGHTS = ", ".join(f"c.weight_{key}" for key in KEYS)
_SCORES = ", ".join(f"e.{key}" for key in KEYS)


def load_all(db: Database, user_id: int) -> list[SearchRow]:
    """Kỳ mới nhất đứng đầu, rồi theo mã môn và MSSV."""
    with db.transaction() as conn:
        rows = conn.execute(
            "select st.student_code, st.full_name as student_name, c.id as course_id,"
            " c.code as course_code, c.name as course_name, y.start_year, s.number as semester,"
            f" {_WEIGHTS}, {_SCORES}"
            " from public.enrollments e"
            " join public.students st on st.id = e.student_id"
            " join public.courses c on c.id = e.course_id"
            " join public.semesters s on s.id = c.semester_id"
            " join public.academic_years y on y.id = s.academic_year_id"
            " where e.user_id = %s"
            " order by y.start_year desc, s.number desc, c.code, st.student_code",
            (user_id,),
        ).fetchall()
    result = []
    for row in rows:
        weights = {key: row.pop(f"weight_{key}") for key in KEYS}
        scores = {key: row.pop(key) for key in KEYS}
        result.append(SearchRow(**row, total=final_score(scores, weights)))
    return result
