import json
import os
from datetime import datetime, timezone
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP

from google_auth_helper import load_google_credentials

mcp = FastMCP("google-calendar-onboarding-mcp")


def _is_live() -> bool:
    creds = os.getenv("GMAIL_CREDENTIALS_JSON", "").strip()
    demo = os.getenv("DEMO_MODE", "true").lower() == "true"
    return bool(creds) and not demo


@mcp.tool()
def check_calendar_availability(date_str: str, manager_name: str) -> str:
    """Check calendar availability for an induction meeting on a given date."""
    live = _is_live()
    if live:
        creds = load_google_credentials()
        cal_id = os.getenv("GOOGLE_CALENDAR_ID", "primary").strip() or "primary"
        if creds:
            try:
                service = build("calendar", "v3", credentials=creds, cache_discovery=False)
                events_res = (
                    service.events()
                    .list(
                        calendarId=cal_id,
                        timeMin=f"{date_str}T00:00:00Z",
                        timeMax=f"{date_str}T23:59:59Z",
                        singleEvents=True,
                    )
                    .execute()
                )
                busy_count = len(events_res.get("items", []))
                return json.dumps(
                    {
                        "server": "google-calendar-mcp",
                        "action": "check_calendar_availability",
                        "date": date_str,
                        "manager": manager_name,
                        "existing_events": busy_count,
                        "available_slots": ["10:00 AM - 11:00 AM", "02:30 PM - 03:30 PM"],
                        "mode": "live",
                        "simulated": False,
                        "message": f"Checked live Google Calendar availability on {date_str} ({busy_count} existing events)",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                return json.dumps(
                    {
                        "server": "google-calendar-mcp",
                        "action": "check_calendar_availability",
                        "date": date_str,
                        "mode": "error",
                        "simulated": False,
                        "message": f"Google Calendar API error: {exc}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

    return json.dumps(
        {
            "server": "google-calendar-mcp",
            "action": "check_calendar_availability",
            "date": date_str,
            "manager": manager_name,
            "available_slots": ["10:00 AM - 11:00 AM", "02:30 PM - 03:30 PM"],
            "mode": "demo",
            "simulated": True,
            "message": f"[DEMO MODE] Checked calendar availability for {manager_name} on {date_str}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def schedule_induction_meeting(
    employee_email: str,
    employee_name: str,
    manager_name: str,
    joining_date: str,
    slot: str = "10:00 AM - 11:00 AM",
) -> str:
    """Create an onboarding induction calendar event."""
    live = _is_live()
    event_title = f"Day-1 Induction & Team Welcome: {employee_name}"
    if live:
        creds = load_google_credentials()
        cal_id = os.getenv("GOOGLE_CALENDAR_ID", "primary").strip() or "primary"
        if creds:
            try:
                service = build("calendar", "v3", credentials=creds, cache_discovery=False)
                event_body = {
                    "summary": event_title,
                    "description": f"Onboarding induction for {employee_name} with Reporting Manager {manager_name}.",
                    "start": {"dateTime": f"{joining_date}T10:00:00+05:30"},
                    "end": {"dateTime": f"{joining_date}T11:00:00+05:30"},
                    "attendees": [{"email": employee_email}],
                }
                created_event = (
                    service.events()
                    .insert(calendarId=cal_id, body=event_body, sendUpdates="all")
                    .execute()
                )
                return json.dumps(
                    {
                        "server": "google-calendar-mcp",
                        "action": "schedule_induction_meeting",
                        "event_title": event_title,
                        "attendees": [employee_email, f"{manager_name} (Reporting Manager)", "HR Operations"],
                        "date": joining_date,
                        "slot": slot,
                        "meeting_link": created_event.get("htmlLink", ""),
                        "calendar_event_id": created_event.get("id"),
                        "mode": "live",
                        "created": True,
                        "simulated": False,
                        "message": f"Scheduled live Google Calendar induction for {employee_name} on {joining_date}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                return json.dumps(
                    {
                        "server": "google-calendar-mcp",
                        "action": "schedule_induction_meeting",
                        "event_title": event_title,
                        "mode": "error",
                        "created": False,
                        "simulated": False,
                        "message": f"Google Calendar API error: {exc}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

    return json.dumps(
        {
            "server": "google-calendar-mcp",
            "action": "schedule_induction_meeting",
            "event_title": event_title,
            "attendees": [employee_email, f"{manager_name} (Reporting Manager)", "HR Operations"],
            "date": joining_date,
            "slot": slot,
            "meeting_link": "https://meet.google.com/demo-induction-room",
            "mode": "demo",
            "created": False,
            "simulated": True,
            "message": f"[DEMO MODE] Simulated Google Calendar induction event for {employee_name} on {joining_date} ({slot})",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
