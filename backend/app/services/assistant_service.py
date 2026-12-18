import json
import logging
from datetime import datetime, timezone
from google import genai
from google.genai import types

from app.auth import serialize_doc
from app.config import settings
from app.database import get_db
from app.services.ai_agent import get_ai_settings

logger = logging.getLogger(__name__)

PREDEFINED_QUESTIONS = [
    "What is my onboarding status?",
    "Which documents are still pending?",
    "Which documents have been verified?",
    "What should I complete before my joining date?",
    "Has my corporate email been created?",
    "What is my stipend and payment cycle?",
    "When is my induction scheduled?",
    "Are there any pending approvals?",
    "What should I do next?",
]


async def get_employee_context(user_id: str) -> dict:
    db = get_db()
    ob = await db.onboarding_requests.find_one({"employee_user_id": user_id})
    if not ob:
        return {}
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


def build_personalized_summary(ctx: dict) -> dict:
    ob = ctx.get("onboarding", {})
    tasks = ctx.get("tasks", [])
    docs = ctx.get("documents", [])
    provs = ctx.get("provisioning_requests", [])

    name = ob.get("name", "Employee")
    first_name = name.split()[0] if name else "there"
    progress = ob.get("progress_percent", 0)
    stage = ob.get("stage", "Employee Invitation")
    joining_date = ob.get("joining_date", "TBD")

    completed_items = ["Employee registration"]
    for t in tasks:
        if t.get("status") == "Completed":
            completed_items.append(t["title"])
    for d in docs:
        if d.get("status") == "Verified":
            completed_items.append(f"{d['label']} verified")

    pending_items = []
    for d in docs:
        if d.get("status") in ("Not Submitted", "Rejected"):
            pending_items.append(f"{d['label']} ({d['status']})")
    for t in tasks:
        if t.get("status") != "Completed":
            pending_items.append(t["title"])

    awaiting_hr = []
    for d in docs:
        if d.get("status") in ("Submitted", "AI Verification", "Requires HR Review"):
            awaiting_hr.append(f"{d['label']} ({d['status']})")
    for p in provs:
        if p.get("status") == "Pending Approval":
            awaiting_hr.append(f"{p['system_name']} provisioning")

    missing_docs = [d["label"] for d in docs if d.get("required", True) and d.get("status") in ("Not Submitted", "Rejected")]
    if missing_docs:
        next_step = f"Please upload: {', '.join(missing_docs[:2])}."
    elif any(t.get("status") != "Completed" for t in tasks):
        first_task = next(t["title"] for t in tasks if t.get("status") != "Completed")
        next_step = f"Complete your pending task: {first_task}."
    elif awaiting_hr:
        next_step = "Your submissions are complete and awaiting HR review/provisioning."
    else:
        next_step = "You are all set for your onboarding!"

    lines = [
        f"Hello {first_name}! Here's your current onboarding summary.",
        "",
        f"Your onboarding is {progress}% complete (Stage: {stage}).",
        "",
        "Completed:",
        *[f"- {item}" for item in completed_items[:6]],
    ]
    if pending_items:
        lines.extend(["", "Pending:", *[f"- {item}" for item in pending_items[:6]]])
    if awaiting_hr:
        lines.extend(["", "Awaiting HR:", *[f"- {item}" for item in awaiting_hr[:5]]])

    lines.extend(["", f"Your joining date is {joining_date}.", "", f"Next step: {next_step}"])

    quick_actions = []
    if missing_docs:
        quick_actions.append({"label": f"Upload {missing_docs[0]}", "tab": "documents"})
    else:
        quick_actions.append({"label": "View Documents", "tab": "documents"})
    quick_actions.append({"label": "View Onboarding Checklist", "tab": "tasks"})
    quick_actions.append({"label": "Check Corporate Email Status", "tab": "accounts"})

    return {
        "summary": "\n".join(lines),
        "predefined_questions": PREDEFINED_QUESTIONS,
        "quick_actions": quick_actions,
    }


def _deterministic_answer(ctx: dict, question: str) -> tuple[str, list[dict]]:
    ob = ctx.get("onboarding", {})
    tasks = ctx.get("tasks", [])
    docs = ctx.get("documents", [])
    provs = ctx.get("provisioning_requests", [])
    inductions = ctx.get("induction_events", [])

    q = question.lower().strip()
    actions: list[dict] = []

    if "verified" in q:
        verified = [d["label"] for d in docs if d.get("status") == "Verified"]
        if not verified:
            return (
                "None of your documents have been verified yet. Upload your required documents in the Documents tab to begin AI and HR verification.",
                [{"label": "Upload Missing Document", "tab": "documents"}],
            )
        return (
            "Verified documents:\n" + "\n".join(f"- {v}" for v in verified),
            [{"label": "View Documents", "tab": "documents"}],
        )

    if any(k in q for k in ["document", "pending doc", "missing", "upload", "rejected"]):
        pending_docs = [d for d in docs if d.get("status") != "Verified"]
        if not pending_docs:
            return (
                "All your required and submitted documents are verified!",
                [{"label": "View Documents", "tab": "documents"}],
            )
        lines = ["Here is the status of your non-verified documents:"]
        first_missing = None
        for idx, d in enumerate(pending_docs, start=1):
            reason = ""
            if d.get("status") == "Rejected":
                reason = f" — Reason: {d.get('hr_notes') or d.get('ai_summary') or 'Please re-upload a clearer copy.'}"
            elif d.get("status") == "Requires HR Review" and d.get("discrepancies"):
                reason = f" — Flagged: {d['discrepancies'][0]}"
            lines.append(f"{idx}. {d['label']} — {d['status']}{reason}")
            if not first_missing and d.get("status") in ("Not Submitted", "Rejected"):
                first_missing = d["label"]
        if first_missing:
            actions.append({"label": f"Upload {first_missing}", "tab": "documents"})
        else:
            actions.append({"label": "View Documents", "tab": "documents"})
        return ("\n".join(lines), actions)

    if any(k in q for k in ["corporate email", "email", "account"]):
        corp_email = ob.get("corporate_email", "Not assigned")
        status = ob.get("corporate_email_status", "Pending Approval")
        msg = (
            f"Your suggested corporate email is {corp_email}.\n"
            f"Current status: {status}."
        )
        if status == "Pending Approval":
            msg += "\nIt is currently awaiting HR approval before provisioning runs."
        elif "Demo Mode" in status:
            msg += "\nHR approved the request and it was simulated in Demo Mode."
        return (
            msg,
            [{"label": "Check Corporate Email Status", "tab": "accounts"}],
        )

    if any(k in q for k in ["stipend", "salary", "pay", "payment"]):
        return (
            f"Your compensation/stipend is {ob.get('stipend_salary', 'Not specified')}.\n"
            f"Payment cycle: Monthly (processed on the last working day of each month after bank details verification).",
            [{"label": "View Joining Details", "tab": "overview"}],
        )

    if any(k in q for k in ["induction", "schedule", "meeting", "calendar"]):
        if not inductions:
            return (
                f"Your induction has not been scheduled yet. It will be scheduled automatically for your joining date ({ob.get('joining_date', 'TBD')}) once all required documents are verified.",
                [{"label": "View Induction Schedule", "tab": "accounts"}, {"label": "Upload Missing Document", "tab": "documents"}],
            )
        ev = inductions[0]
        return (
            f"Your induction is scheduled:\n- {ev['title']}\n- Date: {ev['date']}\n- Time: {ev['slot']}\n- Link: {ev.get('meeting_link', 'Available in Accounts & Induction tab')}",
            [{"label": "View Induction Schedule", "tab": "accounts"}],
        )

    if any(k in q for k in ["approval", "hr", "awaiting", "contact"]):
        pending_provs = [p["system_name"] for p in provs if p.get("status") == "Pending Approval"]
        review_docs = [d["label"] for d in docs if d.get("status") in ("Submitted", "AI Verification", "Requires HR Review")]
        lines = []
        if review_docs:
            lines.append("Documents awaiting HR verification: " + ", ".join(review_docs))
        if pending_provs:
            lines.append("Account provisioning awaiting HR approval: " + ", ".join(pending_provs))
        if not lines:
            lines.append("There are no pending HR approvals for your profile right now.")
        lines.append(f"\nFor HR assistance, your Reporting Manager is {ob.get('reporting_manager', 'HR Operations')} and HR contact is hr@acevector.ai.")
        return (
            "\n".join(lines),
            [{"label": "Check Corporate Email Status", "tab": "accounts"}, {"label": "View Documents", "tab": "documents"}],
        )

    if any(k in q for k in ["before my joining", "task", "checklist", "complete"]):
        pending_tasks = [t["title"] for t in tasks if t.get("status") != "Completed"]
        missing_docs = [d["label"] for d in docs if d.get("required", True) and d.get("status") in ("Not Submitted", "Rejected")]
        lines = [f"Before your joining date ({ob.get('joining_date', 'TBD')}), please complete:"]
        if missing_docs:
            lines.append("Required documents: " + ", ".join(missing_docs))
        if pending_tasks:
            lines.extend([f"- {t}" for t in pending_tasks])
        if not missing_docs and not pending_tasks:
            lines = [f"You have completed all tasks and required documents before your joining date ({ob.get('joining_date')})!"]
        return (
            "\n".join(lines),
            [{"label": "View Onboarding Checklist", "tab": "tasks"}, {"label": "Upload Missing Document", "tab": "documents"}],
        )

    if any(k in q for k in ["status", "next", "summary", "progress"]):
        summary_data = build_personalized_summary(ctx)
        return (summary_data["summary"], summary_data["quick_actions"])

    return (
        f"Hi {ob.get('name', 'there')}, your onboarding is currently {ob.get('progress_percent', 0)}% complete (Stage: {ob.get('stage')}). "
        f"You can ask me about your pending documents, onboarding tasks, corporate email, stipend, or induction schedule.",
        [{"label": "View Onboarding Checklist", "tab": "tasks"}, {"label": "Upload Missing Document", "tab": "documents"}],
    )


async def answer_employee_question(ctx: dict, question: str, history: list[dict]) -> dict:
    fallback_reply, fallback_actions = _deterministic_answer(ctx, question)
    if not settings.GEMINI_API_KEY:
        return {"reply": fallback_reply, "quick_actions": fallback_actions}

    ai_cfg = await get_ai_settings()
    model_name = ai_cfg.get("gemini_model") or settings.GEMINI_MODEL

    ob = ctx.get("onboarding", {})
    compact_ctx = {
        "name": ob.get("name"),
        "department": ob.get("department"),
        "designation": ob.get("designation"),
        "joining_date": ob.get("joining_date"),
        "stipend_salary": ob.get("stipend_salary"),
        "reporting_manager": ob.get("reporting_manager"),
        "corporate_email": ob.get("corporate_email"),
        "corporate_email_status": ob.get("corporate_email_status"),
        "stage": ob.get("stage"),
        "progress_percent": ob.get("progress_percent"),
        "tasks": [{"title": t["title"], "status": t["status"]} for t in ctx.get("tasks", [])],
        "documents": [
            {
                "label": d["label"],
                "required": d.get("required", True),
                "status": d["status"],
                "hr_notes": d.get("hr_notes", ""),
                "discrepancies": d.get("discrepancies", []),
            }
            for d in ctx.get("documents", [])
        ],
        "provisioning_requests": [
            {"system_name": p["system_name"], "status": p["status"]}
            for p in ctx.get("provisioning_requests", [])
        ],
        "induction_events": ctx.get("induction_events", []),
    }

    recent_history = [
        {"role": m["role"], "content": m["content"]}
        for m in history[-6:]
    ]

    prompt = f"""
You are the ACEVECTOR Onboarding Assistant for an employee.
Answer ONLY using the verified employee data below. NEVER invent statuses, dates, or numbers.
You CANNOT approve documents, change stipend details, grant permissions, or modify records.
Keep answers concise, helpful, and focused strictly on onboarding.

Employee Data (Source of Truth):
{json.dumps(compact_ctx, indent=2)}

Recent Conversation:
{json.dumps(recent_history)}

Employee Question: {question}

Return valid JSON with:
- "reply": string (clear, concise answer)
- "quick_actions": array of up to 2 objects with "label" (e.g. "Upload Missing Document", "View Onboarding Checklist", "View Joining Details", "View Induction Schedule", "Check Corporate Email Status") and "tab" (one of: "overview", "tasks", "documents", "accounts")
"""
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        data = json.loads(response.text)
        reply = data.get("reply") or fallback_reply
        actions = data.get("quick_actions") or fallback_actions
        valid_tabs = {"overview", "tasks", "documents", "accounts"}
        cleaned_actions = [
            {"label": str(a.get("label", "View")), "tab": a.get("tab")}
            for a in actions
            if isinstance(a, dict) and a.get("tab") in valid_tabs
        ][:3]
        return {"reply": reply, "quick_actions": cleaned_actions or fallback_actions}
    except Exception as exc:
        logger.warning("Gemini assistant failed (%s); using deterministic grounded responder.", exc)
        return {"reply": fallback_reply, "quick_actions": fallback_actions}
