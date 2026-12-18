import json
import logging
import re
from google import genai
from google.genai import types

from app.config import settings
from app.database import get_db

logger = logging.getLogger(__name__)


async def get_ai_settings() -> dict:
    db = get_db()
    doc = await db.system_settings.find_one({"key": "ai_settings"})
    if not doc:
        return {
            "auto_generate_checklist": True,
            "auto_verify_documents": True,
            "auto_schedule_induction": True,
            "auto_send_reminders": True,
            "require_hr_approval_for_provisioning": True,
            "gemini_model": settings.GEMINI_MODEL,
        }
    return doc.get("value", {})


def _make_corp_email(name: str) -> str:
    parts = [re.sub(r"[^a-z0-9]", "", p.lower()) for p in name.strip().split() if p.strip()]
    if not parts:
        return "employee@acevector.ai"
    if len(parts) == 1:
        return f"{parts[0]}@acevector.ai"
    return f"{parts[0]}.{parts[-1]}@acevector.ai"


def _deterministic_plan(employee: dict) -> dict:
    name = employee.get("name", "Employee")
    dept = employee.get("department", "General")
    desig = employee.get("designation", "Associate")
    corp_email = _make_corp_email(name)
    desig_lower = desig.lower()
    dept_lower = dept.lower()

    is_tech = any(
        k in desig_lower or k in dept_lower
        for k in ["developer", "engineer", "tech", "devops", "data", "qa", "software", "backend", "frontend", "fullstack"]
    )
    is_hr = any(k in desig_lower or k in dept_lower for k in ["hr", "human resource", "talent", "recruit", "people"])
    is_design = any(k in desig_lower or k in dept_lower for k in ["design", "ui", "ux", "product"])

    tasks = [
        {
            "title": "Activate account & review offer details",
            "category": "Account Setup",
            "description": f"Verify personal details, reporting manager ({employee.get('reporting_manager', 'Manager')}), and joining date ({employee.get('joining_date', '')}).",
            "stage": "Employee Invitation",
            "owner": "employee",
        },
        {
            "title": "Upload mandatory KYC & identity documents",
            "category": "Documentation",
            "description": "Upload Aadhaar/Identity Proof, PAN Card, Bank Account Details, and Educational Certificates.",
            "stage": "Document Collection",
            "owner": "employee",
        },
        {
            "title": "Acknowledge Code of Conduct & NDA",
            "category": "Compliance",
            "description": f"Review ACEVECTOR workplace policies and confidentiality agreement for {dept}.",
            "stage": "Document Collection",
            "owner": "employee",
        },
    ]

    if is_tech:
        tasks.extend([
            {
                "title": "Configure GitHub & SSH developer access",
                "category": "Engineering Setup",
                "description": f"Confirm corporate email ({corp_email}) and join engineering GitHub org.",
                "stage": "Account Provisioning",
                "owner": "employee",
            },
            {
                "title": "Complete local dev environment & security checklist",
                "category": "Engineering Setup",
                "description": "Install VPN, IDE, and complete OWASP secure coding orientation.",
                "stage": "Final Onboarding",
                "owner": "employee",
            },
        ])
        provisioning = [
            {"system_name": "Corporate Email (Google Workspace)", "category": "Identity", "target_identifier": corp_email, "reason": "Primary corporate communication", "requires_approval": True},
            {"system_name": "GitHub Organization", "category": "Engineering", "target_identifier": corp_email, "reason": f"Source code access for {desig}", "requires_approval": True},
            {"system_name": "Jira / Project Management", "category": "Collaboration", "target_identifier": corp_email, "reason": "Sprint tracking & engineering tasks", "requires_approval": True},
            {"system_name": "Internal Employee Portal", "category": "Core", "target_identifier": corp_email, "reason": "Payroll, leave & directory", "requires_approval": False},
        ]
    elif is_hr:
        tasks.extend([
            {
                "title": "Complete HRIS & candidate privacy training",
                "category": "HR Operations",
                "description": "Review PII handling guidelines and HR portal workflows.",
                "stage": "Account Provisioning",
                "owner": "employee",
            },
            {
                "title": "Shadow first onboarding & interview cycle",
                "category": "Induction",
                "description": f"Attend HR operations walkthrough with {employee.get('reporting_manager', 'HR Lead')}.",
                "stage": "Final Onboarding",
                "owner": "employee",
            },
        ])
        provisioning = [
            {"system_name": "Corporate Email (Google Workspace)", "category": "Identity", "target_identifier": corp_email, "reason": "Primary corporate communication", "requires_approval": True},
            {"system_name": "HR Management Portal (HRIS)", "category": "HR Tools", "target_identifier": corp_email, "reason": f"Employee records access for {desig}", "requires_approval": True},
            {"system_name": "ATS / Recruiting Suite", "category": "HR Tools", "target_identifier": corp_email, "reason": "Candidate pipeline management", "requires_approval": True},
            {"system_name": "Internal Employee Portal", "category": "Core", "target_identifier": corp_email, "reason": "Payroll, leave & directory", "requires_approval": False},
        ]
    elif is_design:
        tasks.extend([
            {
                "title": "Set up Figma workspace & design system access",
                "category": "Design Setup",
                "description": "Review ACEVECTOR UI component library and brand guidelines.",
                "stage": "Account Provisioning",
                "owner": "employee",
            },
        ])
        provisioning = [
            {"system_name": "Corporate Email (Google Workspace)", "category": "Identity", "target_identifier": corp_email, "reason": "Primary corporate communication", "requires_approval": True},
            {"system_name": "Figma Enterprise", "category": "Design", "target_identifier": corp_email, "reason": f"Design collaboration for {desig}", "requires_approval": True},
            {"system_name": "Jira / Project Management", "category": "Collaboration", "target_identifier": corp_email, "reason": "Design sprint tracking", "requires_approval": True},
            {"system_name": "Internal Employee Portal", "category": "Core", "target_identifier": corp_email, "reason": "Payroll, leave & directory", "requires_approval": False},
        ]
    else:
        tasks.extend([
            {
                "title": "Attend department orientation & tool walkthrough",
                "category": "Induction",
                "description": f"Meet {employee.get('reporting_manager', 'Reporting Manager')} for {dept} team onboarding.",
                "stage": "Final Onboarding",
                "owner": "employee",
            },
        ])
        provisioning = [
            {"system_name": "Corporate Email (Google Workspace)", "category": "Identity", "target_identifier": corp_email, "reason": "Primary corporate communication", "requires_approval": True},
            {"system_name": "Project Management Tool", "category": "Collaboration", "target_identifier": corp_email, "reason": f"Team workflows for {desig}", "requires_approval": True},
            {"system_name": "Internal Employee Portal", "category": "Core", "target_identifier": corp_email, "reason": "Payroll, leave & directory", "requires_approval": False},
        ]

    tasks.append(
        {
            "title": "Attend Day-1 Induction & Team Welcome",
            "category": "Induction",
            "description": "Join scheduled Google Calendar induction session with HR and Reporting Manager.",
            "stage": "Final Onboarding",
            "owner": "employee",
        }
    )

    required_docs = [
        {"doc_type": "aadhaar_id", "label": "Aadhaar / Identity Proof", "required": True},
        {"doc_type": "pan_card", "label": "PAN Card", "required": True},
        {"doc_type": "bank_details", "label": "Bank Account Details", "required": True},
        {"doc_type": "education_cert", "label": "Educational Certificates", "required": True},
        {"doc_type": "prev_employment", "label": "Previous Employment Documents (if applicable)", "required": False},
        {"doc_type": "prev_salary_slip", "label": "Previous Salary Slips (if applicable)", "required": False},
    ]

    return {
        "corporate_email_suggestion": corp_email,
        "checklist_tasks": tasks,
        "required_documents": required_docs,
        "provisioning_requests": provisioning,
        "welcome_summary": f"Role-tailored onboarding plan generated for {name} ({desig}, {dept}).",
        "ai_provider": "deterministic-fallback",
    }


async def generate_onboarding_plan(employee: dict) -> dict:
    ai_cfg = await get_ai_settings()
    fallback = _deterministic_plan(employee)
    if not settings.GEMINI_API_KEY:
        return fallback

    model_name = ai_cfg.get("gemini_model") or settings.GEMINI_MODEL
    prompt = f"""
You are an enterprise HR Onboarding AI Agent.
Analyze the new employee details and generate a structured onboarding plan in JSON.

Employee:
- Name: {employee.get('name')}
- Department: {employee.get('department')}
- Designation: {employee.get('designation')}
- Joining Date: {employee.get('joining_date')}
- Reporting Manager: {employee.get('reporting_manager')}
- Stipend/Salary: {employee.get('stipend_salary')}

Return ONLY valid JSON with keys:
- "corporate_email_suggestion": string (firstname.lastname@acevector.ai)
- "welcome_summary": string (1-2 sentences)
- "checklist_tasks": array of 5-6 objects with keys: "title", "category", "description", "stage" (one of: "Employee Invitation", "Document Collection", "Account Provisioning", "Final Onboarding"), "owner" ("employee")
- "provisioning_requests": array of 3-4 objects with keys: "system_name", "category", "target_identifier", "reason", "requires_approval" (boolean)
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
        if not isinstance(data.get("checklist_tasks"), list) or not data["checklist_tasks"]:
            return fallback
        return {
            "corporate_email_suggestion": data.get("corporate_email_suggestion") or fallback["corporate_email_suggestion"],
            "checklist_tasks": data["checklist_tasks"],
            "required_documents": fallback["required_documents"],
            "provisioning_requests": data.get("provisioning_requests") or fallback["provisioning_requests"],
            "welcome_summary": data.get("welcome_summary") or fallback["welcome_summary"],
            "ai_provider": f"gemini:{model_name}",
        }
    except Exception as exc:
        logger.warning("Gemini plan generation failed (%s); using deterministic fallback.", exc)
        return fallback


def _deterministic_doc_verification(
    employee: dict, doc_type: str, extracted_text: str, filename: str
) -> dict:
    text_lower = (extracted_text or "").lower()
    emp_name = (employee.get("name") or "").strip()
    name_parts = [p.lower() for p in emp_name.split() if len(p) >= 2]
    matched_parts = [p for p in name_parts if p in text_lower]
    name_match = len(matched_parts) > 0 if name_parts else False

    discrepancies = []
    extracted_fields = {"filename": filename, "text_length": len(extracted_text or "")}

    if len((extracted_text or "").strip()) < 15:
        discrepancies.append("Document contains very little readable text (possibly scanned image or blank file).")

    pan_match = re.search(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", extracted_text or "")
    aadhaar_match = re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", extracted_text or "")
    ifsc_match = re.search(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", extracted_text or "")
    acct_match = re.search(r"\b\d{9,18}\b", extracted_text or "")

    if doc_type == "pan_card":
        if pan_match:
            val = pan_match.group(0)
            extracted_fields["pan_number"] = f"{val[:3]}XXXX{val[-2:]}"
        else:
            discrepancies.append("Valid 10-character PAN format not detected in document text.")
    elif doc_type == "aadhaar_id":
        if aadhaar_match:
            val = re.sub(r"\s+", "", aadhaar_match.group(0))
            extracted_fields["aadhaar_last4"] = val[-4:]
        else:
            discrepancies.append("12-digit Aadhaar / ID number not clearly detected.")
    elif doc_type == "bank_details":
        if ifsc_match:
            extracted_fields["ifsc"] = ifsc_match.group(0)
        else:
            discrepancies.append("IFSC code not detected in bank document.")
        if acct_match:
            val = acct_match.group(0)
            extracted_fields["account_last4"] = val[-4:]
        else:
            discrepancies.append("Bank account number not detected.")
    elif doc_type == "education_cert":
        edu_keywords = ["university", "college", "degree", "bachelor", "master", "b.tech", "b.e", "certificate", "gpa", "cgpa", "graduated"]
        found = [k for k in edu_keywords if k in text_lower]
        extracted_fields["keywords_found"] = found
        if not found:
            discrepancies.append("No standard educational institution or degree keywords detected.")

    if not name_match and len((extracted_text or "").strip()) >= 15:
        discrepancies.append(f"Registered employee name '{emp_name}' was not clearly matched in document text.")

    extracted_fields["name_matched"] = name_match

    if not discrepancies:
        recommended_status = "Verified"
        confidence = 0.92
        summary = f"AI-assisted check passed: key fields and name matched for {emp_name}. (Advisory check; HR retains final authority.)"
    elif len(discrepancies) == 1 and name_match:
        recommended_status = "Requires HR Review"
        confidence = 0.65
        summary = f"Partial match; flagged for HR review: {discrepancies[0]}"
    else:
        recommended_status = "Requires HR Review"
        confidence = 0.45
        summary = "Discrepancies or unreadable fields detected; HR review required before approval."

    return {
        "extracted_fields": extracted_fields,
        "matches_employee_name": name_match,
        "discrepancies": discrepancies,
        "recommended_status": recommended_status,
        "confidence": confidence,
        "ai_summary": summary,
        "ai_provider": "deterministic-fallback",
    }


async def verify_document_with_ai(
    employee: dict, doc_type: str, extracted_text: str, filename: str
) -> dict:
    fallback = _deterministic_doc_verification(employee, doc_type, extracted_text, filename)
    if not settings.GEMINI_API_KEY or len((extracted_text or "").strip()) < 10:
        return fallback

    ai_cfg = await get_ai_settings()
    model_name = ai_cfg.get("gemini_model") or settings.GEMINI_MODEL
    prompt = f"""
You are an AI Document Verification Assistant for HR onboarding.
You assist HR by extracting fields and checking consistency against registration data.
You do NOT make legally binding authenticity decisions; flag any doubt as "Requires HR Review".

Employee Registration Details:
- Name: {employee.get('name')}
- Personal Email: {employee.get('personal_email')}
- Department: {employee.get('department')}
- Designation: {employee.get('designation')}

Document Type: {doc_type}
Filename: {filename}
Extracted Document Text (truncated to 3000 chars):
\"\"\"
{(extracted_text or '')[:3000]}
\"\"\"

Return ONLY valid JSON with:
- "extracted_fields": object with masked sensitive numbers (never output full Aadhaar/PAN/Account numbers, mask middle digits)
- "matches_employee_name": boolean
- "discrepancies": array of strings (empty if none)
- "recommended_status": "Verified" or "Requires HR Review" or "Rejected"
- "confidence": number between 0 and 1
- "ai_summary": string (1-2 sentences)
"""
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        data = json.loads(response.text)
        status = data.get("recommended_status", "Requires HR Review")
        if status not in ("Verified", "Requires HR Review", "Rejected"):
            status = "Requires HR Review"
        return {
            "extracted_fields": data.get("extracted_fields", fallback["extracted_fields"]),
            "matches_employee_name": bool(data.get("matches_employee_name", fallback["matches_employee_name"])),
            "discrepancies": data.get("discrepancies", []),
            "recommended_status": status,
            "confidence": float(data.get("confidence", 0.7)),
            "ai_summary": data.get("ai_summary", fallback["ai_summary"]),
            "ai_provider": f"gemini:{model_name}",
        }
    except Exception as exc:
        logger.warning("Gemini document verification failed (%s); using fallback.", exc)
        return fallback
