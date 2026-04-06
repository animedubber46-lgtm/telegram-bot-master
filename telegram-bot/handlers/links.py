import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, Application
from telegram.constants import ParseMode

import database as db
from utils.helpers import owner_only, generate_link_id, build_deep_link

logger = logging.getLogger(__name__)


def register_link_handlers(app: Application):
    app.add_handler(CommandHandler("linkinfo", linkinfo_handler))
    app.add_handler(CommandHandler("clonelink", clonelink_handler))


@owner_only
async def linkinfo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/linkinfo <link_id>`", parse_mode=ParseMode.MARKDOWN)
        return

    link_id = context.args[0].strip()
    link = await db.get_link(link_id)
    if not link:
        await update.message.reply_text(f"❌ Link `{link_id}` not found.", parse_mode=ParseMode.MARKDOWN)
        return

    me = await context.bot.get_me()
    deep_link = build_deep_link(me.username, link_id)
    status = "✅ Active" if link.get("active") else "❌ Inactive"
    has_media = "Yes" if link.get("file_id") else "No"

    text = (
        f"🔗 *Link Info: `{link_id}`*\n\n"
        f"🎬 Episode: *{link['episode_tag']}*\n"
        f"📢 Campaign: {link.get('campaign') or 'N/A'}\n"
        f"💬 Custom Message: _{link.get('custom_message', 'N/A')}_\n"
        f"🎛 Button Text: {link.get('button_text') or 'N/A'}\n"
        f"📁 Media Attached: {has_media}\n"
        f"📊 Clicks: *{link['clicks']}*\n"
        f"📌 Status: {status}\n"
        f"📅 Created: {link['created_at'].strftime('%Y-%m-%d %H:%M')}\n\n"
        f"🔗 Deep Link:\n`{deep_link}`"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


@owner_only
async def clonelink_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/clonelink <source_link_id>`", parse_mode=ParseMode.MARKDOWN)
        return

    source_id = context.args[0].strip()
    source = await db.get_link(source_id)
    if not source:
        await update.message.reply_text(f"❌ Link `{source_id}` not found.", parse_mode=ParseMode.MARKDOWN)
        return

    new_link_id = generate_link_id()
    await db.create_link(
        link_id=new_link_id,
        episode_tag=source["episode_tag"],
        custom_message=source.get("custom_message", ""),
        file_id=source.get("file_id", ""),
        file_type=source.get("file_type", ""),
        caption=source.get("caption", ""),
        button_text=source.get("button_text", ""),
        campaign=source.get("campaign", ""),
        created_by=update.effective_user.id,
    )

    me = await context.bot.get_me()
    deep_link = build_deep_link(me.username, new_link_id)

    await update.message.reply_text(
        f"✅ *Link Cloned!*\n\n"
        f"Original: `{source_id}`\n"
        f"New Link ID: `{new_link_id}`\n"
        f"Episode: *{source['episode_tag']}*\n\n"
        f"🔗 New Deep Link:\n`{deep_link}`",
        parse_mode=ParseMode.MARKDOWN,
    )
