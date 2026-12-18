import secrets
from datetime import datetime, timezone
from bson import ObjectId

from app.auth import hash_password, serialize_doc
from app.database import get_db
from app.services.ai_agent import (
    generate_onboarding_plan,
    get_ai_settings,
    verify_document_with_ai,
)
from app.services.audit_service import log_audit
from app.services.doc_service import extract_document_text, save_uploaded_file
from app.services.mcp_manager import call_mcp_tool


async def initiate_onboarding(
    candidate: dict,
    actor: dict,
    source: str = "manual",
) -> dict:
    db = get_db()
    email = candidate["personal_email"].strip().lower()

    existing_req = await db.onboarding_requests.find_one({"personal_email": email})
    if existing_req:
        raise ValueError(f"Onboarding request already exists for {email}")

    existing_user = await db.users.find_one({"email": email})
    if existing_user:
        raise ValueError(f"User account already exists for {email}")

    temp_password = f"Welcome@{secrets.randbelow(9000) + 1000}"
    setup_token = secrets.token_urlsafe(24)

    user_doc = {
        "name": candidate["name"].strip(),
        "email": email,
        "password_hash": hash_password(temp_password),
        "role": "employee",
        "department": candidate["department"].strip(),
        "is_active": True,
        "must_change_password": True,
        "setup_token": setup_token,
        "temp_password_hint": temp_password,  # Stored only for demo visibility in HR/Admin demo logs
        "permissions": ["view_own_dashboard", "upload_own_documents", "complete_own_tasks"],
        "created_at": datetime.now(timezone.utc),
    }
    user_res = await db.users.insert_one(user_doc)
    employee_user_id = str(user_res.inserted_id)

    plan = await generate_onboarding_plan(candidate)
    corp_email = plan["corporate_email_suggestion"]

    onboarding_doc = {
        "employee_user_id": employee_user_id,
        "name": candidate["name"].strip(),
        "personal_email": email,
        "corporate_email": corp_email,
        "corporate_email_status": "Pending Approval",
        "department": candidate["department"].strip(),
        "designation": candidate["designation"].strip(),
        "joining_date": candidate["joining_date"].strip(),
        "stipend_salary": candidate["stipend_salary"].strip(),
        "reporting_manager": candidate["reporting_manager"].strip(),
        "selection_status": candidate.get("selection_status", "Final Selected"),
        "stage": "Employee Invitation",
        "progress_percent": 15,
        "ai_welcome_summary": plan["welcome_summary"],
        "ai_provider": plan["ai_provider"],
        "source": source,
        "invitation_sent": False,
        "induction_scheduled": False,
        "announcements": [
            f"Welcome to ACEVECTOR! Your onboarding is underway for {candidate['designation']} in {candidate['department']}.",
            f"Reporting Manager: {candidate['reporting_manager']}. Joining Date: {candidate['joining_date']}.",
        ],
        "created_by": actor.get("email", "hr@acevector.ai"),
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    ob_res = await db.onboarding_requests.insert_one(onboarding_doc)
    onboarding_id = str(ob_res.inserted_id)

    # Insert AI-generated checklist tasks
    tasks_to_insert = []
    for idx, t in enumerate(plan["checklist_tasks"]):
        tasks_to_insert.append(
            {
                "onboarding_id": onboarding_id,
                "employee_user_id": employee_user_id,
                "order": idx + 1,
                "title": t["title"],
                "category": t.get("category", "General"),
                "description": t.get("description", ""),
                "stage": t.get("stage", "Document Collection"),
                "owner": t.get("owner", "employee"),
                "status": "Pending",
                "created_at": datetime.now(timezone.utc),
            }
        )
    if tasks_to_insert:
        await db.onboarding_tasks.insert_many(tasks_to_insert)

    # Insert required document slots
    docs_to_insert = []
    for d in plan["required_documents"]:
        docs_to_insert.append(
            {
                "onboarding_id": onboarding_id,
                "employee_user_id": employee_user_id,
                "doc_type": d["doc_type"],
                "label": d["label"],
                "required": d.get("required", True),
                "status": "Not Submitted",
                "filename": None,
                "file_path": None,
                "extracted_fields": {},
                "discrepancies": [],
                "ai_summary": "",
                "hr_notes": "",
                "updated_at": datetime.now(timezone.utc),
            }
        )
    if docs_to_insert:
        await db.documents.insert_many(docs_to_insert)

    # Insert role-specific provisioning requests
    prov_to_insert = []
    for p in plan["provisioning_requests"]:
        prov_to_insert.append(
            {
                "onboarding_id": onboarding_id,
                "employee_user_id": employee_user_id,
                "system_name": p["system_name"],
                "category": p.get("category", "Access"),
                "target_identifier": p.get("target_identifier", corp_email),
                "reason": p.get("reason", ""),
                "requires_approval": p.get("requires_approval", True),
                "status": "Pending Approval",
                "mcp_result": None,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )
    if prov_to_insert:
        await db.provisioning_requests.insert_many(prov_to_insert)

    # Trigger MCP: Gmail Invitation + Request Docs + Sheets Sync
    setup_link = f"http://localhost:5173/setup-account?token={setup_token}"
    invite_res = await call_mcp_tool(
        "gmail",
        "send_onboarding_invitation",
        {
            "to_email": email,
            "candidate_name": candidate["name"].strip(),
            "designation": candidate["designation"].strip(),
            "joining_date": candidate["joining_date"].strip(),
            "setup_link": setup_link,
            "temp_password": temp_password,
        },
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    req_doc_labels = [d["label"] for d in plan["required_documents"] if d.get("required", True)]
    await call_mcp_tool(
        "gmail",
        "request_documents",
        {
            "to_email": email,
            "candidate_name": candidate["name"].strip(),
            "required_docs": req_doc_labels,
        },
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    await call_mcp_tool(
        "sheets",
        "upsert_onboarding_record",
        {
            "employee_email": email,
            "name": candidate["name"].strip(),
            "department": candidate["department"].strip(),
            "designation": candidate["designation"].strip(),
            "stage": "Employee Invitation",
            "progress_percent": 15,
        },
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    await db.onboarding_requests.update_one(
        {"_id": ObjectId(onboarding_id)},
        {"$set": {"invitation_sent": True, "stage": "Document Collection", "progress_percent": 20}},
    )

    await log_audit(
        actor_id=actor.get("id", "system"),
        actor_email=actor.get("email", "system@acevector.ai"),
        actor_role=actor.get("role", "hr"),
        action="onboarding_initiated",
        resource_type="onboarding_request",
        resource_id=onboarding_id,
        details={
            "employee_email": email,
            "designation": candidate["designation"],
            "source": source,
            "mcp_invite_mode": invite_res.get("mode", "demo"),
        },
    )

    created = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    result = serialize_doc(created)
    result["temp_password"] = temp_password
    result["setup_token"] = setup_token
    return result


async def recalculate_progress(onboarding_id: str) -> dict:
    db = get_db()
    ob = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    if not ob:
        raise ValueError("Onboarding record not found")

    tasks = await db.onboarding_tasks.find({"onboarding_id": onboarding_id}).to_list(length=100)
    docs = await db.documents.find({"onboarding_id": onboarding_id}).to_list(length=50)
    provs = await db.provisioning_requests.find({"onboarding_id": onboarding_id}).to_list(length=50)
    inductions = await db.induction_events.find({"onboarding_id": onboarding_id}).to_list(length=10)

    req_docs = [d for d in docs if d.get("required", True)]
    verified_docs = [d for d in req_docs if d.get("status") == "Verified"]
    submitted_docs = [d for d in req_docs if d.get("status") not in ("Not Submitted", "Rejected")]

    completed_tasks = [t for t in tasks if t.get("status") == "Completed"]
    provisioned = [
        p for p in provs if p.get("status") in ("Provisioned", "Simulated (Demo Mode)")
    ]

    # Weighted progress: 15% invitation + 35% docs + 25% tasks + 15% provisioning + 10% induction
    score = 15
    if req_docs:
        score += int(35 * (len(verified_docs) / len(req_docs)))
    else:
        score += 35
    if tasks:
        score += int(25 * (len(completed_tasks) / len(tasks)))
    if provs:
        score += int(15 * (len(provisioned) / len(provs)))
    if inductions:
        score += 10

    score = min(100, max(15, score))

    # Determine stage
    if score >= 95 and len(verified_docs) == len(req_docs) and len(inductions) > 0:
        stage = "Completed"
    elif len(inductions) > 0 or len(provisioned) > 0:
        stage = "Final Onboarding" if len(inductions) > 0 else "Account Provisioning"
    elif len(verified_docs) == len(req_docs) and len(req_docs) > 0:
        stage = "Account Provisioning"
    elif len(submitted_docs) > 0:
        stage = "Document Collection"
    else:
        stage = "Employee Invitation"

    # Auto-schedule induction if all required docs are verified and not yet scheduled
    ai_cfg = await get_ai_settings()
    if (
        ai_cfg.get("auto_schedule_induction", True)
        and len(req_docs) > 0
        and len(verified_docs) == len(req_docs)
        and not ob.get("induction_scheduled", False)
    ):
        await schedule_induction_for_employee(
            onboarding_id=onboarding_id,
            actor={"id": "ai-agent", "email": "ai-agent@acevector.ai", "role": "system"},
        )
        score = min(100, score + 10)
        stage = "Completed" if score >= 95 else "Final Onboarding"

    await db.onboarding_requests.update_one(
        {"_id": ObjectId(onboarding_id)},
        {
            "$set": {
                "progress_percent": score,
                "stage": stage,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    await call_mcp_tool(
        "sheets",
        "update_task_summary",
        {
            "employee_email": ob["personal_email"],
            "completed_tasks": len(completed_tasks),
            "pending_tasks": len(tasks) - len(completed_tasks),
        },
        onboarding_id=onboarding_id,
    )
    await call_mcp_tool(
        "sheets",
        "upsert_onboarding_record",
        {
            "employee_email": ob["personal_email"],
            "name": ob["name"],
            "department": ob["department"],
            "designation": ob["designation"],
            "stage": stage,
            "progress_percent": score,
        },
        onboarding_id=onboarding_id,
    )

    updated = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    return serialize_doc(updated)


async def process_document_upload(
    onboarding_id: str,
    doc_type: str,
    filename: str,
    content: bytes,
    actor: dict,
) -> dict:
    db = get_db()
    ob = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    if not ob:
        raise ValueError("Onboarding record not found")

    doc_rec = await db.documents.find_one(
        {"onboarding_id": onboarding_id, "doc_type": doc_type}
    )
    if not doc_rec:
        raise ValueError(f"Invalid document type: {doc_type}")

    saved_path = save_uploaded_file(onboarding_id, filename, content)
    extracted_text = extract_document_text(saved_path)

    await db.documents.update_one(
        {"_id": doc_rec["_id"]},
        {
            "$set": {
                "status": "AI Verification",
                "filename": saved_path.name,
                "file_path": str(saved_path),
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    ai_cfg = await get_ai_settings()
    if ai_cfg.get("auto_verify_documents", True):
        verification = await verify_document_with_ai(ob, doc_type, extracted_text, saved_path.name)
        new_status = verification["recommended_status"]
    else:
        verification = {
            "extracted_fields": {"filename": saved_path.name},
            "discrepancies": [],
            "ai_summary": "Auto-verification disabled; queued for HR review.",
            "confidence": 0.0,
            "ai_provider": "manual",
        }
        new_status = "Requires HR Review"

    await db.documents.update_one(
        {"_id": doc_rec["_id"]},
        {
            "$set": {
                "status": new_status,
                "extracted_fields": verification.get("extracted_fields", {}),
                "discrepancies": verification.get("discrepancies", []),
                "ai_summary": verification.get("ai_summary", ""),
                "ai_confidence": verification.get("confidence", 0.0),
                "ai_provider": verification.get("ai_provider", ""),
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    if new_status == "Requires HR Review":
        await call_mcp_tool(
            "gmail",
            "notify_hr_pending_verification",
            {
                "hr_email": "hr@acevector.ai",
                "employee_name": ob["name"],
                "document_type": doc_rec["label"],
                "reason": verification.get("ai_summary", "Flagged by AI"),
            },
            onboarding_id=onboarding_id,
            actor_email=actor.get("email", ob["personal_email"]),
        )

    await log_audit(
        actor_id=actor.get("id", ""),
        actor_email=actor.get("email", ""),
        actor_role=actor.get("role", "employee"),
        action="document_uploaded_and_checked",
        resource_type="document",
        resource_id=str(doc_rec["_id"]),
        details={
            "doc_type": doc_type,
            "filename": saved_path.name,
            "ai_status": new_status,
        },
    )

    await recalculate_progress(onboarding_id)
    updated_doc = await db.documents.find_one({"_id": doc_rec["_id"]})
    return serialize_doc(updated_doc)


async def execute_provisioning_action(
    prov_id: str,
    action: str,
    notes: str,
    actor: dict,
) -> dict:
    db = get_db()
    prov = await db.provisioning_requests.find_one({"_id": ObjectId(prov_id)})
    if not prov:
        raise ValueError("Provisioning request not found")

    ob = await db.onboarding_requests.find_one({"_id": ObjectId(prov["onboarding_id"])})
    if not ob:
        raise ValueError("Onboarding record not found")

    if action == "reject":
        await db.provisioning_requests.update_one(
            {"_id": ObjectId(prov_id)},
            {
                "$set": {
                    "status": "Rejected",
                    "notes": notes,
                    "reviewed_by": actor.get("email"),
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
    else:
        mcp_res = await call_mcp_tool(
            "provisioning",
            "provision_account",
            {
                "employee_email": ob["personal_email"],
                "employee_name": ob["name"],
                "system_name": prov["system_name"],
                "target_identifier": prov["target_identifier"],
                "approved_by": actor.get("email", "hr@acevector.ai"),
            },
            onboarding_id=prov["onboarding_id"],
            actor_email=actor.get("email", "hr@acevector.ai"),
        )
        new_status = mcp_res.get("status", "Simulated (Demo Mode)")
        await db.provisioning_requests.update_one(
            {"_id": ObjectId(prov_id)},
            {
                "$set": {
                    "status": new_status,
                    "notes": notes,
                    "reviewed_by": actor.get("email"),
                    "mcp_result": mcp_res,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
        if "Corporate Email" in prov["system_name"]:
            await db.onboarding_requests.update_one(
                {"_id": ObjectId(prov["onboarding_id"])},
                {"$set": {"corporate_email_status": new_status}},
            )

    await log_audit(
        actor_id=actor.get("id", ""),
        actor_email=actor.get("email", ""),
        actor_role=actor.get("role", "hr"),
        action=f"provisioning_{action}",
        resource_type="provisioning_request",
        resource_id=prov_id,
        details={"system_name": prov["system_name"], "notes": notes},
    )

    await recalculate_progress(prov["onboarding_id"])
    updated = await db.provisioning_requests.find_one({"_id": ObjectId(prov_id)})
    return serialize_doc(updated)


async def schedule_induction_for_employee(onboarding_id: str, actor: dict) -> dict:
    db = get_db()
    ob = await db.onboarding_requests.find_one({"_id": ObjectId(onboarding_id)})
    if not ob:
        raise ValueError("Onboarding record not found")

    await call_mcp_tool(
        "calendar",
        "check_calendar_availability",
        {"date_str": ob["joining_date"], "manager_name": ob["reporting_manager"]},
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    cal_res = await call_mcp_tool(
        "calendar",
        "schedule_induction_meeting",
        {
            "employee_email": ob["personal_email"],
            "employee_name": ob["name"],
            "manager_name": ob["reporting_manager"],
            "joining_date": ob["joining_date"],
            "slot": "10:00 AM - 11:00 AM",
        },
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    event_doc = {
        "onboarding_id": onboarding_id,
        "employee_user_id": ob["employee_user_id"],
        "title": cal_res.get("event_title", f"Day-1 Induction: {ob['name']}"),
        "date": ob["joining_date"],
        "slot": cal_res.get("slot", "10:00 AM - 11:00 AM"),
        "meeting_link": cal_res.get("meeting_link", "https://meet.google.com/demo-induction-room"),
        "mode": cal_res.get("mode", "demo"),
        "created_at": datetime.now(timezone.utc),
    }
    await db.induction_events.insert_one(event_doc)
    await db.onboarding_requests.update_one(
        {"_id": ObjectId(onboarding_id)},
        {"$set": {"induction_scheduled": True}},
    )

    await call_mcp_tool(
        "gmail",
        "send_welcome_email",
        {
            "to_email": ob["personal_email"],
            "candidate_name": ob["name"],
            "corporate_email": ob["corporate_email"],
            "induction_time": f"{ob['joining_date']} at 10:00 AM - 11:00 AM",
        },
        onboarding_id=onboarding_id,
        actor_email=actor.get("email", "system@acevector.ai"),
    )

    await log_audit(
        actor_id=actor.get("id", "system"),
        actor_email=actor.get("email", "system@acevector.ai"),
        actor_role=actor.get("role", "system"),
        action="induction_scheduled",
        resource_type="induction_event",
        resource_id=onboarding_id,
        details={"date": ob["joining_date"], "mode": cal_res.get("mode", "demo")},
    )
    return serialize_doc(event_doc)
