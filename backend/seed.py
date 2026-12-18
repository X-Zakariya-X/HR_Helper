import asyncio
from datetime import datetime, timezone
from pathlib import Path

from app.auth import hash_password
from app.database import connect_db, get_db, close_db
from app.services.excel_service import generate_sample_excel_bytes
from app.services.onboarding_engine import initiate_onboarding


async def ensure_seed_data():
    db = get_db()

    # Always write sample_candidates.xlsx to project root if missing
    sample_xlsx_path = Path(__file__).resolve().parent.parent / "sample_candidates.xlsx"
    if not sample_xlsx_path.exists():
        sample_xlsx_path.write_bytes(generate_sample_excel_bytes())

    # Default system settings
    if not await db.system_settings.find_one({"key": "integrations"}):
        await db.system_settings.insert_one(
            {
                "key": "integrations",
                "value": {
                    "demo_mode": True,
                    "gmail_enabled": True,
                    "sheets_enabled": True,
                    "calendar_enabled": True,
                    "provisioning_enabled": True,
                    "google_sheets_spreadsheet_id": "",
                    "google_calendar_id": "primary",
                },
                "updated_at": datetime.now(timezone.utc),
            }
        )

    if not await db.system_settings.find_one({"key": "ai_settings"}):
        await db.system_settings.insert_one(
            {
                "key": "ai_settings",
                "value": {
                    "auto_generate_checklist": True,
                    "auto_verify_documents": True,
                    "auto_schedule_induction": True,
                    "auto_send_reminders": True,
                    "require_hr_approval_for_provisioning": True,
                    "gemini_model": "gemini-2.5-flash",
                },
                "updated_at": datetime.now(timezone.utc),
            }
        )

    # Seed Admin & HR if users collection is empty
    if await db.users.count_documents({}) == 0:
        await db.users.insert_many(
            [
                {
                    "name": "System Administrator",
                    "email": "admin@acevector.ai",
                    "password_hash": hash_password("Admin@123"),
                    "role": "admin",
                    "department": "IT & Security",
                    "is_active": True,
                    "must_change_password": False,
                    "permissions": [
                        "all_system_access",
                        "manage_users",
                        "manage_integrations",
                        "view_audit_logs",
                    ],
                    "created_at": datetime.now(timezone.utc),
                },
                {
                    "name": "Sneha Kapoor (HR Ops)",
                    "email": "hr@acevector.ai",
                    "password_hash": hash_password("Hr@12345"),
                    "role": "hr",
                    "department": "Human Resources",
                    "is_active": True,
                    "must_change_password": False,
                    "permissions": [
                        "manage_onboarding",
                        "upload_excel",
                        "review_documents",
                        "approve_provisioning",
                    ],
                    "created_at": datetime.now(timezone.utc),
                },
            ]
        )

        # Seed one sample employee in progress so dashboards are immediately informative
        hr_user = await db.users.find_one({"email": "hr@acevector.ai"})
        hr_actor = {
            "id": str(hr_user["_id"]),
            "email": hr_user["email"],
            "role": "hr",
        }
        ob = await initiate_onboarding(
            {
                "name": "Siddharth Rao",
                "personal_email": "siddharth.rao@example.com",
                "department": "Engineering",
                "designation": "Backend Developer",
                "joining_date": "2027-01-05",
                "stipend_salary": "50,000 INR/month",
                "reporting_manager": "Vikram Mehta",
                "selection_status": "Final Selected",
            },
            actor=hr_actor,
            source="seed_demo",
        )
        # Set predictable demo password for seeded employee
        await db.users.update_one(
            {"email": "siddharth.rao@example.com"},
            {
                "$set": {
                    "password_hash": hash_password("Emp@12345"),
                    "temp_password_hint": "Emp@12345",
                    "must_change_password": False,
                }
            },
        )
        return ob


async def main():
    await connect_db()
    await ensure_seed_data()
    await close_db()
    print("Seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
