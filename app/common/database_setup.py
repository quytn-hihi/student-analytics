"""Kiểm tra kết nối và tạo các bảng còn thiếu: python -m app.common.database_setup"""

import sys
from pathlib import Path

import psycopg
from psycopg import sql

from app.common.config import ConfigError, get_database_url
from app.common.database import connection_options, explain

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
TABLES = ["users", "academic_years", "semesters", "courses", "students", "enrollments"]


def apply_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        url = get_database_url()
        with psycopg.connect(url, **connection_options(url)) as conn:
            print("Kết nối thành công.")
            apply_schema(conn)
            for table in TABLES:
                count = conn.execute(
                    sql.SQL("select count(*) as n from public.{}").format(
                        sql.Identifier(table)
                    )
                ).fetchone()["n"]
                print(f"  {table:<16}{count:>6} dòng")
    except ConfigError as error:
        print(error)
        return 1
    except psycopg.OperationalError as error:
        print(explain(error))
        print(f"Chi tiết: {error}")
        return 1
    except psycopg.ProgrammingError as error:
        print(f"Lỗi khi tạo bảng hoặc đọc DATABASE_URL: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
