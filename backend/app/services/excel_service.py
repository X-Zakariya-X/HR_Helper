import io
import re
from typing import Any
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill

from app.database import get_db

REQUIRED_COLUMNS = [
    "Name",
    "Personal Email",
    "Department",
    "Designation",
    "Selection Status",
    "Joining Date",
    "Stipend / Salary",
    "Reporting Manager",
]

SHORTLISTED_STATUSES = {
    "shortlisted",
    "selected",
    "final selected",
    "finally selected",
    "offer accepted",
    "hired",
}

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _normalize_col(col: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(col).strip().lower())


COLUMN_ALIASES = {
    "name": "Name",
    "employeename": "Name",
    "candidatename": "Name",
    "personalemail": "Personal Email",
    "email": "Personal Email",
    "emailaddress": "Personal Email",
    "department": "Department",
    "dept": "Department",
    "designation": "Designation",
    "role": "Designation",
    "position": "Designation",
    "selectionstatus": "Selection Status",
    "status": "Selection Status",
    "joiningdate": "Joining Date",
    "doj": "Joining Date",
    "stipendsalary": "Stipend / Salary",
    "stipend": "Stipend / Salary",
    "salary": "Stipend / Salary",
    "compensation": "Stipend / Salary",
    "reportingmanager": "Reporting Manager",
    "manager": "Reporting Manager",
}


def _clean_cell(val: Any) -> str:
    if pd.isna(val) or val is None:
        return ""
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    if s.endswith(" 00:00:00"):
        s = s.replace(" 00:00:00", "")
    return s


async def parse_and_validate_excel(file_bytes: bytes) -> dict:
    try:
        df = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl")
    except Exception as exc:
        raise ValueError(f"Unable to read Excel file: {exc}") from exc

    if df.empty:
        raise ValueError("Uploaded Excel file contains no rows.")

    rename_map = {}
    for col in df.columns:
        norm = _normalize_col(col)
        if norm in COLUMN_ALIASES:
            rename_map[col] = COLUMN_ALIASES[norm]

    df = df.rename(columns=rename_map)

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required columns: {', '.join(missing_cols)}. Expected: {', '.join(REQUIRED_COLUMNS)}"
        )

    db = get_db()
    existing_emails = set()
    async for doc in db.onboarding_requests.find({}, {"personal_email": 1}):
        if doc.get("personal_email"):
            existing_emails.add(doc["personal_email"].strip().lower())
    async for u in db.users.find({}, {"email": 1}):
        if u.get("email"):
            existing_emails.add(u["email"].strip().lower())

    seen_in_file = set()
    valid_shortlisted = []
    already_onboarded = []
    not_shortlisted = []
    invalid_or_duplicate = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # Excel 1-indexed + header row
        record = {
            "row_number": row_num,
            "name": _clean_cell(row.get("Name")),
            "personal_email": _clean_cell(row.get("Personal Email")).lower(),
            "department": _clean_cell(row.get("Department")),
            "designation": _clean_cell(row.get("Designation")),
            "selection_status": _clean_cell(row.get("Selection Status")),
            "joining_date": _clean_cell(row.get("Joining Date")),
            "stipend_salary": _clean_cell(row.get("Stipend / Salary")),
            "reporting_manager": _clean_cell(row.get("Reporting Manager")),
        }

        errors = []
        if not record["name"]:
            errors.append("Missing Name")
        if not record["personal_email"] or not EMAIL_REGEX.match(record["personal_email"]):
            errors.append("Invalid or missing Personal Email")
        if not record["department"]:
            errors.append("Missing Department")
        if not record["designation"]:
            errors.append("Missing Designation")
        if not record["joining_date"]:
            errors.append("Missing Joining Date")

        email = record["personal_email"]
        is_existing = False
        if email:
            if email in seen_in_file:
                errors.append("Duplicate email within uploaded Excel sheet")
            elif email in existing_emails:
                is_existing = True
            seen_in_file.add(email)

        if errors:
            invalid_or_duplicate.append({**record, "reasons": errors})
            continue

        if is_existing:
            already_onboarded.append(
                {
                    **record,
                    "reasons": ["Already onboarded / exists in system (skipped)"],
                }
            )
            continue

        status_norm = record["selection_status"].strip().lower()
        if status_norm not in SHORTLISTED_STATUSES:
            not_shortlisted.append(
                {
                    **record,
                    "reasons": [
                        f"Selection Status '{record['selection_status'] or 'Empty'}' is not shortlisted/final selected"
                    ],
                }
            )
            continue

        valid_shortlisted.append(record)

    return {
        "total_rows": len(df),
        "valid_shortlisted": valid_shortlisted,
        "already_onboarded": already_onboarded,
        "not_shortlisted": not_shortlisted,
        "invalid_or_duplicate": invalid_or_duplicate,
    }


def generate_sample_excel_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Shortlisted Candidates"

    ws.append(REQUIRED_COLUMNS)
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    sample_rows = [
        ["Aarav Sharma", "aarav.sharma@example.com", "Engineering", "Backend Developer", "Final Selected", "2027-01-10", "45,000 INR/month", "Vikram Mehta"],
        ["Priya Nair", "priya.nair@example.com", "Human Resources", "HR Associate", "Shortlisted", "2027-01-10", "35,000 INR/month", "Sneha Kapoor"],
        ["Rohan Verma", "rohan.verma@example.com", "Engineering", "Frontend Developer", "Finally Selected", "2027-01-15", "42,000 INR/month", "Vikram Mehta"],
        ["Ananya Iyer", "ananya.iyer@example.com", "Product Design", "UI/UX Designer", "Shortlisted", "2027-01-15", "40,000 INR/month", "Karan Joshi"],
        ["Kabir Patel", "kabir.patel@example.com", "Data Science", "Data Analyst", "Selected", "2027-01-20", "48,000 INR/month", "Meera Rao"],
        ["Neha Gupta", "neha.gupta@example.com", "Marketing", "Growth Intern", "Waitlisted", "2027-01-20", "25,000 INR/month", "Ritu Sen"],
        ["Duplicate Test", "aarav.sharma@example.com", "Engineering", "QA Engineer", "Shortlisted", "2027-01-25", "38,000 INR/month", "Vikram Mehta"],
    ]
    for r in sample_rows:
        ws.append(r)

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 16)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
