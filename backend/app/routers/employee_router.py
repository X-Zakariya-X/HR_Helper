from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from bson import ObjectId

from app.auth import require_roles, serialize_doc
from app.database import get_db
from app.models import AssistantChatRequest
from app.services.assistant_service import (
    answer_employee_question,
    build_personalized_summary,
    get_employee_context,
)
from app.services.audit_service import log_audit
from app.services.onboarding_engine import process_document_upload, recalculate_progress

router = APIRouter(prefix="/api/employee", tags=["employee"])


async def _get_own_onboarding(user_id: str) -> dict:
    db = get_db()
    ob = await db.onboarding_requests.find_one({"employee_user_id": user_id})
    if not ob:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No onboarding record found for your account.",
        )
    return ob


@router.get("/dashboard")
async def employee_dashboard(current_user: dict = Depends(require_roles("employee"))):
    db = get_db()
    ob = await _get_own_onboarding(current_user["id"])
    onboarding_id = str(ob["_id"])

    tasks = (
        await db.onboarding_tasks.find({"onboarding_id": onboarding_id})
        .sort("order", 1)
        .to_list(length=100)
    )
    docs = await db.documents.find({"onboarding_id": onboarding_id}).to_list(length=50)
    provs = await db.provisioning_requests.find({"onboarding_id": onboarding_id}).to_list(length=50)
    inductions = await db.induction_events.find({"onboarding_id": onboarding_id}).to_list(length=10)

    return {
        "onboarding": serialize_doc(ob),
        "tasks": [serialize_doc(t) for t in tasks],
        "documents": [serialize_doc(d) for d in docs],
        "provisioning_requests": [serialize_doc(p) for p in provs],
        "induction_events": [serialize_doc(i) for i in inductions],
    }


@router.post("/tasks/{task_id}/complete")
async def complete_task(
    task_id: str,
    current_user: dict = Depends(require_roles("employee")),
):
    db = get_db()
    try:
        oid = ObjectId(task_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid task ID")

    task = await db.onboarding_tasks.find_one({"_id": oid})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("employee_user_id") != current_user["id"]:
        raise HTTPException(status_code=403, detail="You can only update your own tasks")

    await db.onboarding_tasks.update_one(
        {"_id": oid},
        {"$set": {"status": "Completed", "completed_at": datetime.now(timezone.utc)}},
    )

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="task_completed",
        resource_type="onboarding_task",
        resource_id=task_id,
        details={"title": task.get("title")},
    )

    updated_ob = await recalculate_progress(task["onboarding_id"])
    return {"status": "Completed", "onboarding": updated_ob}


@router.post("/documents/upload")
async def upload_document(
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles("employee")),
):
    ob = await _get_own_onboarding(current_user["id"])
    onboarding_id = str(ob["_id"])
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        updated_doc = await process_document_upload(
            onboarding_id=onboarding_id,
            doc_type=doc_type,
            filename=file.filename or "document.pdf",
            content=content,
            actor=current_user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"document": updated_doc}


@router.get("/documents/{doc_id}/download")
async def download_own_document(
    doc_id: str,
    current_user: dict = Depends(require_roles("employee")),
):
    db = get_db()
    try:
        oid = ObjectId(doc_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    doc = await db.documents.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.get("employee_user_id") != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied to another employee's document")
    if not doc.get("file_path") or not Path(doc["file_path"]).exists():
        raise HTTPException(status_code=404, detail="File not found on server")

    return FileResponse(path=doc["file_path"], filename=doc.get("filename") or "document")


@router.get("/assistant/summary")
async def assistant_summary(current_user: dict = Depends(require_roles("employee"))):
    ctx = await get_employee_context(current_user["id"])
    if not ctx:
        raise HTTPException(status_code=404, detail="Onboarding record not found")
    return build_personalized_summary(ctx)


@router.get("/assistant/history")
async def assistant_history(current_user: dict = Depends(require_roles("employee"))):
    db = get_db()
    msgs = (
        await db.assistant_messages.find({"employee_user_id": current_user["id"]})
        .sort("created_at", 1)
        .to_list(length=100)
    )
    return {"messages": [serialize_doc(m) for m in msgs]}


@router.post("/assistant/chat")
async def assistant_chat(
    payload: AssistantChatRequest,
    current_user: dict = Depends(require_roles("employee")),
):
    db = get_db()
    ctx = await get_employee_context(current_user["id"])
    if not ctx:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    history = (
        await db.assistant_messages.find({"employee_user_id": current_user["id"]})
        .sort("created_at", 1)
        .to_list(length=50)
    )

    user_msg = {
        "employee_user_id": current_user["id"],
        "role": "user",
        "content": payload.message.strip(),
        "quick_actions": [],
        "created_at": datetime.now(timezone.utc),
    }
    await db.assistant_messages.insert_one(user_msg)

    result = await answer_employee_question(ctx, payload.message.strip(), history)

    assistant_msg = {
        "employee_user_id": current_user["id"],
        "role": "assistant",
        "content": result["reply"],
        "quick_actions": result.get("quick_actions", []),
        "created_at": datetime.now(timezone.utc),
    }
    res = await db.assistant_messages.insert_one(assistant_msg)
    assistant_msg["_id"] = res.inserted_id

    return {
        "reply": result["reply"],
        "quick_actions": result.get("quick_actions", []),
        "message": serialize_doc(assistant_msg),
    }
