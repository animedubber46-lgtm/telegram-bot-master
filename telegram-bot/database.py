import logging
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_URI, DB_NAME

logger = logging.getLogger(__name__)

client = None
db = None


async def connect_db():
    """Connect to MongoDB."""
    global client, db
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]
    # Create indexes for performance
    await db.users.create_index("user_id", unique=True)
    await db.links.create_index("link_id", unique=True)
    await db.click_logs.create_index([("user_id", 1), ("link_id", 1)])
    await db.episodes.create_index("episode_tag", unique=True)
    logger.info("Connected to MongoDB and indexes ensured.")


async def close_db():
    """Close MongoDB connection."""
    if client:
        client.close()


# ─── Users ────────────────────────────────────────────────────────────────────

async def get_user(user_id: int):
    return await db.users.find_one({"user_id": user_id})


async def upsert_user(user_id: int, first_name: str, username: str = None) -> bool:
    """Insert user if new. Returns True if newly created."""
    existing = await db.users.find_one({"user_id": user_id})
    if existing:
        # Update name/username in case they changed
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"first_name": first_name, "username": username}}
        )
        return False
    now = datetime.now(timezone.utc)
    await db.users.insert_one({
        "user_id": user_id,
        "first_name": first_name,
        "username": username,
        "joined_at": now,
        "banned": False,
        "claimed_links": [],
        "claimed_episodes": [],
    })
    return True


async def get_total_users() -> int:
    return await db.users.count_documents({})


async def get_daily_new_users() -> int:
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return await db.users.count_documents({"joined_at": {"$gte": today}})


async def is_user_banned(user_id: int) -> bool:
    user = await db.users.find_one({"user_id": user_id})
    return bool(user and user.get("banned"))


async def ban_user(user_id: int):
    await db.users.update_one({"user_id": user_id}, {"$set": {"banned": True}}, upsert=True)


async def unban_user(user_id: int):
    await db.users.update_one({"user_id": user_id}, {"$set": {"banned": False}})


async def get_all_user_ids() -> list:
    cursor = db.users.find({"banned": {"$ne": True}}, {"user_id": 1})
    return [doc["user_id"] async for doc in cursor]


async def get_all_users_cursor():
    return db.users.find({}, {"user_id": 1, "first_name": 1, "username": 1, "joined_at": 1})


# ─── Links ────────────────────────────────────────────────────────────────────

async def create_link(link_id: str, episode_tag: str, custom_message: str,
                      file_id: str = None, file_type: str = None,
                      caption: str = None, button_text: str = None,
                      campaign: str = None, created_by: int = None):
    now = datetime.now(timezone.utc)
    await db.links.insert_one({
        "link_id": link_id,
        "episode_tag": episode_tag,
        "campaign": campaign or "",
        "custom_message": custom_message,
        "button_text": button_text or "",
        "file_id": file_id or "",
        "file_type": file_type or "",
        "caption": caption or "",
        "clicks": 0,
        "created_at": now,
        "created_by": created_by,
        "active": True,
    })


async def get_link(link_id: str):
    return await db.links.find_one({"link_id": link_id})


async def get_all_links() -> list:
    cursor = db.links.find({})
    return [doc async for doc in cursor]


async def increment_link_clicks(link_id: str):
    await db.links.update_one({"link_id": link_id}, {"$inc": {"clicks": 1}})


async def delete_link(link_id: str):
    await db.links.delete_one({"link_id": link_id})


async def update_link_file(link_id: str, file_id: str, file_type: str, caption: str = None):
    await db.links.update_one(
        {"link_id": link_id},
        {"$set": {"file_id": file_id, "file_type": file_type, "caption": caption or ""}}
    )


# ─── Click Logs ───────────────────────────────────────────────────────────────

async def has_user_clicked_link(user_id: int, link_id: str) -> bool:
    doc = await db.click_logs.find_one({"user_id": user_id, "link_id": link_id})
    return doc is not None


async def log_click(user_id: int, link_id: str, episode_tag: str):
    now = datetime.now(timezone.utc)
    await db.click_logs.insert_one({
        "user_id": user_id,
        "link_id": link_id,
        "episode_tag": episode_tag,
        "clicked_at": now,
    })
    # Also record in user's claimed_links and claimed_episodes
    await db.users.update_one(
        {"user_id": user_id},
        {
            "$addToSet": {
                "claimed_links": link_id,
                "claimed_episodes": episode_tag,
            }
        }
    )


async def get_users_by_episode(episode_tag: str) -> list:
    cursor = db.click_logs.find({"episode_tag": episode_tag}, {"user_id": 1})
    ids = list({doc["user_id"] async for doc in cursor})
    return ids


async def get_users_by_link(link_id: str) -> list:
    cursor = db.click_logs.find({"link_id": link_id}, {"user_id": 1})
    ids = list({doc["user_id"] async for doc in cursor})
    return ids


# ─── Episodes ─────────────────────────────────────────────────────────────────

async def upsert_episode(episode_tag: str, file_id: str = None, file_type: str = None, caption: str = None):
    now = datetime.now(timezone.utc)
    await db.episodes.update_one(
        {"episode_tag": episode_tag},
        {
            "$setOnInsert": {"created_at": now, "total_claims": 0},
            "$set": {k: v for k, v in {
                "file_id": file_id,
                "file_type": file_type,
                "caption": caption,
            }.items() if v is not None},
        },
        upsert=True,
    )


async def increment_episode_claims(episode_tag: str):
    await db.episodes.update_one(
        {"episode_tag": episode_tag},
        {"$inc": {"total_claims": 1}},
        upsert=True,
    )


async def get_all_episodes() -> list:
    cursor = db.episodes.find({})
    return [doc async for doc in cursor]


async def get_episode(episode_tag: str):
    return await db.episodes.find_one({"episode_tag": episode_tag})


# ─── Settings ─────────────────────────────────────────────────────────────────

async def get_setting(key: str, default=None):
    doc = await db.settings.find_one({"key": key})
    return doc["value"] if doc else default


async def set_setting(key: str, value):
    await db.settings.update_one(
        {"key": key},
        {"$set": {"value": value}},
        upsert=True,
    )


# ─── Broadcast Logs ───────────────────────────────────────────────────────────

async def log_broadcast(broadcast_id: str, sent: int, failed: int, target: str):
    now = datetime.now(timezone.utc)
    await db.broadcast_logs.insert_one({
        "broadcast_id": broadcast_id,
        "sent": sent,
        "failed": failed,
        "target": target,
        "created_at": now,
    })
