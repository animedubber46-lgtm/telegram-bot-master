import logging
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    ContextTypes, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, Application
)
from telegram.constants import ParseMode

import database as db
from config import OWNER_ID
from utils.helpers import owner_only, generate_link_id, build_deep_link, get_file_id_and_type

logger = logging.getLogger(__name__)

# State key for storing media upload awaiting link_id
MEDIA_PENDING_KEY = "pending_media"


def register_admin_handlers(app: Application):
    app.add_handler(CommandHandler("panel", panel_handler))
    app.add_handler(CommandHandler("stats", stats_handler))
    app.add_handler(CommandHandler("genlink", genlink_handler))
    app.add_handler(CommandHandler("links", links_handler))
    app.add_handler(CommandHandler("episodes", episodes_handler))
    app.add_handler(CommandHandler("delink", delink_handler))
    app.add_handler(CommandHandler("setmsg", setmsg_handler))
    app.add_handler(CommandHandler("setepisode", setepisode_handler))
    app.add_handler(CommandHandler("ban", ban_handler))
    app.add_handler(CommandHandler("unban", unban_handler))
    app.add_handler(CommandHandler("users", users_handler))
    app.add_handler(CommandHandler("cancel", cancel_handler))

    # Media upload (owner only — handled in message handler below)
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & (filters.VIDEO | filters.Document.ALL | filters.PHOTO | filters.AUDIO),
        media_upload_handler
    ))

    # State text reply for link_id after media upload
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND,
        text_state_handler
    ))

    # Inline callback buttons
    app.add_handler(CallbackQueryHandler(admin_callback, pattern=r"^admin_"))


# ─── /panel ───────────────────────────────────────────────────────────────────

@owner_only
async def panel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
            InlineKeyboardButton("🔗 Links", callback_data="admin_links"),
        ],
        [
            InlineKeyboardButton("🎬 Episodes", callback_data="admin_episodes"),
            InlineKeyboardButton("📣 Broadcast", callback_data="admin_broadcast_menu"),
        ],
        [
            InlineKeyboardButton("➕ Gen Link", callback_data="admin_genlink"),
            InlineKeyboardButton("🚫 Ban User", callback_data="admin_ban_menu"),
        ],
    ])
    await update.message.reply_text(
        "🛠 *Admin Panel*\n\nSelect an action below:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


# ─── /stats ───────────────────────────────────────────────────────────────────

@owner_only
async def stats_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_stats(update.message, context)


async def send_stats(message, context: ContextTypes.DEFAULT_TYPE):
    total = await db.get_total_users()
    daily = await db.get_daily_new_users()
    all_links = await db.get_all_links()
    all_episodes = await db.get_all_episodes()

    link_summary = ""
    for link in all_links[:10]:
        link_summary += f"\n  🔗 `{link['link_id']}` — {link['episode_tag']} — *{link['clicks']}* clicks"

    ep_summary = ""
    for ep in all_episodes[:10]:
        ep_summary += f"\n  🎬 {ep['episode_tag']} — *{ep.get('total_claims', 0)}* claims"

    text = (
        "📊 *Bot Statistics*\n\n"
        f"👥 Total Users: *{total}*\n"
        f"🆕 New Today: *{daily}*\n"
        f"🔗 Total Links: *{len(all_links)}*\n"
        f"🎬 Total Episodes: *{len(all_episodes)}*\n"
    )
    if link_summary:
        text += f"\n*Top Links:*{link_summary}"
    if ep_summary:
        text += f"\n\n*Episodes:*{ep_summary}"

    await message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─── /genlink ─────────────────────────────────────────────────────────────────

@owner_only
async def genlink_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = " ".join(context.args) if context.args else ""
    if not raw:
        await update.message.reply_text(
            "📎 *Generate a New Link*\n\n"
            "Usage:\n"
            "`/genlink episode_tag | custom_message | campaign | button_text`\n\n"
            "Example:\n"
            "`/genlink Episode 10 Hindi Dub | ✅ You got Episode 10! | HindiDub | 🎬 Watch Now`\n\n"
            "_Fields separated by `|`_",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    parts = [p.strip() for p in raw.split("|")]
    episode_tag = parts[0] if len(parts) > 0 else "Unknown Episode"
    custom_message = parts[1] if len(parts) > 1 else f"✅ You got {episode_tag}!"
    campaign = parts[2] if len(parts) > 2 else ""
    button_text = parts[3] if len(parts) > 3 else ""

    link_id = generate_link_id()
    await db.create_link(
        link_id=link_id,
        episode_tag=episode_tag,
        custom_message=custom_message,
        campaign=campaign,
        button_text=button_text,
        created_by=update.effective_user.id,
    )
    await db.upsert_episode(episode_tag)

    me = await context.bot.get_me()
    deep_link = build_deep_link(me.username, link_id)

    await update.message.reply_text(
        f"✅ *Link Created Successfully!*\n\n"
        f"🎬 Episode: *{episode_tag}*\n"
        f"📢 Campaign: {campaign or 'N/A'}\n"
        f"🔑 Link ID: `{link_id}`\n\n"
        f"🔗 *Deep Link:*\n`{deep_link}`\n\n"
        f"Share this link with your users. Each user can click it once.",
        parse_mode=ParseMode.MARKDOWN,
    )


# ─── /links ───────────────────────────────────────────────────────────────────

@owner_only
async def links_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    all_links = await db.get_all_links()
    if not all_links:
        await update.message.reply_text("📭 No links created yet. Use `/genlink` to create one.", parse_mode=ParseMode.MARKDOWN)
        return

    me = await context.bot.get_me()
    text = "🔗 *All Generated Links:*\n\n"
    for link in all_links:
        status = "✅ Active" if link.get("active") else "❌ Inactive"
        text += (
            f"• `{link['link_id']}` — *{link['episode_tag']}*\n"
            f"  Clicks: *{link['clicks']}* | {status}\n"
            f"  `{build_deep_link(me.username, link['link_id'])}`\n\n"
        )
    if len(text) > 4000:
        text = text[:4000] + "\n_(truncated)_"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─── /episodes ────────────────────────────────────────────────────────────────

@owner_only
async def episodes_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    episodes = await db.get_all_episodes()
    if not episodes:
        await update.message.reply_text("📭 No episodes tracked yet.")
        return
    text = "🎬 *Episode Statistics:*\n\n"
    for ep in episodes:
        text += f"• *{ep['episode_tag']}* — {ep.get('total_claims', 0)} claims\n"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─── /delink ──────────────────────────────────────────────────────────────────

@owner_only
async def delink_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/delink <link_id>`", parse_mode=ParseMode.MARKDOWN)
        return
    link_id = context.args[0].strip()
    link = await db.get_link(link_id)
    if not link:
        await update.message.reply_text(f"❌ Link `{link_id}` not found.", parse_mode=ParseMode.MARKDOWN)
        return
    await db.delete_link(link_id)
    await update.message.reply_text(f"🗑 Link `{link_id}` ({link['episode_tag']}) has been deleted.", parse_mode=ParseMode.MARKDOWN)


# ─── /setmsg ──────────────────────────────────────────────────────────────────

@owner_only
async def setmsg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = " ".join(context.args) if context.args else ""
    if "|" not in raw:
        await update.message.reply_text(
            "Usage: `/setmsg <link_id> | <new custom message>`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return
    parts = raw.split("|", 1)
    link_id = parts[0].strip()
    new_msg = parts[1].strip()
    link = await db.get_link(link_id)
    if not link:
        await update.message.reply_text(f"❌ Link `{link_id}` not found.", parse_mode=ParseMode.MARKDOWN)
        return
    from database import db as _db
    await _db.links.update_one({"link_id": link_id}, {"$set": {"custom_message": new_msg}})
    await update.message.reply_text(f"✅ Custom message updated for link `{link_id}`.", parse_mode=ParseMode.MARKDOWN)


# ─── /setepisode ──────────────────────────────────────────────────────────────

@owner_only
async def setepisode_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = " ".join(context.args) if context.args else ""
    if "|" not in raw:
        await update.message.reply_text("Usage: `/setepisode <link_id> | <episode_tag>`", parse_mode=ParseMode.MARKDOWN)
        return
    parts = raw.split("|", 1)
    link_id = parts[0].strip()
    episode_tag = parts[1].strip()
    link = await db.get_link(link_id)
    if not link:
        await update.message.reply_text(f"❌ Link `{link_id}` not found.", parse_mode=ParseMode.MARKDOWN)
        return
    from database import db as _db
    await _db.links.update_one({"link_id": link_id}, {"$set": {"episode_tag": episode_tag}})
    await db.upsert_episode(episode_tag)
    await update.message.reply_text(f"✅ Link `{link_id}` is now tagged to episode *{episode_tag}*.", parse_mode=ParseMode.MARKDOWN)


# ─── /ban and /unban ──────────────────────────────────────────────────────────

@owner_only
async def ban_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/ban <user_id>`", parse_mode=ParseMode.MARKDOWN)
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ Invalid user ID.")
        return
    await db.ban_user(target_id)
    await update.message.reply_text(f"🚫 User `{target_id}` has been banned.", parse_mode=ParseMode.MARKDOWN)


@owner_only
async def unban_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/unban <user_id>`", parse_mode=ParseMode.MARKDOWN)
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ Invalid user ID.")
        return
    await db.unban_user(target_id)
    await update.message.reply_text(f"✅ User `{target_id}` has been unbanned.", parse_mode=ParseMode.MARKDOWN)


# ─── /users ───────────────────────────────────────────────────────────────────

@owner_only
async def users_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total = await db.get_total_users()
    daily = await db.get_daily_new_users()
    cursor = await db.get_all_users_cursor()
    lines = []
    async for user in cursor:
        un = f"@{user['username']}" if user.get("username") else "no_username"
        joined = user["joined_at"].strftime("%Y-%m-%d") if user.get("joined_at") else "N/A"
        lines.append(f"`{user['user_id']}` | {user.get('first_name','N/A')} | {un} | {joined}")

    header = f"👥 *Total Users: {total}* (Today: {daily})\n\n"
    body = "\n".join(lines[:100])
    if len(lines) > 100:
        body += f"\n\n_...and {len(lines) - 100} more_"
    text = header + body
    if len(text) > 4000:
        text = text[:4000] + "\n_(truncated)_"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─── /cancel ──────────────────────────────────────────────────────────────────

async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    context.user_data.pop(MEDIA_PENDING_KEY, None)
    await update.message.reply_text("❌ Action cancelled.")


# ─── Media upload for episode ──────────────────────────────────────────────────

async def media_upload_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    msg = update.message
    file_id, file_type = get_file_id_and_type(msg)
    if not file_id:
        return

    caption = msg.caption or ""
    context.user_data[MEDIA_PENDING_KEY] = {
        "file_id": file_id,
        "file_type": file_type,
        "caption": caption,
    }

    await msg.reply_text(
        f"📁 *Media received!*\n\n"
        f"Type: `{file_type}`\n\n"
        f"Now send me the *link ID* to attach this media to.\n"
        f"You can paste just the ID _or_ the full deep link:\n"
        f"`HYbZeWNfYZvY`  _or_  `https://t.me/...?start=HYbZeWNfYZvY`\n\n"
        f"Or send /cancel to abort.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def text_state_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import re
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        return

    pending = context.user_data.get(MEDIA_PENDING_KEY)
    if not pending:
        return

    raw = update.message.text.strip()

    # Accept full deep-link URLs — extract just the payload after ?start=
    url_match = re.search(r'[?&]start=([A-Za-z0-9_-]+)', raw)
    link_id = url_match.group(1) if url_match else raw

    link = await db.get_link(link_id)
    if not link:
        await update.message.reply_text(
            f"❌ Link `{link_id}` not found. Try again or /cancel.\n\n"
            f"_You can send just the ID (e.g. `HYbZeWNfYZvY`) or paste the full link._",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    await db.update_link_file(link_id, pending["file_id"], pending["file_type"], pending["caption"])
    await db.upsert_episode(link["episode_tag"], pending["file_id"], pending["file_type"], pending["caption"])
    context.user_data.pop(MEDIA_PENDING_KEY, None)

    await update.message.reply_text(
        f"✅ Media attached to link `{link_id}` (Episode: *{link['episode_tag']}*).\n\n"
        f"Users who claim this link will now receive the media.",
        parse_mode=ParseMode.MARKDOWN,
    )


# ─── Inline callback buttons ───────────────────────────────────────────────────

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != OWNER_ID:
        await query.answer("🚫 Access denied.", show_alert=True)
        return

    await query.answer()
    data = query.data

    if data == "admin_stats":
        await send_stats(query.message, context)
    elif data == "admin_links":
        all_links = await db.get_all_links()
        if not all_links:
            await query.message.reply_text("📭 No links yet.")
        else:
            me = await context.bot.get_me()
            text = "🔗 *Links:*\n\n"
            for link in all_links[:20]:
                text += f"• `{link['link_id']}` — {link['episode_tag']} — {link['clicks']} clicks\n"
            await query.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)
    elif data == "admin_episodes":
        episodes = await db.get_all_episodes()
        if not episodes:
            await query.message.reply_text("📭 No episodes.")
        else:
            text = "🎬 *Episodes:*\n\n"
            for ep in episodes:
                text += f"• *{ep['episode_tag']}* — {ep.get('total_claims', 0)} claims\n"
            await query.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)
    elif data == "admin_genlink":
        await query.message.reply_text(
            "Use the command:\n"
            "`/genlink episode_tag | custom_message | campaign | button_text`",
            parse_mode=ParseMode.MARKDOWN,
        )
    elif data == "admin_broadcast_menu":
        await query.message.reply_text(
            "Use the command:\n"
            "`/broadcast all | <message>`\n"
            "`/broadcast episode | <episode_tag> | <message>`\n"
            "`/broadcast link | <link_id> | <message>`",
            parse_mode=ParseMode.MARKDOWN,
        )
    elif data == "admin_ban_menu":
        await query.message.reply_text("Use `/ban <user_id>` or `/unban <user_id>`.", parse_mode=ParseMode.MARKDOWN)
