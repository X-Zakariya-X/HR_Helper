import logging
from motor.motor_asyncio import AsyncIOMotorClient
from mongomock_motor import AsyncMongoMockClient
from app.config import settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    client = None
    db = None
    using_mock: bool = False


db_manager = DatabaseManager()


async def connect_db():
    try:
        client = AsyncIOMotorClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=2500,
        )
        await client.admin.command("ping")
        db_manager.client = client
        db_manager.db = client[settings.MONGODB_DB]
        db_manager.using_mock = False
        logger.info("Connected to MongoDB at %s", settings.MONGODB_URI)
    except Exception as exc:
        if not settings.USE_MONGOMOCK_FALLBACK:
            raise RuntimeError(f"MongoDB connection failed: {exc}") from exc
        logger.warning(
            "MongoDB not reachable (%s). Falling back to in-memory mongomock-motor.",
            exc,
        )
        client = AsyncMongoMockClient()
        db_manager.client = client
        db_manager.db = client[settings.MONGODB_DB]
        db_manager.using_mock = True

    await ensure_indexes()


async def ensure_indexes():
    db = get_db()
    await db.users.create_index("email", unique=True)
    await db.onboarding_requests.create_index("personal_email", unique=True)
    await db.onboarding_requests.create_index("employee_user_id")
    await db.onboarding_tasks.create_index("onboarding_id")
    await db.documents.create_index("onboarding_id")
    await db.provisioning_requests.create_index("onboarding_id")
    await db.induction_events.create_index("onboarding_id")
    await db.audit_logs.create_index("created_at")


async def close_db():
    if db_manager.client is not None:
        db_manager.client.close()


def get_db():
    if db_manager.db is None:
        raise RuntimeError("Database is not initialized")
    return db_manager.db
