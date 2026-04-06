import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, Application
from telegram.constants import ParseMode

import database as db
from utils.helpers import owner_only

logger = logging.getLogger(__name__)


def register_stats_handlers(app: Application):
    app.add_handler(CommandHandler("epstats", episode_stats_handler))
    app.add_handler(CommandHandler("linkstats", link_stats_handler))


@owner_only
async def episode_stats_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    episodes = await db.get_all_episodes()
    if not episodes:
        await update.message.reply_text("📭 No episodes tracked yet.")
        return

    text = "🎬 *Detailed Episode Statistics:*\n\n"
    for ep in sorted(episodes, key=lambda x: x.get("total_claims", 0), reverse=True):
        text += (
            f"📺 *{ep['episode_tag']}*\n"
            f"   Claims: *{ep.get('total_claims', 0)}*\n"
            f"   Has Media: {'✅' if ep.get('file_id') else '❌'}\n\n"
        )
    if len(text) > 4000:
        text = text[:4000] + "\n_(truncated)_"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


@owner_only
async def link_stats_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    links = await db.get_all_links()
    if not links:
        await update.message.reply_text("📭 No links yet.")
        return

    links_sorted = sorted(links, key=lambda x: x.get("clicks", 0), reverse=True)
    text = "📊 *Link Click Statistics:*\n\n"
    for link in links_sorted:
        text += (
            f"🔗 `{link['link_id']}`\n"
            f"   Episode: *{link['episode_tag']}*\n"
            f"   Clicks: *{link['clicks']}*\n"
            f"   Campaign: {link.get('campaign') or 'N/A'}\n\n"
        )
    if len(text) > 4000:
        text = text[:4000] + "\n_(truncated)_"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)
