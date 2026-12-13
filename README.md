# Northstar School Management

A student information system for school project demonstrations. Manage student
profiles and guardian contacts, search and filter the directory, and export
filtered records as CSV. Records persist locally in a SQLite database.

## Run

From this folder in PowerShell:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. The database is created automatically
as `school_management/school_records.db`; no sample student personal data is
preloaded.

## Test

```powershell
python -m pytest tests -q
```

The application includes an overview dashboard, student directory with
combined search and grade/status filters, CSV export, validated student create
and edit forms, and confirmed record deletion.
