import json
import os
from pathlib import Path
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/calendar",
]


def load_google_credentials():
    """Load Google Service Account or OAuth User credentials from GMAIL_CREDENTIALS_JSON."""
    raw = os.getenv("GMAIL_CREDENTIALS_JSON", "").strip()
    if not raw:
        return None

    try:
        if raw.startswith("{"):
            info = json.loads(raw)
        else:
            p = Path(raw)
            if not p.exists():
                return None
            info = json.loads(p.read_text(encoding="utf-8"))

        if info.get("type") == "service_account":
            return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        return Credentials.from_authorized_user_info(info, scopes=SCOPES)
    except Exception:
        return None
