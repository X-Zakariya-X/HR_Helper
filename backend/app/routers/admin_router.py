from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from bson import ObjectId

from app.auth import hash_password, require_roles, serialize_doc
from app.database import get_db
from app.models import (
    AdminUserCreate,
    AdminUserUpdate,
    AISettingsUpdate,
    IntegrationConfigUpdate,
)
from app.services.ai_agent import get_ai_settings
from app.services.audit_service import log_audit
from app.services.mcp_manager import get_integration_settings

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users")
async def list_users(current_user: dict = Depends(require_roles("admin"))):
    db = get_db()
    users = await db.users.find({}).sort("created_at", -1).to_list(length=500)
    out = []
    for u in users:
        s = serialize_doc(u)
        s.pop("password_hash", None)
        s.pop("setup_token", None)
        out.append(s)
    return {"users": out}


@router.post("/users")
async def create_user(
    payload: AdminUserCreate,
    current_user: dict = Depends(require_roles("admin")),
):
    db = get_db()
    email = payload.email.strip().lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="A user with this email already exists")

    default_perms = {
        "admin": ["all_system_access", "manage_users", "manage_integrations", "view_audit_logs"],
        "hr": ["manage_onboarding", "upload_excel", "review_documents", "approve_provisioning"],
        "employee": ["view_own_dashboard", "upload_own_documents", "complete_own_tasks"],
    }

    doc = {
        "name": payload.name.strip(),
        "email": email,
        "password_hash": hash_password(payload.password),
        "role": payload.role,
        "department": payload.department or "General",
        "is_active": True,
        "must_change_password": False,
        "permissions": payload.permissions or default_perms[payload.role],
        "created_at": datetime.now(timezone.utc),
    }
    res = await db.users.insert_one(doc)
    created = await db.users.find_one({"_id": res.inserted_id})

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="admin_user_created",
        resource_type="user",
        resource_id=str(res.inserted_id),
        details={"email": email, "role": payload.role},
    )
    out = serialize_doc(created)
    out.pop("password_hash", None)
    return {"user": out}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: str,
    payload: AdminUserUpdate,
    current_user: dict = Depends(require_roles("admin")),
):
    db = get_db()
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid user ID")

    user = await db.users.find_one({"_id": oid})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.now(timezone.utc)

    await db.users.update_one({"_id": oid}, {"$set": updates})
    updated = await db.users.find_one({"_id": oid})

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="admin_user_updated",
        resource_type="user",
        resource_id=user_id,
        details=updates,
    )

    out = serialize_doc(updated)
    out.pop("password_hash", None)
    return {"user": out}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    current_user: dict = Depends(require_roles("admin")),
):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="You cannot delete your own admin account")

    db = get_db()
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid user ID")

    user = await db.users.find_one({"_id": oid})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Clean up any linked employee onboarding records
    ob = await db.onboarding_requests.find_one({"employee_user_id": user_id})
    if ob:
        ob_id = str(ob["_id"])
        await db.onboarding_tasks.delete_many({"onboarding_id": ob_id})
        await db.documents.delete_many({"onboarding_id": ob_id})
        await db.provisioning_requests.delete_many({"onboarding_id": ob_id})
        await db.induction_events.delete_many({"onboarding_id": ob_id})
        await db.onboarding_requests.delete_one({"_id": ob["_id"]})

    await db.users.delete_one({"_id": oid})

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="admin_user_deleted",
        resource_type="user",
        resource_id=user_id,
        details={"email": user.get("email"), "role": user.get("role")},
    )
    return {"deleted": True, "user_id": user_id}


@router.get("/integrations")
async def get_integrations(current_user: dict = Depends(require_roles("admin"))):
    cfg = await get_integration_settings()
    return {
        "config": cfg,
        "mcp_servers": [
            {"key": "gmail", "name": "Gmail MCP Server", "transport": "stdio (Python MCP SDK)", "enabled": cfg.get("gmail_enabled", True)},
            {"key": "sheets", "name": "Google Sheets MCP Server", "transport": "stdio (Python MCP SDK)", "enabled": cfg.get("sheets_enabled", True)},
            {"key": "calendar", "name": "Google Calendar MCP Server", "transport": "stdio (Python MCP SDK)", "enabled": cfg.get("calendar_enabled", True)},
            {"key": "provisioning", "name": "Account Provisioning MCP Server", "transport": "stdio (Python MCP SDK)", "enabled": cfg.get("provisioning_enabled", True)},
        ],
    }


@router.put("/integrations")
async def update_integrations(
    payload: IntegrationConfigUpdate,
    current_user: dict = Depends(require_roles("admin")),
):
    db = get_db()
    current = await get_integration_settings()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    merged = {**current, **updates}

    await db.system_settings.update_one(
        {"key": "integrations"},
        {"$set": {"key": "integrations", "value": merged, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="admin_integrations_updated",
        resource_type="system_settings",
        resource_id="integrations",
        details=updates,
    )
    return {"config": merged}


@router.get("/ai-settings")
async def get_ai_config(current_user: dict = Depends(require_roles("admin"))):
    return {"settings": await get_ai_settings()}


@router.put("/ai-settings")
async def update_ai_config(
    payload: AISettingsUpdate,
    current_user: dict = Depends(require_roles("admin")),
):
    db = get_db()
    current = await get_ai_settings()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    merged = {**current, **updates}

    await db.system_settings.update_one(
        {"key": "ai_settings"},
        {"$set": {"key": "ai_settings", "value": merged, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="admin_ai_settings_updated",
        resource_type="system_settings",
        resource_id="ai_settings",
        details=updates,
    )
    return {"settings": merged}


@router.get("/audit-logs")
async def get_audit_logs(current_user: dict = Depends(require_roles("admin"))):
    db = get_db()
    logs = await db.audit_logs.find({}).sort("created_at", -1).to_list(length=150)
    mcp_logs = await db.mcp_action_logs.find({}).sort("created_at", -1).to_list(length=100)
    return {
        "audit_logs": [serialize_doc(l) for l in logs],
        "mcp_logs": [serialize_doc(m) for m in mcp_logs],
    }


@router.get("/activity")
async def get_system_activity(current_user: dict = Depends(require_roles("admin"))):
    db = get_db()
    total_users = await db.users.count_documents({})
    active_users = await db.users.count_documents({"is_active": True})
    total_onboarding = await db.onboarding_requests.count_documents({})
    completed_onboarding = await db.onboarding_requests.count_documents({"stage": "Completed"})
    total_mcp_calls = await db.mcp_action_logs.count_documents({})
    recent_obs = await db.onboarding_requests.find({}).sort("updated_at", -1).to_list(length=15)

    return {
        "stats": {
            "total_users": total_users,
            "active_users": active_users,
            "total_onboarding": total_onboarding,
            "completed_onboarding": completed_onboarding,
            "total_mcp_calls": total_mcp_calls,
        },
        "recent_onboarding": [serialize_doc(o) for o in recent_obs],
    }
