import json
import os
from datetime import datetime, timezone
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP

from google_auth_helper import load_google_credentials

mcp = FastMCP("google-sheets-onboarding-mcp")


def _is_live() -> bool:
    sheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "").strip()
    creds = os.getenv("GMAIL_CREDENTIALS_JSON", "").strip()
    demo = os.getenv("DEMO_MODE", "true").lower() == "true"
    return bool(sheet_id) and bool(creds) and not demo


@mcp.tool()
def upsert_onboarding_record(
    employee_email: str,
    name: str,
    department: str,
    designation: str,
    stage: str,
    progress_percent: int,
) -> str:
    """Insert or update an employee onboarding row in Google Sheets."""
    live = _is_live()
    row_values = [employee_email, name, department, designation, stage, f"{progress_percent}%", datetime.now(timezone.utc).isoformat()]

    if live:
        creds = load_google_credentials()
        sheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "").strip()
        if creds and sheet_id:
            try:
                service = build("sheets", "v4", credentials=creds, cache_discovery=False)
                existing = (
                    service.spreadsheets()
                    .values()
                    .get(spreadsheetId=sheet_id, range="A:A")
                    .execute()
                    .get("values", [])
                )
                target_row = None
                for idx, r in enumerate(existing, start=1):
                    if r and r[0].strip().lower() == employee_email.strip().lower():
                        target_row = idx
                        break

                if target_row:
                    service.spreadsheets().values().update(
                        spreadsheetId=sheet_id,
                        range=f"A{target_row}:G{target_row}",
                        valueInputOption="USER_ENTERED",
                        body={"values": [row_values]},
                    ).execute()
                else:
                    service.spreadsheets().values().append(
                        spreadsheetId=sheet_id,
                        range="A:G",
                        valueInputOption="USER_ENTERED",
                        body={"values": [row_values]},
                    ).execute()

                return json.dumps(
                    {
                        "server": "google-sheets-mcp",
                        "action": "upsert_onboarding_record",
                        "employee_email": employee_email,
                        "mode": "live",
                        "synced": True,
                        "simulated": False,
                        "message": f"Synced Google Sheet row for {employee_email} ({stage}, {progress_percent}%)",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                return json.dumps(
                    {
                        "server": "google-sheets-mcp",
                        "action": "upsert_onboarding_record",
                        "employee_email": employee_email,
                        "mode": "error",
                        "synced": False,
                        "simulated": False,
                        "message": f"Google Sheets API error: {exc}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

    return json.dumps(
        {
            "server": "google-sheets-mcp",
            "action": "upsert_onboarding_record",
            "employee_email": employee_email,
            "row": {
                "name": name,
                "department": department,
                "designation": designation,
                "stage": stage,
                "progress_percent": progress_percent,
            },
            "mode": "demo",
            "synced": False,
            "simulated": True,
            "message": f"[DEMO MODE] Simulated Google Sheets sync for {employee_email} ({stage}, {progress_percent}%)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def update_task_summary(
    employee_email: str, completed_tasks: int, pending_tasks: int
) -> str:
    """Update completed and pending task counts in Google Sheets."""
    live = _is_live()
    if live:
        creds = load_google_credentials()
        sheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "").strip()
        if creds and sheet_id:
            try:
                service = build("sheets", "v4", credentials=creds, cache_discovery=False)
                existing = (
                    service.spreadsheets()
                    .values()
                    .get(spreadsheetId=sheet_id, range="A:A")
                    .execute()
                    .get("values", [])
                )
                for idx, r in enumerate(existing, start=1):
                    if r and r[0].strip().lower() == employee_email.strip().lower():
                        service.spreadsheets().values().update(
                            spreadsheetId=sheet_id,
                            range=f"H{idx}:I{idx}",
                            valueInputOption="USER_ENTERED",
                            body={"values": [[completed_tasks, pending_tasks]]},
                        ).execute()
                        break
                return json.dumps(
                    {
                        "server": "google-sheets-mcp",
                        "action": "update_task_summary",
                        "employee_email": employee_email,
                        "completed_tasks": completed_tasks,
                        "pending_tasks": pending_tasks,
                        "mode": "live",
                        "synced": True,
                        "simulated": False,
                        "message": f"Updated Sheets task counts for {employee_email} ({completed_tasks} done, {pending_tasks} pending)",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                return json.dumps(
                    {
                        "server": "google-sheets-mcp",
                        "action": "update_task_summary",
                        "employee_email": employee_email,
                        "mode": "error",
                        "synced": False,
                        "simulated": False,
                        "message": f"Google Sheets API error: {exc}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

    return json.dumps(
        {
            "server": "google-sheets-mcp",
            "action": "update_task_summary",
            "employee_email": employee_email,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "mode": "demo",
            "synced": False,
            "simulated": True,
            "message": f"[DEMO MODE] Simulated Sheets task summary update for {employee_email} ({completed_tasks} done, {pending_tasks} pending)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
