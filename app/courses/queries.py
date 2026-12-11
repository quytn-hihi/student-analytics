"""Truy vấn năm học, học kỳ và môn học của một giảng viên.

Mọi câu lệnh đều lọc theo user_id.
"""

from typing import NamedTuple

from psycopg.errors import ForeignKeyViolation, UniqueViolation

from app.courses.rules import (
    SEMESTERS,
    AcademicYear,
    Course,
    check_code,
    check_credits,
    check_name,
    format_year,
    normalize_code,
    parse_year,
)
from app.common.validation import FormError, normalize_spaces, raise_if_invalid
from app.common.database import Database, NotFoundError


class Usage(NamedTuple):
    """Những gì sẽ mất theo khi xóa."""

    courses: int
    students: int


def list_years(db: Database, user_id: int) -> list[AcademicYear]:
    """Các năm học kèm hai học kỳ, năm mới nhất đứng đầu."""
    with db.transaction() as conn:
        rows = conn.execute(
            "select y.id, y.start_year, s.id as semester_id, s.number"
            " from public.academic_years y"
            " join public.semesters s on s.academic_year_id = y.id"
            " where y.user_id = %s"
            " order by y.start_year desc, s.number",
            (user_id,),
        ).fetchall()
    years: dict[int, AcademicYear] = {}
    for row in rows:
        year = years.setdefault(row["id"], AcademicYear(row["id"], row["start_year"]))
        year.semesters[row["number"]] = row["semester_id"]
    return list(years.values())


def add_year(db: Database, user_id: int, text: str) -> int:
    """Thêm năm học cùng hai học kỳ, trả về id năm học."""
    start_year = parse_year(text)
    try:
        with db.transaction() as conn:
            year_id = conn.execute(
                "insert into public.academic_years (user_id, start_year)"
                " values (%s, %s) returning id",
                (user_id, start_year),
            ).fetchone()["id"]
            for number in SEMESTERS:
                conn.execute(
                    "insert into public.semesters (user_id, academic_year_id, number)"
                    " values (%s, %s, %s)",
                    (user_id, year_id, number),
                )
    except UniqueViolation as error:
        raise _duplicate_year(start_year) from error
    return year_id


def update_year(db: Database, user_id: int, year_id: int, text: str) -> int:
    start_year = parse_year(text)
    try:
        with db.transaction() as conn:
            row = conn.execute(
                "update public.academic_years set start_year = %s"
                " where id = %s and user_id = %s returning id",
                (start_year, year_id, user_id),
            ).fetchone()
    except UniqueViolation as error:
        raise _duplicate_year(start_year) from error
    if row is None:
        raise NotFoundError()
    return year_id


def _duplicate_year(start_year: int) -> FormError:
    return FormError({"year": f"Đã có năm học {format_year(start_year)}."})


def year_usage(db: Database, user_id: int, year_id: int) -> Usage:
    with db.transaction() as conn:
        row = conn.execute(
            "select count(distinct c.id) as courses,"
            " count(distinct e.student_id) as students"
            " from public.semesters s"
            " left join public.courses c on c.semester_id = s.id"
            " left join public.enrollments e on e.course_id = c.id"
            " where s.academic_year_id = %s and s.user_id = %s",
            (year_id, user_id),
        ).fetchone()
    return Usage(**row)


def delete_year(db: Database, user_id: int, year_id: int) -> None:
    """Xóa năm học; kỳ, môn, sinh viên và điểm bị xóa theo."""
    with db.transaction() as conn:
        conn.execute(
            "delete from public.academic_years where id = %s and user_id = %s",
            (year_id, user_id),
        )


def list_courses(db: Database, user_id: int, semester_id: int) -> list[Course]:
    with db.transaction() as conn:
        rows = conn.execute(
            "select c.id, c.semester_id, c.code, c.name, c.credits,"
            " (select count(*) from public.enrollments e where e.course_id = c.id)"
            " as student_count"
            " from public.courses c"
            " where c.semester_id = %s and c.user_id = %s"
            " order by c.code",
            (semester_id, user_id),
        ).fetchall()
    return [Course(**row) for row in rows]


def save_course(
    db: Database,
    user_id: int,
    course_id: int | None,
    semester_id: int,
    code: str,
    name: str,
    credits: str,
) -> int:
    """Thêm môn (course_id là None) hoặc sửa môn, trả về id môn."""
    code = normalize_code(code)
    name = normalize_spaces(name)
    raise_if_invalid(code=check_code(code), name=check_name(name), credits=check_credits(credits))
    values = (semester_id, code, name, int(credits))
    try:
        with db.transaction() as conn:
            if course_id is None:
                row = conn.execute(
                    "insert into public.courses (semester_id, code, name, credits, user_id)"
                    " values (%s, %s, %s, %s, %s) returning id",
                    (*values, user_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "update public.courses"
                    " set semester_id = %s, code = %s, name = %s, credits = %s"
                    " where id = %s and user_id = %s returning id",
                    (*values, course_id, user_id),
                ).fetchone()
    except UniqueViolation as error:
        raise FormError({"code": "Mã này đã có trong học kỳ."}) from error
    except ForeignKeyViolation as error:
        # Học kỳ đã bị xóa, hoặc không thuộc giảng viên này
        raise NotFoundError() from error
    if row is None:
        raise NotFoundError()
    return row["id"]


def course_student_count(db: Database, user_id: int, course_id: int) -> int:
    with db.transaction() as conn:
        return conn.execute(
            "select count(*) as n from public.enrollments"
            " where course_id = %s and user_id = %s",
            (course_id, user_id),
        ).fetchone()["n"]


def delete_course(db: Database, user_id: int, course_id: int) -> None:
    """Xóa môn; danh sách sinh viên và điểm của môn bị xóa theo."""
    with db.transaction() as conn:
        conn.execute(
            "delete from public.courses where id = %s and user_id = %s",
            (course_id, user_id),
        )
