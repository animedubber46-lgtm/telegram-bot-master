import logging
import sys

from telegram import Update, BotCommand, BotCommandScopeChat
from telegram.ext import Application

from config import BOT_TOKEN, OWNER_ID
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

# ─── Commands shown to regular users ──────────────────────────────────────────

USER_COMMANDS = [
    BotCommand("start", "▶️ Start the bot / claim your episode"),
]

# ─── Commands shown to the owner ──────────────────────────────────────────────

OWNER_COMMANDS = [
    BotCommand("start",      "▶️ Start the bot"),
    BotCommand("panel",      "🛠 Open admin panel"),
    BotCommand("stats",      "📊 View bot statistics"),
    BotCommand("genlink",    "➕ Generate a new episode link"),
    BotCommand("links",      "🔗 List all generated links"),
    BotCommand("linkinfo",   "🔍 Get info about a specific link"),
    BotCommand("clonelink",  "📋 Clone an existing link"),
    BotCommand("delink",     "🗑 Delete a link"),
    BotCommand("setmsg",     "✏️ Set custom message for a link"),
    BotCommand("setepisode", "🎬 Assign episode tag to a link"),
    BotCommand("episodes",   "📺 List all episodes"),
    BotCommand("epstats",    "📈 Detailed episode statistics"),
    BotCommand("linkstats",  "📉 Detailed link click statistics"),
    BotCommand("broadcast",  "📣 Broadcast message to users"),
    BotCommand("users",      "👥 View all registered users"),
    BotCommand("ban",        "🚫 Ban a user"),
    BotCommand("unban",      "✅ Unban a user"),
    BotCommand("cancel",     "❌ Cancel current action"),
]


# ─── Lifecycle hooks ──────────────────────────────────────────────────────────

async def post_init(application: Application):
    """Connect to DB and set bot commands after startup."""
    # Connect MongoDB
    await db.connect_db()

    bot = application.bot
    me = await bot.get_me()
    logger.info(f"Bot started: @{me.username} (ID: {me.id})")

    # Set commands for all users (only /start visible)
    await bot.set_my_commands(USER_COMMANDS)

    # Set full command list visible only to owner
    try:
        await bot.set_my_commands(
            OWNER_COMMANDS,
            scope=BotCommandScopeChat(chat_id=OWNER_ID),
        )
        logger.info(f"Owner command menu set for user ID {OWNER_ID}.")
    except Exception as e:
        logger.warning(f"Could not set owner commands: {e}")


async def post_shutdown(application: Application):
    """Close DB on shutdown."""
    await db.close_db()


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    if not BOT_TOKEN:
        logger.critical("BOT_TOKEN must be set in environment variables.")
        sys.exit(1)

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
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
