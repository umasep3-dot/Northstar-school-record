import pytest

from student_store import (
    create_student,
    delete_student,
    get_student,
    get_summary,
    initialize_database,
    list_students,
    update_student,
)


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "school.db"
    initialize_database(path)
    return path


def student_record(**overrides):
    record = {
        "student_id": "STU-001",
        "full_name": "Avery Patel",
        "grade": "8",
        "section": "A",
        "date_of_birth": "2012-04-15",
        "gender": "Other",
        "guardian_name": "Sam Patel",
        "guardian_phone": "555-0123",
        "email": "sam@example.edu",
        "enrollment_date": "2026-08-20",
        "status": "Active",
        "address": "10 Main Street",
    }
    return {**record, **overrides}


def test_student_crud_and_summary(db_path):
    record_id = create_student(student_record(), db_path)
    assert get_student(record_id, db_path)["full_name"] == "Avery Patel"
    assert get_summary(db_path)["active"] == 1

    update_student(record_id, student_record(full_name="Avery P."), db_path)
    assert get_student(record_id, db_path)["full_name"] == "Avery P."

    delete_student(record_id, db_path)
    assert get_student(record_id, db_path) is None
    assert get_summary(db_path)["total"] == 0


def test_duplicate_ids_and_invalid_data_are_rejected(db_path):
    create_student(student_record(), db_path)
    with pytest.raises(ValueError, match="already exists"):
        create_student(student_record(), db_path)
    with pytest.raises(ValueError, match="Grade is required"):
        create_student(student_record(grade=""), db_path)
    with pytest.raises(ValueError, match="valid date"):
        create_student(student_record(date_of_birth="not-a-date"), db_path)


def test_search_and_filters_can_be_combined(db_path):
    create_student(student_record(), db_path)
    create_student(
        student_record(
            student_id="STU-002",
            full_name="Jordan Lee",
            grade="9",
            status="Inactive",
        ),
        db_path,
    )

    results = list_students(search="Avery", grade="8", status="Active", db_path=db_path)
    assert [student["student_id"] for student in results] == ["STU-001"]
