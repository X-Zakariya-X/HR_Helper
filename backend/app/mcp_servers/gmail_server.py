import base64
import json
import os
from datetime import datetime, timezone
from email.message import EmailMessage
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP

from google_auth_helper import load_google_credentials

mcp = FastMCP("gmail-onboarding-mcp")


def _is_live() -> bool:
    creds = os.getenv("GMAIL_CREDENTIALS_JSON", "").strip()
    demo = os.getenv("DEMO_MODE", "true").lower() == "true"
    return bool(creds) and not demo


def _send_or_simulate(action: str, to_email: str, subject: str, body: str) -> str:
    live = _is_live()
    if live:
        creds = load_google_credentials()
        if creds is not None:
            try:
                service = build("gmail", "v1", credentials=creds, cache_discovery=False)
                msg = EmailMessage()
                msg["To"] = to_email
                msg["Subject"] = subject
                msg.set_content(body)
                raw_msg = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
                sent = (
                    service.users()
                    .messages()
                    .send(userId="me", body={"raw": raw_msg})
                    .execute()
                )
                return json.dumps(
                    {
                        "server": "gmail-mcp",
                        "action": action,
                        "to": to_email,
                        "subject": subject,
                        "body_preview": body[:180],
                        "mode": "live",
                        "delivered": True,
                        "simulated": False,
                        "gmail_message_id": sent.get("id"),
                        "message": f"Email sent via Gmail API to {to_email}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                return json.dumps(
                    {
                        "server": "gmail-mcp",
                        "action": action,
                        "to": to_email,
                        "subject": subject,
                        "mode": "error",
                        "delivered": False,
                        "simulated": False,
                        "message": f"Gmail API error: {exc}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

    return json.dumps(
        {
            "server": "gmail-mcp",
            "action": action,
            "to": to_email,
            "subject": subject,
            "body_preview": body[:180],
            "mode": "demo",
            "delivered": False,
            "simulated": True,
            "message": f"[DEMO MODE] Simulated Gmail '{action}' to {to_email}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def send_onboarding_invitation(
    to_email: str,
    candidate_name: str,
    designation: str,
    joining_date: str,
    setup_link: str,
    temp_password: str,
) -> str:
    """Send an onboarding invitation email to a shortlisted candidate."""
    subject = f"Welcome to ACEVECTOR — Onboarding Invitation ({designation})"
    body = (
        f"Hi {candidate_name},\n\n"
        f"Congratulations! You have been selected for {designation} (Joining Date: {joining_date}).\n"
        f"Please activate your onboarding account here: {setup_link}\n"
        f"Or log in with your temporary password: {temp_password}\n\n"
        f"Best regards,\nHR Operations Team"
    )
    return _send_or_simulate("send_onboarding_invitation", to_email, subject, body)


@mcp.tool()
def request_documents(to_email: str, candidate_name: str, required_docs: list[str]) -> str:
    """Send a document submission request email to the onboarding employee."""
    subject = "Action Required: Upload Onboarding Documents"
    body = (
        f"Hi {candidate_name},\n\n"
        f"Please log in to your onboarding portal and upload the following required documents:\n"
        + "\n".join(f"- {d}" for d in required_docs)
    )
    return _send_or_simulate("request_documents", to_email, subject, body)


@mcp.tool()
def send_welcome_email(
    to_email: str, candidate_name: str, corporate_email: str, induction_time: str
) -> str:
    """Send final welcome email with corporate email and induction details."""
    subject = "Welcome Aboard! Your Induction & Account Details"
    body = (
        f"Hi {candidate_name},\n\n"
        f"Your corporate email request ({corporate_email}) is being processed.\n"
        f"Your Day-1 Induction session is scheduled for: {induction_time}.\n"
    )
    return _send_or_simulate("send_welcome_email", to_email, subject, body)


@mcp.tool()
def send_automated_reminder(
    to_email: str, candidate_name: str, pending_items: list[str]
) -> str:
    """Send an automated reminder for incomplete onboarding tasks or documents."""
    subject = "Reminder: Pending Onboarding Actions"
    body = (
        f"Hi {candidate_name},\n\n"
        f"You have pending onboarding items:\n"
        + "\n".join(f"- {item}" for item in pending_items)
    )
    return _send_or_simulate("send_automated_reminder", to_email, subject, body)


@mcp.tool()
def notify_hr_pending_verification(
    hr_email: str, employee_name: str, document_type: str, reason: str
) -> str:
    """Notify HR about a document flagged for manual review."""
    subject = f"HR Review Required: {employee_name} — {document_type}"
    body = f"AI flagged {document_type} for {employee_name}: {reason}"
    return _send_or_simulate("notify_hr_pending_verification", hr_email, subject, body)


if __name__ == "__main__":
    mcp.run(transport="stdio")
