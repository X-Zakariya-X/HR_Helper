from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import close_db, connect_db, db_manager
from app.routers import admin_router, auth_router, employee_router, hr_router
from seed import ensure_seed_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    await ensure_seed_data()
    yield
    await close_db()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(employee_router.router)
app.include_router(hr_router.router)
app.include_router(admin_router.router)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database_mode": "mongomock" if db_manager.using_mock else "mongodb",
        "demo_mode": settings.DEMO_MODE,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
    }
