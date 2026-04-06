import asyncio
import logging
import sys

from pyrogram import Client
from pyrogram.errors import ApiIdInvalid, AccessTokenInvalid

from config import API_ID, API_HASH, BOT_TOKEN
import database as db
from handlers.start import register_start_handlers
from handlers.admin import register_admin_handlers
from handlers.broadcast import register_broadcast_handlers
from handlers.links import register_link_handlers
from handlers.stats import register_stats_handlers

# ─── Logging setup ────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ─── Bot client ───────────────────────────────────────────────────────────────

app = Client(
    name="episode_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    # session stored in-memory (no file) — suitable for Railway
    in_memory=True,
)

# ─── Register handlers ────────────────────────────────────────────────────────

register_start_handlers(app)
register_admin_handlers(app)
register_broadcast_handlers(app)
register_link_handlers(app)
register_stats_handlers(app)


# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    # Validate config
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.critical("API_ID, API_HASH, and BOT_TOKEN must be set in environment variables.")
        sys.exit(1)

    # Connect to MongoDB
    logger.info("Connecting to MongoDB...")
    await db.connect_db()
    logger.info("MongoDB connected.")

    # Start bot
    logger.info("Starting Episode Bot...")
    try:
        await app.start()
        me = await app.get_me()
        logger.info(f"Bot started: @{me.username} (ID: {me.id})")
        logger.info("Bot is running. Press Ctrl+C to stop.")
        await asyncio.Event().wait()  # Keep running until interrupted
    except ApiIdInvalid:
        logger.critical("Invalid API_ID or API_HASH. Check your environment variables.")
        sys.exit(1)
    except AccessTokenInvalid:
        logger.critical("Invalid BOT_TOKEN. Check your environment variables.")
        sys.exit(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.info("Shutdown signal received.")
    finally:
        logger.info("Stopping bot...")
        await app.stop()
        await db.close_db()
        logger.info("Bot stopped cleanly.")


if __name__ == "__main__":
    asyncio.run(main())
