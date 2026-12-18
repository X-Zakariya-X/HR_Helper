import json
import os
from datetime import datetime, timezone
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("account-provisioning-mcp")


def _is_live() -> bool:
    webhook = os.getenv("PROVISIONING_WEBHOOK_URL", "").strip()
    demo = os.getenv("DEMO_MODE", "true").lower() == "true"
    return bool(webhook) and not demo


@mcp.tool()
def provision_account(
    employee_email: str,
    employee_name: str,
    system_name: str,
    target_identifier: str,
    approved_by: str,
) -> str:
    """Provision an approved corporate account or tool access via identity integration."""
    live = _is_live()
    if live:
        webhook = os.getenv("PROVISIONING_WEBHOOK_URL", "").strip()
        try:
            resp = httpx.post(
                webhook,
                json={
                    "employee_email": employee_email,
                    "employee_name": employee_name,
                    "system_name": system_name,
                    "target_identifier": target_identifier,
                    "approved_by": approved_by,
                },
                timeout=10.0,
            )
            resp.raise_for_status()
            return json.dumps(
                {
                    "server": "account-provisioning-mcp",
                    "action": "provision_account",
                    "employee_email": employee_email,
                    "employee_name": employee_name,
                    "system_name": system_name,
                    "target_identifier": target_identifier,
                    "approved_by": approved_by,
                    "mode": "live",
                    "account_created": True,
                    "simulated": False,
                    "status": "Provisioned",
                    "message": f"Provisioned {system_name} ({target_identifier}) via identity provider.",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        except Exception as exc:
            return json.dumps(
                {
                    "server": "account-provisioning-mcp",
                    "action": "provision_account",
                    "employee_email": employee_email,
                    "system_name": system_name,
                    "mode": "error",
                    "account_created": False,
                    "simulated": False,
                    "status": "Pending Approval",
                    "message": f"Identity provider webhook failed: {exc}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    # Never claim a real external account was created unless an authorized integration confirms execution
    return json.dumps(
        {
            "server": "account-provisioning-mcp",
            "action": "provision_account",
            "employee_email": employee_email,
            "employee_name": employee_name,
            "system_name": system_name,
            "target_identifier": target_identifier,
            "approved_by": approved_by,
            "mode": "demo",
            "account_created": False,
            "simulated": True,
            "status": "Simulated (Demo Mode)",
            "message": f"[DEMO MODE] Simulated provisioning for {system_name} ({target_identifier}); no external account created.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
