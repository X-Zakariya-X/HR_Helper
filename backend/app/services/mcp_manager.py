import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import settings
from app.database import get_db

MCP_SERVERS_DIR = Path(__file__).resolve().parent.parent / "mcp_servers"

SERVER_FILES = {
    "gmail": MCP_SERVERS_DIR / "gmail_server.py",
    "sheets": MCP_SERVERS_DIR / "sheets_server.py",
    "calendar": MCP_SERVERS_DIR / "calendar_server.py",
    "provisioning": MCP_SERVERS_DIR / "provisioning_server.py",
}


async def _invoke_stdio_mcp(server_params: StdioServerParameters, tool_name: str, arguments: dict) -> dict:
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tool_result = await session.call_tool(tool_name, arguments)
            text_payload = ""
            if tool_result.content:
                text_payload = getattr(tool_result.content[0], "text", "") or str(
                    tool_result.content[0]
                )
            try:
                return json.loads(text_payload)
            except Exception:
                return {"raw": text_payload, "mode": "demo"}


def _run_mcp_in_proactor_thread(server_params: StdioServerParameters, tool_name: str, arguments: dict) -> dict:
    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()
    else:
        loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(_invoke_stdio_mcp(server_params, tool_name, arguments))
    finally:
        loop.close()


async def get_integration_settings() -> dict:
    db = get_db()
    doc = await db.system_settings.find_one({"key": "integrations"})
    if not doc:
        return {
            "demo_mode": settings.DEMO_MODE,
            "gmail_enabled": True,
            "sheets_enabled": True,
            "calendar_enabled": True,
            "provisioning_enabled": True,
            "google_sheets_spreadsheet_id": settings.GOOGLE_SHEETS_SPREADSHEET_ID,
            "google_calendar_id": settings.GOOGLE_CALENDAR_ID,
        }
    return doc.get("value", {})


async def call_mcp_tool(
    server_key: str,
    tool_name: str,
    arguments: dict,
    onboarding_id: str = "",
    actor_email: str = "system@acevector.ai",
) -> dict:
    if server_key not in SERVER_FILES:
        raise ValueError(f"Unknown MCP server: {server_key}")

    cfg = await get_integration_settings()
    enabled_key = f"{server_key}_enabled"
    if not cfg.get(enabled_key, True):
        result = {
            "server": f"{server_key}-mcp",
            "action": tool_name,
            "mode": "disabled",
            "simulated": True,
            "message": f"Integration '{server_key}' is disabled by Admin.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await _log_mcp_action(server_key, tool_name, arguments, result, onboarding_id, actor_email)
        return result

    env = os.environ.copy()
    env["DEMO_MODE"] = "true" if cfg.get("demo_mode", settings.DEMO_MODE) else "false"
    if settings.GMAIL_CREDENTIALS_JSON:
        env["GMAIL_CREDENTIALS_JSON"] = settings.GMAIL_CREDENTIALS_JSON
    if cfg.get("google_sheets_spreadsheet_id") or settings.GOOGLE_SHEETS_SPREADSHEET_ID:
        env["GOOGLE_SHEETS_SPREADSHEET_ID"] = (
            cfg.get("google_sheets_spreadsheet_id") or settings.GOOGLE_SHEETS_SPREADSHEET_ID
        )
    if cfg.get("google_calendar_id") or settings.GOOGLE_CALENDAR_ID:
        env["GOOGLE_CALENDAR_ID"] = cfg.get("google_calendar_id") or settings.GOOGLE_CALENDAR_ID
    if settings.PROVISIONING_WEBHOOK_URL:
        env["PROVISIONING_WEBHOOK_URL"] = settings.PROVISIONING_WEBHOOK_URL

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_FILES[server_key])],
        env=env,
    )

    try:
        try:
            parsed = await _invoke_stdio_mcp(server_params, tool_name, arguments)
        except NotImplementedError:
            # Windows uvicorn --reload uses SelectorEventLoop which lacks subprocess support;
            # run the MCP stdio client in a dedicated thread with ProactorEventLoop.
            parsed = await asyncio.to_thread(
                _run_mcp_in_proactor_thread, server_params, tool_name, arguments
            )
    except Exception as exc:
        err_msg = str(exc) or exc.__class__.__name__
        parsed = {
            "server": f"{server_key}-mcp",
            "action": tool_name,
            "error": err_msg,
            "mode": "error",
            "simulated": True,
            "message": f"MCP call failed: {err_msg}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    await _log_mcp_action(server_key, tool_name, arguments, parsed, onboarding_id, actor_email)
    return parsed


async def _log_mcp_action(
    server_key: str,
    tool_name: str,
    arguments: dict,
    result: dict,
    onboarding_id: str,
    actor_email: str,
):
    db = get_db()
    await db.mcp_action_logs.insert_one(
        {
            "server": server_key,
            "tool": tool_name,
            "arguments": arguments,
            "result": result,
            "onboarding_id": onboarding_id,
            "actor_email": actor_email,
            "mode": result.get("mode", "demo"),
            "created_at": datetime.now(timezone.utc),
        }
    )
