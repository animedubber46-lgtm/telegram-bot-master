import asyncio
import logging
import uuid
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, Application
from telegram.error import Forbidden, BadRequest

import database as db
from config import OWNER_ID
from utils.helpers import owner_only, get_file_id_and_type, send_media_by_type

logger = logging.getLogger(__name__)

BROADCAST_DELAY = 0.05


def register_broadcast_handlers(app: Application):
    app.add_handler(CommandHandler("broadcast", broadcast_handler))


@owner_only
async def broadcast_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /broadcast all | <text>
    /broadcast episode | <episode_tag> | <text>
    /broadcast link | <link_id> | <text>

    Or reply to a media message with target as the text arg.
    """
    raw = " ".join(context.args) if context.args else ""
    if not raw:
        await update.message.reply_text(
            "📣 *Broadcast Usage:*\n\n"
            "`/broadcast all | <message text>`\n"
            "`/broadcast episode | <episode_tag> | <message text>`\n"
            "`/broadcast link | <link_id> | <message text>`\n\n"
            "*Or reply to a media file with:*\n"
            "`/broadcast all`\n"
            "`/broadcast episode | <episode_tag>`\n"
            "`/broadcast link | <link_id>`",
            parse_mode="Markdown",
        )
        return

    parts = [p.strip() for p in raw.split("|")]
    target_type = parts[0].lower()

    if target_type == "all":
        user_ids = await db.get_all_user_ids()
        target_label = "All Users"
        broadcast_text = parts[1] if len(parts) > 1 else None
    elif target_type == "episode":
        if len(parts) < 2:
            await update.message.reply_text("❌ Missing episode tag.")
            return
        episode_tag = parts[1]
        user_ids = await db.get_users_by_episode(episode_tag)
        target_label = f"Episode: {episode_tag}"
        broadcast_text = parts[2] if len(parts) > 2 else None
    elif target_type == "link":
        if len(parts) < 2:
            await update.message.reply_text("❌ Missing link ID.")
            return
        link_id = parts[1]
        user_ids = await db.get_users_by_link(link_id)
        target_label = f"Link: {link_id}"
        broadcast_text = parts[2] if len(parts) > 2 else None
    else:
        await update.message.reply_text("❌ Unknown target. Use `all`, `episode`, or `link`.", parse_mode="Markdown")
        return

    if not user_ids:
        await update.message.reply_text(f"📭 No users found for target: *{target_label}*", parse_mode="Markdown")
        return

    # Check for replied media
    replied = update.message.reply_to_message
    file_id, file_type = None, None
    media_caption = None
    if replied:
        file_id, file_type = get_file_id_and_type(replied)
        media_caption = replied.caption or broadcast_text or ""

    if not broadcast_text and not file_id:
        await update.message.reply_text("❌ Please provide a message text or reply to a media file.")
        return

    status_msg = await update.message.reply_text(
        f"📣 *Starting Broadcast*\n\n"
        f"🎯 Target: *{target_label}*\n"
        f"👥 Recipients: *{len(user_ids)}*\n\n"
        f"⏳ Please wait...",
        parse_mode="Markdown",
    )

    sent = 0
    failed = 0
    broadcast_id = str(uuid.uuid4())[:8]

    for uid in user_ids:
        try:
            if file_id and file_type:
                await send_media_by_type(context.bot, uid, file_id, file_type, media_caption)
            else:
                await context.bot.send_message(uid, broadcast_text, parse_mode="Markdown")
            sent += 1
        except Forbidden:
            failed += 1
        except BadRequest:
            failed += 1
        except Exception as e:
            logger.error(f"Broadcast failed for {uid}: {e}")
            failed += 1
        await asyncio.sleep(BROADCAST_DELAY)

    await db.log_broadcast(broadcast_id, sent, failed, target_label)

    try:
        await status_msg.edit_text(
            f"✅ *Broadcast Complete!*\n\n"
            f"🎯 Target: *{target_label}*\n"
            f"✅ Sent: *{sent}*\n"
            f"❌ Failed: *{failed}*\n"
            f"📊 Total: *{len(user_ids)}*",
            parse_mode="Markdown",
        )
    except Exception:
        await update.message.reply_text(f"✅ Broadcast done — Sent: *{sent}*, Failed: *{failed}*", parse_mode="Markdown")
