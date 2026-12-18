from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    serialize_doc,
    verify_password,
)
from app.database import get_db
from app.models import LoginRequest, SetupAccountRequest
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _safe_user(user_doc: dict) -> dict:
    u = serialize_doc(user_doc)
    u.pop("password_hash", None)
    u.pop("setup_token", None)
    u.pop("temp_password_hint", None)
    return u


@router.post("/login")
async def login(payload: LoginRequest):
    db = get_db()
    email = payload.email.strip().lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is disabled. Please contact an administrator.",
        )

    user_id = str(user["_id"])
    token = create_access_token({"sub": user_id, "role": user["role"], "email": user["email"]})

    await log_audit(
        actor_id=user_id,
        actor_email=user["email"],
        actor_role=user["role"],
        action="user_login",
        resource_type="user",
        resource_id=user_id,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _safe_user(user),
    }


@router.get("/me")
async def me(current_user: dict = Depends(get_current_user)):
    u = dict(current_user)
    u.pop("password_hash", None)
    u.pop("setup_token", None)
    u.pop("temp_password_hint", None)
    return u


@router.post("/setup-account")
async def setup_account(payload: SetupAccountRequest):
    db = get_db()
    user = await db.users.find_one({"setup_token": payload.token})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired account setup token.",
        )

    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_hash": hash_password(payload.password),
                "must_change_password": False,
                "setup_token": None,
                "temp_password_hint": None,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    updated = await db.users.find_one({"_id": user["_id"]})
    user_id = str(updated["_id"])
    token = create_access_token({"sub": user_id, "role": updated["role"], "email": updated["email"]})

    await log_audit(
        actor_id=user_id,
        actor_email=updated["email"],
        actor_role=updated["role"],
        action="account_setup_completed",
        resource_type="user",
        resource_id=user_id,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _safe_user(updated),
    }
