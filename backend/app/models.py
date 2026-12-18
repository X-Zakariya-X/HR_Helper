from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field


RoleType = Literal["employee", "hr", "admin"]

DOCUMENT_STATUSES = [
    "Not Submitted",
    "Submitted",
    "AI Verification",
    "Verified",
    "Requires HR Review",
    "Rejected",
]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class SetupAccountRequest(BaseModel):
    token: str
    password: str = Field(min_length=6)


class ManualEmployeeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    personal_email: EmailStr
    department: str = Field(min_length=2, max_length=100)
    designation: str = Field(min_length=2, max_length=100)
    joining_date: str = Field(min_length=4, max_length=40)
    stipend_salary: str = Field(min_length=1, max_length=60)
    reporting_manager: str = Field(min_length=2, max_length=120)


class ExcelCandidateRow(BaseModel):
    row_number: int
    name: str
    personal_email: str
    department: str
    designation: str
    selection_status: str
    joining_date: str
    stipend_salary: str
    reporting_manager: str


class ExcelConfirmRequest(BaseModel):
    candidates: list[ExcelCandidateRow]


class DocumentReviewRequest(BaseModel):
    status: Literal["Verified", "Rejected", "Requires HR Review"]
    hr_notes: Optional[str] = ""


class ProvisioningActionRequest(BaseModel):
    action: Literal["approve", "reject"]
    notes: Optional[str] = ""


class AdminUserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6)
    role: RoleType
    department: Optional[str] = "General"
    permissions: Optional[list[str]] = None


class AdminUserUpdate(BaseModel):
    role: Optional[RoleType] = None
    is_active: Optional[bool] = None
    permissions: Optional[list[str]] = None
    department: Optional[str] = None


class IntegrationConfigUpdate(BaseModel):
    demo_mode: Optional[bool] = None
    gmail_enabled: Optional[bool] = None
    sheets_enabled: Optional[bool] = None
    calendar_enabled: Optional[bool] = None
    provisioning_enabled: Optional[bool] = None
    google_sheets_spreadsheet_id: Optional[str] = None
    google_calendar_id: Optional[str] = None


class AISettingsUpdate(BaseModel):
    auto_generate_checklist: Optional[bool] = None
    auto_verify_documents: Optional[bool] = None
    auto_schedule_induction: Optional[bool] = None
    auto_send_reminders: Optional[bool] = None
    require_hr_approval_for_provisioning: Optional[bool] = None
    gemini_model: Optional[str] = None


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
