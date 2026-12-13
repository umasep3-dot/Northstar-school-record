import csv
import io
from datetime import date

import streamlit as st

from student_store import (
    DEFAULT_DB_PATH,
    STATUSES,
    create_student,
    delete_student,
    get_student,
    get_summary,
    initialize_database,
    list_students,
    update_student,
)


st.set_page_config(page_title="Northstar | Student Records", page_icon="S", layout="wide")
initialize_database()

st.markdown(
    """
    <style>
    .stApp { background: #f5f7fb; }
    [data-testid="stSidebar"] { background: #101b35; }
    [data-testid="stSidebar"] * { color: #eef3ff; }
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: white; border: 1px solid #e4e9f2;
        padding: 1rem 1.15rem; border-radius: 12px;
    }
    div[data-testid="stForm"] {
        background: white; border: 1px solid #e4e9f2;
        padding: 1.2rem; border-radius: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("## NORTHSTAR")
    st.caption("STUDENT INFORMATION SYSTEM")
    page = st.radio("Workspace", ("Overview", "Student directory", "Add student"))
    st.divider()
    st.caption("Local records are stored in SQLite.")

st.title("Student records")
st.caption("A clear, secure workspace for managing student information.")


def _date_field(label: str, value: str, key: str) -> date:
    try:
        initial = date.fromisoformat(value) if value else date.today()
    except ValueError:
        initial = date.today()
    return st.date_input(label, value=initial, key=key)


def _student_form(student: dict | None = None, prefix: str = "new") -> dict:
    student = student or {}
    with st.form(f"{prefix}_student_form"):
        st.subheader("Student information")
        left, right = st.columns(2)
        student_id = left.text_input(
            "Student ID *", value=student.get("student_id", ""), placeholder="e.g. STU-2026-001"
        )
        full_name = right.text_input(
            "Full name *", value=student.get("full_name", ""), placeholder="First and last name"
        )
        grade_col, section_col, gender_col = st.columns(3)
        grade = grade_col.text_input("Grade *", value=student.get("grade", ""), placeholder="e.g. 8")
        section = section_col.text_input("Section *", value=student.get("section", ""), placeholder="e.g. A")
        gender = gender_col.selectbox(
            "Gender",
            ("Prefer not to say", "Female", "Male", "Other"),
            index=(
                ("Prefer not to say", "Female", "Male", "Other").index(student["gender"])
                if student.get("gender") in ("Prefer not to say", "Female", "Male", "Other")
                else 0
            ),
        )
        dob_col, enrollment_col, status_col = st.columns(3)
        date_of_birth = _date_field(
            "Date of birth",
            student.get("date_of_birth", ""),
            f"{prefix}_date_of_birth",
        )
        enrollment_date = _date_field(
            "Enrollment date",
            student.get("enrollment_date", ""),
            f"{prefix}_enrollment_date",
        )
        status_value = student.get("status", "Active")
        status = status_col.selectbox(
            "Enrollment status",
            STATUSES,
            index=STATUSES.index(status_value) if status_value in STATUSES else 0,
        )
        st.subheader("Parent / guardian contact")
        guardian_col, phone_col = st.columns(2)
        guardian_name = guardian_col.text_input(
            "Guardian name", value=student.get("guardian_name", "")
        )
        guardian_phone = phone_col.text_input(
            "Guardian phone", value=student.get("guardian_phone", "")
        )
        email = st.text_input("Email address", value=student.get("email", ""))
        address = st.text_area("Home address", value=student.get("address", ""))
        submitted = st.form_submit_button(
            "Save student" if student else "Add student", type="primary", use_container_width=True
        )
    data = {
        "student_id": student_id,
        "full_name": full_name,
        "grade": grade,
        "section": section,
        "date_of_birth": date_of_birth.isoformat(),
        "gender": "" if gender == "Prefer not to say" else gender,
        "guardian_name": guardian_name,
        "guardian_phone": guardian_phone,
        "email": email,
        "enrollment_date": enrollment_date.isoformat(),
        "status": status,
        "address": address,
    }
    return data if submitted else {}


if page == "Overview":
    summary = get_summary()
    metrics = st.columns(3)
    metrics[0].metric("Total students", summary["total"])
    metrics[1].metric("Active students", summary["active"])
    metrics[2].metric("Enrolled in last 30 days", summary["recent"])
    st.subheader("Recently updated records")
    recent = list_students()[:8]
    if recent:
        st.dataframe(
            [
                {
                    "Student ID": item["student_id"],
                    "Name": item["full_name"],
                    "Grade": item["grade"],
                    "Section": item["section"],
                    "Status": item["status"],
                }
                for item in recent
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Your student directory is empty. Add a student to get started.")
    st.caption("Use Student directory in the sidebar to search and manage records.")
elif page == "Add student":
    values = _student_form()
    if values:
        try:
            create_student(values)
            st.success(f"{values['full_name']} was added to the student directory.")
        except ValueError as error:
            st.error(str(error))
elif page == "Student directory":
    records = list_students()
    grades = sorted({record["grade"] for record in records})
    search_col, grade_col, status_col = st.columns((2, 1, 1))
    search = search_col.text_input(
        "Search records", placeholder="Name, student ID, guardian or email"
    )
    grade_filter = grade_col.selectbox("Grade", ("All grades", *grades))
    status_filter = status_col.selectbox("Status", ("All statuses", *STATUSES))
    filtered = list_students(
        search=search,
        grade="" if grade_filter == "All grades" else grade_filter,
        status="" if status_filter == "All statuses" else status_filter,
    )
    st.caption(f"{len(filtered)} student{'s' if len(filtered) != 1 else ''} found")

    if filtered:
        export = io.StringIO()
        writer = csv.DictWriter(
            export,
            fieldnames=(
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
            ),
        )
        writer.writeheader()
        writer.writerows({key: record[key] for key in writer.fieldnames} for record in filtered)
        st.download_button(
            "Export filtered records (CSV)",
            export.getvalue(),
            file_name="student-records.csv",
            mime="text/csv",
        )
        st.dataframe(
            [
                {
                    "Student ID": item["student_id"],
                    "Name": item["full_name"],
                    "Grade": item["grade"],
                    "Section": item["section"],
                    "Guardian": item["guardian_name"],
                    "Email": item["email"],
                    "Status": item["status"],
                }
                for item in filtered
            ],
            use_container_width=True,
            hide_index=True,
        )
        selection = st.selectbox(
            "Select a student to view or edit",
            filtered,
            format_func=lambda item: f"{item['student_id']} · {item['full_name']}",
        )
        selected = get_student(selection["id"])
        if selected:
            with st.expander("Edit student details", expanded=False):
                values = _student_form(selected, prefix=f"edit_{selected['id']}")
                if values:
                    try:
                        update_student(selected["id"], values)
                        st.success("Student details updated.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            with st.expander("Remove student record"):
                st.warning("Deleting a record is permanent.")
                confirm = st.checkbox(
                    f"Confirm removal of {selected['full_name']}",
                    key=f"confirm_delete_{selected['id']}",
                )
                if st.button("Delete student", disabled=not confirm, type="primary"):
                    try:
                        delete_student(selected["id"])
                        st.success("Student record deleted.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
    else:
        st.info("No records match these filters. Add a student or adjust your search.")

st.caption(f"Database: {DEFAULT_DB_PATH.name} · Student information system")
