"""Kiểm thử với PostgreSQL thật.

Chỉ chạy khi có biến môi trường TEST_DATABASE_URL trỏ tới một cơ sở dữ liệu
dùng riêng cho kiểm thử. Không dùng DATABASE_URL của ứng dụng.
"""

import os
import uuid

import psycopg
import pytest

from app.accounts.rules import LoginError
from app.common.validation import FormError
from app.accounts import queries as account_queries
from app.common.database import Database, DatabaseError
from app.common.database_setup import apply_schema

URL = os.environ.get("TEST_DATABASE_URL")
needs_database = pytest.mark.skipif(not URL, reason="chưa đặt TEST_DATABASE_URL")


@pytest.fixture(scope="module")
def db():
    with psycopg.connect(URL) as conn:
        apply_schema(conn)
        apply_schema(conn)  # chạy lại không lỗi
    database = Database(lambda: URL)
    yield database
    database.close()


@pytest.fixture
def make_user(db):
    ids = []

    def make(password="matkhau123"):
        name = "t" + uuid.uuid4().hex[:12]
        user = account_queries.register(db, "Giảng Viên", "gv@truong.edu.vn", name, password, password)
        ids.append(user.id)
        return user

    yield make
    with db.transaction() as conn:
        conn.execute("delete from public.users where id = any(%s)", (ids,))


def add_course(conn, user_id, start_year=2025, code="IT01"):
    year = conn.execute(
        "insert into public.academic_years (user_id, start_year) values (%s, %s) returning id",
        (user_id, start_year),
    ).fetchone()["id"]
    semester = conn.execute(
        "insert into public.semesters (user_id, academic_year_id, number)"
        " values (%s, %s, 1) returning id",
        (user_id, year),
    ).fetchone()["id"]
    course = conn.execute(
        "insert into public.courses (user_id, semester_id, code, name, credits)"
        " values (%s, %s, %s, 'Môn', 3) returning id",
        (user_id, semester, code),
    ).fetchone()["id"]
    return year, course


def add_student(conn, user_id, code="23NS083"):
    return conn.execute(
        "insert into public.students (user_id, student_code, full_name)"
        " values (%s, %s, 'Sinh Viên') returning id",
        (user_id, code),
    ).fetchone()["id"]


def enroll(conn, user_id, course, student, midterm=None):
    conn.execute(
        "insert into public.enrollments (user_id, course_id, student_id, midterm)"
        " values (%s, %s, %s, %s)",
        (user_id, course, student, midterm),
    )


@needs_database
def test_register_then_login(db, make_user):
    user = make_user()
    assert account_queries.login(db, f" {user.username.upper()} ", "matkhau123") == user


@needs_database
def test_password_is_hashed(db, make_user):
    user = make_user()
    with db.transaction() as conn:
        row = conn.execute(
            "select password_hash from public.users where id = %s", (user.id,)
        ).fetchone()
    assert row["password_hash"].startswith("$argon2id$")


@needs_database
def test_duplicate_username(db, make_user):
    user = make_user()
    with pytest.raises(FormError) as error:
        account_queries.register(
            db, "Khác", "b@truong.edu.vn", user.username.upper(), "matkhau123", "matkhau123"
        )
    assert list(error.value.errors) == ["username"]


@needs_database
def test_wrong_login(db, make_user):
    user = make_user()
    for username, password in ((user.username, "saimatkhau"), ("khongtontai", "matkhau123")):
        with pytest.raises(LoginError, match="không đúng"):
            account_queries.login(db, username, password)


@needs_database
def test_username_is_not_interpreted_as_sql(db):
    with pytest.raises(LoginError):
        account_queries.login(db, "' or 1=1 --", "x")


@needs_database
def test_update_profile_changes_only_own_row(db, make_user):
    mine, other = make_user(), make_user()
    updated = account_queries.update_profile(db, mine.id, " Trần  B ", "b@truong.edu.vn", "CNTT")
    assert (updated.full_name, updated.email, updated.department) == (
        "Trần B", "b@truong.edu.vn", "CNTT",
    )
    assert account_queries.login(db, other.username, "matkhau123") == other


@needs_database
def test_change_password(db, make_user):
    user = make_user()
    with pytest.raises(FormError) as error:
        account_queries.change_password(db, user.id, "sai", "matkhaumoi", "matkhaumoi")
    assert list(error.value.errors) == ["current"]
    account_queries.change_password(db, user.id, "matkhau123", "matkhaumoi", "matkhaumoi")
    with pytest.raises(LoginError):
        account_queries.login(db, user.username, "matkhau123")
    assert account_queries.login(db, user.username, "matkhaumoi").id == user.id


@needs_database
def test_cannot_attach_to_another_teachers_data(db, make_user):
    mine, other = make_user(), make_user()
    with db.transaction() as conn:
        _, other_course = add_course(conn, other.id)
        student = add_student(conn, mine.id)
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with db.transaction() as conn:
            enroll(conn, mine.id, other_course, student)


@needs_database
@pytest.mark.parametrize("score", ["10.1", "-0.1"])
def test_score_out_of_range(db, make_user, score):
    user = make_user()
    with pytest.raises((psycopg.errors.CheckViolation, psycopg.errors.NumericValueOutOfRange)):
        with db.transaction() as conn:
            _, course = add_course(conn, user.id)
            enroll(conn, user.id, course, add_student(conn, user.id), score)


@needs_database
def test_weights_must_total_100(db, make_user):
    user = make_user()
    with pytest.raises(psycopg.errors.CheckViolation):
        with db.transaction() as conn:
            _, course = add_course(conn, user.id)
            conn.execute(
                "update public.courses set weight_final = 40 where id = %s", (course,)
            )


@needs_database
def test_deleting_year_cascades(db, make_user):
    """Xóa năm học thì mất kỳ, môn, điểm; sinh viên còn học môn khác thì giữ lại."""
    user = make_user()
    with db.transaction() as conn:
        year, course = add_course(conn, user.id, 2025)
        _, other_course = add_course(conn, user.id, 2026)
        only_here = add_student(conn, user.id, "23NS001")
        both = add_student(conn, user.id, "23NS002")
        enroll(conn, user.id, course, only_here)
        enroll(conn, user.id, course, both)
        enroll(conn, user.id, other_course, both)
        conn.execute("delete from public.academic_years where id = %s", (year,))
        codes = conn.execute(
            "select student_code from public.students where user_id = %s", (user.id,)
        ).fetchall()
        courses = conn.execute(
            "select id from public.courses where user_id = %s", (user.id,)
        ).fetchall()
    assert [c["student_code"] for c in codes] == ["23NS002"]
    assert [c["id"] for c in courses] == [other_course]


def test_unreachable_server_gives_readable_error():
    database = Database(lambda: "postgresql://u:p@127.0.0.1:1/x")
    with pytest.raises(DatabaseError, match="Không kết nối được"):
        database.open()


def test_bad_url_gives_readable_error():
    database = Database(lambda: "postgresql://u:p@host:abc:1/x?nope=1")
    with pytest.raises(DatabaseError):
        database.open()
