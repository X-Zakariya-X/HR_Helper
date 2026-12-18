from datetime import datetime, timezone
from app.database import get_db


async def log_audit(
    *,
    actor_id: str,
    actor_email: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    details: dict | None = None,
    status: str = "success",
):
    db = get_db()
    entry = {
        "actor_id": actor_id,
        "actor_email": actor_email,
        "actor_role": actor_role,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "details": details or {},
        "status": status,
        "created_at": datetime.now(timezone.utc),
    }
    await db.audit_logs.insert_one(entry)
