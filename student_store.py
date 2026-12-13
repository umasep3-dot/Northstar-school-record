"""SQLite persistence and validation for student records."""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator


DEFAULT_DB_PATH = Path(__file__).with_name("school_records.db")
STATUSES = ("Active", "Inactive", "Graduated")
DATE_FIELDS = ("date_of_birth", "enrollment_date")
REQUIRED_FIELDS = ("student_id", "full_name", "grade", "section")
FIELDS = (
    "student_id",
    "full_name",
    "grade",
    "section",
    "date_of_birth",
    "gender",
    "guardian_name",
    "guardian_phone",
    "email",
    "enrollment_date",
    "status",
    "address",
)


@contextmanager
def _connect(db_path: str | Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    """Create the student table when it does not already exist."""
    with _connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                grade TEXT NOT NULL,
                section TEXT NOT NULL,
                date_of_birth TEXT NOT NULL DEFAULT '',
                gender TEXT NOT NULL DEFAULT '',
                guardian_name TEXT NOT NULL DEFAULT '',
                guardian_phone TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                enrollment_date TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Active'
                    CHECK (status IN ('Active', 'Inactive', 'Graduated')),
                address TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def _validated_record(record: dict[str, Any]) -> dict[str, str]:
    cleaned = {field: str(record.get(field, "") or "").strip() for field in FIELDS}
    for field in REQUIRED_FIELDS:
        if not cleaned[field]:
            raise ValueError(f"{field.replace('_', ' ').capitalize()} is required.")
    if cleaned["status"] not in STATUSES:
        raise ValueError("Status must be Active, Inactive, or Graduated.")
    for field in DATE_FIELDS:
        value = cleaned[field]
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as error:
                raise ValueError(f"{field.replace('_', ' ').capitalize()} must be a valid date.") from error
    if cleaned["email"] and ("@" not in cleaned["email"] or "." not in cleaned["email"].rsplit("@", 1)[-1]):
        raise ValueError("Enter a valid email address.")
    return cleaned


def create_student(record: dict[str, Any], db_path: str | Path = DEFAULT_DB_PATH) -> int:
    """Insert a student and return its database record ID."""
    cleaned = _validated_record(record)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    columns = ", ".join(FIELDS)
    placeholders = ", ".join("?" for _ in FIELDS)
    try:
        with _connect(db_path) as connection:
            cursor = connection.execute(
                f"INSERT INTO students ({columns}, created_at, updated_at) "
                f"VALUES ({placeholders}, ?, ?)",
                (*[cleaned[field] for field in FIELDS], now, now),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as error:
        if "students.student_id" in str(error):
            raise ValueError("A student with this student ID already exists.") from error
        raise


def update_student(
    record_id: int, record: dict[str, Any], db_path: str | Path = DEFAULT_DB_PATH
) -> None:
    """Update an existing student record."""
    cleaned = _validated_record(record)
    assignments = ", ".join(f"{field} = ?" for field in FIELDS)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        with _connect(db_path) as connection:
            cursor = connection.execute(
                f"UPDATE students SET {assignments}, updated_at = ? WHERE id = ?",
                (*[cleaned[field] for field in FIELDS], now, record_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("The selected student record no longer exists.")
    except sqlite3.IntegrityError as error:
        if "students.student_id" in str(error):
            raise ValueError("A student with this student ID already exists.") from error
        raise


def delete_student(record_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> None:
    """Delete a student record."""
    with _connect(db_path) as connection:
        cursor = connection.execute("DELETE FROM students WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            raise ValueError("The selected student record no longer exists.")


def get_student(record_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Return one student record, or None if it does not exist."""
    with _connect(db_path) as connection:
        row = connection.execute("SELECT * FROM students WHERE id = ?", (record_id,)).fetchone()
    return dict(row) if row else None


def list_students(
    search: str = "",
    grade: str = "",
    status: str = "",
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """List student records with optional search and filters."""
    clauses: list[str] = []
    parameters: list[str] = []
    if search.strip():
        term = f"%{search.strip()}%"
        clauses.append(
            "(student_id LIKE ? OR full_name LIKE ? OR guardian_name LIKE ? OR email LIKE ?)"
        )
        parameters.extend((term, term, term, term))
    if grade:
        clauses.append("grade = ?")
        parameters.append(grade)
    if status:
        clauses.append("status = ?")
        parameters.append(status)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _connect(db_path) as connection:
        rows = connection.execute(
            f"SELECT * FROM students{where} ORDER BY full_name COLLATE NOCASE, student_id",
            parameters,
        ).fetchall()
    return [dict(row) for row in rows]


def get_summary(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, int]:
    """Return total, active, and recently enrolled student counts."""
    with _connect(db_path) as connection:
        rows = connection.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active,
                   SUM(CASE WHEN enrollment_date >= date('now', '-30 days')
                       THEN 1 ELSE 0 END) AS recent
            FROM students
            """
        ).fetchone()
    return {key: int(rows[key] or 0) for key in ("total", "active", "recent")}
