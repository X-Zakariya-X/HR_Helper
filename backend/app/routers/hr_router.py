from datetime import datetime, timezone
from pathlib import Path
import shutil
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from bson import ObjectId

from app.config import settings

from app.auth import require_roles, serialize_doc
from app.database import get_db
from app.models import (
    DocumentReviewRequest,
    ExcelConfirmRequest,
    ManualEmployeeCreate,
    ProvisioningActionRequest,
)
from app.services.audit_service import log_audit
from app.services.excel_service import (
    generate_sample_excel_bytes,
    parse_and_validate_excel,
)
from app.services.mcp_manager import call_mcp_tool
from app.services.onboarding_engine import (
    execute_provisioning_action,
    initiate_onboarding,
    recalculate_progress,
    schedule_induction_for_employee,
)

router = APIRouter(prefix="/api/hr", tags=["hr"])


@router.get("/analytics")
async def hr_analytics(current_user: dict = Depends(require_roles("hr", "admin"))):
    db = get_db()
    all_obs = await db.onboarding_requests.find({}).to_list(length=500)
    total = len(all_obs)
    completed = sum(1 for o in all_obs if o.get("stage") == "Completed")
    active = total - completed

    pending_docs = await db.documents.count_documents(
        {"status": {"$in": ["Requires HR Review", "Submitted", "AI Verification"]}}
    )
    pending_approvals = await db.provisioning_requests.count_documents(
        {"status": "Pending Approval"}
    )

    stages = {}
    for o in all_obs:
        s = o.get("stage", "Unknown")
        stages[s] = stages.get(s, 0) + 1

    return {
        "total_employees": total,
        "active_onboarding": active,
        "pending_documents": pending_docs,
        "pending_approvals": pending_approvals,
        "completed_onboarding": completed,
        "stage_breakdown": stages,
    }


@router.get("/employees")
async def list_employees(current_user: dict = Depends(require_roles("hr", "admin"))):
    db = get_db()
    obs = await db.onboarding_requests.find({}).sort("created_at", -1).to_list(length=500)
    results = []
    for ob in obs:
        ob_id = str(ob["_id"])
        tasks = await db.onboarding_tasks.find({"onboarding_id": ob_id}).to_list(length=100)
        docs = await db.documents.find({"onboarding_id": ob_id}).to_list(length=50)
        provs = await db.provisioning_requests.find({"onboarding_id": ob_id}).to_list(length=50)

        req_docs = [d for d in docs if d.get("required", True)]
        verified_docs = sum(1 for d in req_docs if d.get("status") == "Verified")
        flagged_docs = sum(1 for d in docs if d.get("status") == "Requires HR Review")
        pending_prov = sum(1 for p in provs if p.get("status") == "Pending Approval")
        completed_tasks = sum(1 for t in tasks if t.get("status") == "Completed")

        item = serialize_doc(ob)
        item["summary"] = {
            "tasks_completed": completed_tasks,
            "tasks_total": len(tasks),
            "docs_verified": verified_docs,
            "docs_required": len(req_docs),
            "docs_flagged": flagged_docs,
            "pending_provisioning": pending_prov,
        }
        results.append(item)
    return {"employees": results}


@router.get("/employees/{onboarding_id}")
async def get_employee_detail(
    onboarding_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    db = get_db()
    try:
        oid = ObjectId(onboarding_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid onboarding ID")

    ob = await db.onboarding_requests.find_one({"_id": oid})
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    tasks = (
        await db.onboarding_tasks.find({"onboarding_id": onboarding_id})
        .sort("order", 1)
        .to_list(length=100)
    )
    docs = await db.documents.find({"onboarding_id": onboarding_id}).to_list(length=50)
    provs = await db.provisioning_requests.find({"onboarding_id": onboarding_id}).to_list(length=50)
    inductions = await db.induction_events.find({"onboarding_id": onboarding_id}).to_list(length=10)
    mcp_logs = (
        await db.mcp_action_logs.find({"onboarding_id": onboarding_id})
        .sort("created_at", -1)
        .to_list(length=50)
    )
    user_rec = await db.users.find_one({"_id": ObjectId(ob["employee_user_id"])})

    ob_data = serialize_doc(ob)
    if user_rec and user_rec.get("temp_password_hint"):
        ob_data["demo_temp_password"] = user_rec["temp_password_hint"]
    if user_rec and user_rec.get("setup_token"):
        ob_data["demo_setup_token"] = user_rec["setup_token"]

    return {
        "onboarding": ob_data,
        "tasks": [serialize_doc(t) for t in tasks],
        "documents": [serialize_doc(d) for d in docs],
        "provisioning_requests": [serialize_doc(p) for p in provs],
        "induction_events": [serialize_doc(i) for i in inductions],
        "mcp_logs": [serialize_doc(m) for m in mcp_logs],
    }


@router.get("/excel/template")
async def download_excel_template(current_user: dict = Depends(require_roles("hr", "admin"))):
    data = generate_sample_excel_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="sample_candidates.xlsx"'},
    )


@router.post("/excel/preview")
async def preview_excel_upload(
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded Excel file is empty")
    try:
        preview = await parse_and_validate_excel(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return preview


@router.post("/excel/confirm")
async def confirm_excel_upload(
    payload: ExcelConfirmRequest,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    created = []
    errors = []
    for c in payload.candidates:
        try:
            ob = await initiate_onboarding(
                c.model_dump(),
                actor=current_user,
                source="excel_bulk",
            )
            created.append(ob)
        except Exception as exc:
            errors.append({"email": c.personal_email, "error": str(exc)})

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="excel_bulk_onboarding_confirmed",
        resource_type="onboarding_batch",
        details={"created_count": len(created), "error_count": len(errors)},
    )
    return {"created": created, "errors": errors}


@router.post("/employees")
async def create_manual_employee(
    payload: ManualEmployeeCreate,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    try:
        ob = await initiate_onboarding(
            payload.model_dump(),
            actor=current_user,
            source="manual",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"onboarding": ob}


@router.post("/documents/{doc_id}/review")
async def review_document(
    doc_id: str,
    payload: DocumentReviewRequest,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    db = get_db()
    try:
        oid = ObjectId(doc_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    doc = await db.documents.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    await db.documents.update_one(
        {"_id": oid},
        {
            "$set": {
                "status": payload.status,
                "hr_notes": payload.hr_notes or "",
                "reviewed_by": current_user["email"],
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="document_reviewed",
        resource_type="document",
        resource_id=doc_id,
        details={"status": payload.status, "hr_notes": payload.hr_notes},
    )

    updated_ob = await recalculate_progress(doc["onboarding_id"])
    updated_doc = await db.documents.find_one({"_id": oid})
    return {"document": serialize_doc(updated_doc), "onboarding": updated_ob}


@router.get("/documents/{doc_id}/download")
async def download_employee_document(
    doc_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    db = get_db()
    try:
        oid = ObjectId(doc_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    doc = await db.documents.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not doc.get("file_path") or not Path(doc["file_path"]).exists():
        raise HTTPException(status_code=404, detail="File not uploaded yet")

    return FileResponse(path=doc["file_path"], filename=doc.get("filename") or "document")


@router.post("/provisioning/{prov_id}/action")
async def provisioning_action(
    prov_id: str,
    payload: ProvisioningActionRequest,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    try:
        updated = await execute_provisioning_action(
            prov_id=prov_id,
            action=payload.action,
            notes=payload.notes or "",
            actor=current_user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"provisioning_request": updated}


@router.post("/workflows/{onboarding_id}/retry")
async def retry_workflow(
    onboarding_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    try:
        updated = await recalculate_progress(onboarding_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="workflow_retried",
        resource_type="onboarding_request",
        resource_id=onboarding_id,
    )
    return {"onboarding": updated}


@router.post("/workflows/{onboarding_id}/remind")
async def send_reminder(
    onboarding_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    db = get_db()
    ob = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    pending_tasks = await db.onboarding_tasks.find(
        {"onboarding_id": onboarding_id, "status": "Pending"}
    ).to_list(length=20)
    pending_docs = await db.documents.find(
        {"onboarding_id": onboarding_id, "status": {"$in": ["Not Submitted", "Rejected"]}}
    ).to_list(length=20)

    items = [t["title"] for t in pending_tasks] + [f"Upload {d['label']}" for d in pending_docs]
    if not items:
        items = ["Complete final onboarding check-in"]

    res = await call_mcp_tool(
        "gmail",
        "send_automated_reminder",
        {
            "to_email": ob["personal_email"],
            "candidate_name": ob["name"],
            "pending_items": items,
        },
        onboarding_id=onboarding_id,
        actor_email=current_user["email"],
    )

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="reminder_sent",
        resource_type="onboarding_request",
        resource_id=onboarding_id,
        details={"pending_count": len(items)},
    )
    return {"mcp_result": res}


@router.post("/workflows/{onboarding_id}/schedule-induction")
async def trigger_induction(
    onboarding_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    try:
        event = await schedule_induction_for_employee(onboarding_id, current_user)
        updated_ob = await recalculate_progress(onboarding_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"induction_event": event, "onboarding": updated_ob}


@router.delete("/employees/{onboarding_id}")
async def delete_employee_onboarding(
    onboarding_id: str,
    current_user: dict = Depends(require_roles("hr", "admin")),
):
    db = get_db()
    try:
        oid = ObjectId(onboarding_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid onboarding ID")

    ob = await db.onboarding_requests.find_one({"_id": oid})
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    emp_user_id = ob.get("employee_user_id")
    await db.onboarding_tasks.delete_many({"onboarding_id": onboarding_id})
    await db.documents.delete_many({"onboarding_id": onboarding_id})
    await db.provisioning_requests.delete_many({"onboarding_id": onboarding_id})
    await db.induction_events.delete_many({"onboarding_id": onboarding_id})
    await db.onboarding_requests.delete_one({"_id": oid})

    if emp_user_id:
        try:
            await db.users.delete_one({"_id": ObjectId(emp_user_id), "role": "employee"})
        except Exception:
            pass

    upload_dir = settings.upload_path / onboarding_id
    if upload_dir.exists():
        shutil.rmtree(upload_dir, ignore_errors=True)

    await log_audit(
        actor_id=current_user["id"],
        actor_email=current_user["email"],
        actor_role=current_user["role"],
        action="onboarding_deleted",
        resource_type="onboarding_request",
        resource_id=onboarding_id,
        details={"employee_email": ob.get("personal_email"), "name": ob.get("name")},
    )
    return {"deleted": True, "onboarding_id": onboarding_id}
