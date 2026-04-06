import asyncio
import logging
import sys

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from config import API_ID, API_HASH, BOT_TOKEN, OWNER_ID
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


# ─── Main ─────────────────────────────────────────────────────────────────────

async def post_init(application: Application):
    """Called after the application starts — connect to DB."""
    await db.connect_db()
    me = await application.bot.get_me()
    logger.info(f"Bot started: @{me.username} (ID: {me.id})")


async def post_shutdown(application: Application):
    """Called on shutdown — close DB."""
    await db.close_db()


def main():
    if not BOT_TOKEN:
        logger.critical("BOT_TOKEN must be set in environment variables.")
        sys.exit(1)

    # Build the application
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Register all handlers
    register_start_handlers(app)
    register_admin_handlers(app)
    register_broadcast_handlers(app)
    register_link_handlers(app)
    register_stats_handlers(app)

    logger.info("Starting Episode Bot with long-polling...")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,  # Skip messages sent while bot was offline
    )


if __name__ == "__main__":
    main()
