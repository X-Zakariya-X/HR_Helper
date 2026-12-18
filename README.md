# AI-Powered Employee Onboarding Platform (ACEVECTOR)

A functional, minimalistic employee onboarding portal automating the end-to-end onboarding lifecycle using FastAPI, MongoDB, React + Vite + Tailwind CSS, Gemini AI, and Python MCP SDK integrations.

## Architecture

- **Frontend (`frontend/`)**: React 19 + Vite + Tailwind CSS v4 (ES modules) with role-based routing for Employee, Operations (HR), and Admin dashboards.
- **Backend (`backend/`)**: Python FastAPI with JWT authentication, backend-enforced RBAC, Pandas + OpenPyXL Excel validation, PyMuPDF + python-docx document extraction, and Gemini AI (`google-genai`) structured verification & planning.
- **Database**: MongoDB via Motor (`MONGODB_URI`), with automatic fallback to `mongomock-motor` when a local MongoDB instance is not running.
- **MCP Integrations (`backend/app/mcp_servers/`)**: Genuine Python MCP SDK (`FastMCP` + `stdio_client`) servers for:
  - `gmail_server.py` (invitations, document requests, reminders, HR alerts, welcome emails)
  - `sheets_server.py` (onboarding status & task summary sync)
  - `calendar_server.py` (availability checks & induction scheduling)
  - `provisioning_server.py` (corporate email & role-specific access provisioning)

## Running Locally

### 1. Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
On startup, the backend seeds default accounts and creates `sample_candidates.xlsx` in the project root.

### 2. Frontend
```powershell
cd frontend
npm.cmd run dev
```
Open http://localhost:5173 in your browser.

## Demo Accounts

- **Admin**: `admin@acevector.ai` / `Admin@123`
- **Operations (HR)**: `hr@acevector.ai` / `Hr@12345`
- **Seeded Employee**: `siddharth.rao@example.com` / `Emp@12345`

## Demo Mode & Live Credentials

By default (`DEMO_MODE=true` in `backend/.env`), MCP servers run in clearly labelled **Demo Mode** (`Simulated (Demo Mode)`), logging every MCP tool invocation without claiming external accounts were created. Set `GEMINI_API_KEY` and live integration credentials in `backend/.env` (or toggle Demo Mode in the Admin Dashboard) to switch to live execution.
