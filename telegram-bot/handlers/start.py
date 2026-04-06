import logging
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, CommandHandler, Application
from telegram.constants import ParseMode

import database as db
from config import OWNER_ID
from utils.animations import animate_text, animate_loading
from utils.helpers import send_media_by_type, build_deep_link

logger = logging.getLogger(__name__)


def register_start_handlers(app: Application):
    app.add_handler(CommandHandler("start", start_handler))


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await _start_inner(update, context)
    except Exception as e:
        logger.exception(f"Error in start_handler: {e}")
        try:
            await update.message.reply_text("⚠️ An error occurred. Please try again.")
        except Exception:
            pass


async def _start_inner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    msg = update.message

    # Check ban
    if await db.is_user_banned(user_id):
        await msg.reply_text(
            "🚫 *You have been banned from using this bot.*\n"
            "Contact the owner if you believe this is a mistake.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    # Register user
    is_new = await db.upsert_user(
        user_id=user_id,
        first_name=user.first_name or "",
        username=user.username,
    )

    if is_new:
        await notify_owner_new_user(context, user)

    # Check for deep link payload
    payload = context.args[0].strip() if context.args else None

    if payload:
        await handle_link_payload(update, context, user_id, payload)
    else:
        await show_welcome(update, context, user.first_name or "Friend")


async def show_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE, first_name: str):
    anim_msg = await animate_text(update.message, context)

    welcome_text = (
        f"👋 *Welcome, {first_name}!*\n\n"
        "🎬 This is the *Episode Bot* — your exclusive source for anime episodes.\n\n"
        "📌 Use the links provided by the owner to claim your episodes.\n"
        "🔗 Each link gives you access to a specific episode — *one claim per link*.\n\n"
        "💬 If you have any issues, contact the bot owner."
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Updates Channel", url="https://t.me/+tU57Z7o0Az5mZThl")],
        [InlineKeyboardButton("🆘 Support", url="https://t.me/Shivam_Animes")],
    ])

    try:
        await anim_msg.edit_text(welcome_text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
    except Exception:
        await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)


async def handle_link_payload(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, payload: str):
    msg = update.message
    link = await db.get_link(payload)

    if not link or not link.get("active"):
        await msg.reply_text(
            "❌ *Invalid or expired link.*\n\n"
            "This link does not exist or has been removed.\n"
            "Please contact the content provider for a valid link.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    link_id = link["link_id"]
    episode_tag = link["episode_tag"]
    is_owner = (user_id == OWNER_ID)

    # Owner can always preview a link without consuming it
    if not is_owner:
        if await db.has_user_clicked_link(user_id, link_id):
            await msg.reply_text(
                f"❌ *Already Claimed!*\n\n"
                f"You have already claimed *{episode_tag}* from this link.\n"
                f"Each link can only be used once per user.\n\n"
                f"📌 Look out for new episode links!",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

    anim_msg = await animate_loading(msg, context)

    if not is_owner:
        await db.log_click(user_id, link_id, episode_tag)
        await db.increment_link_clicks(link_id)
        await db.increment_episode_claims(episode_tag)
    else:
        # Owner preview — show a badge so it's clear this is a test
        try:
            await msg.reply_text(
                f"🔍 *Owner Preview Mode*\n\n"
                f"Link: `{link_id}`\n"
                f"Episode: *{episode_tag}*\n"
                f"Active: {'✅' if link.get('active') else '❌'}\n"
                f"Has media: {'✅' if link.get('file_id') else '❌ (no media yet)'}\n\n"
                f"_This preview is not logged and does not consume the link._",
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass

    success_text = link.get("custom_message") or (
        f"✅ *Congratulations!*\n\n"
        f"You have successfully claimed access to *{episode_tag}*!\n"
        f"Your episode is being delivered now... 🎬"
    )

    button_text = link.get("button_text") or ""
    keyboard = None
    if button_text:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(button_text, callback_data=f"claimed_{link_id}")]
        ])

    try:
        await anim_msg.edit_text(success_text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
    except Exception:
        await msg.reply_text(success_text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

    file_id = link.get("file_id") or ""
    file_type = link.get("file_type") or ""
    caption = link.get("caption") or f"🎬 *{episode_tag}*\n\nEnjoy the episode!"

    if file_id and file_type:
        try:
            await send_media_by_type(context.bot, msg.chat_id, file_id, file_type, caption)
        except Exception as e:
            logger.error(f"Failed to send episode media: {e}")
            await msg.reply_text(
                f"⚠️ Failed to deliver the episode file. Please contact the owner.\n"
                f"Episode: *{episode_tag}*",
                parse_mode=ParseMode.MARKDOWN,
            )
    else:
        await msg.reply_text(
            f"📌 *{episode_tag}* has been logged to your account.\n"
            f"The media file has not been attached to this link yet.",
            parse_mode=ParseMode.MARKDOWN,
        )


async def notify_owner_new_user(context: ContextTypes.DEFAULT_TYPE, user):
    try:
        username_display = f"@{user.username}" if user.username else "No username"
        joined_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        last_name = user.last_name or ""

        text = (
            "👤 *New User Started the Bot!*\n\n"
            f"📛 Name: *{user.first_name or 'N/A'} {last_name}*\n"
            f"🆔 User ID: `{user.id}`\n"
            f"🔗 Username: {username_display}\n"
            f"⏰ Join time: `{joined_at}`\n"
            f"📱 Phone: _Not accessible via bot API_"
        )
        await context.bot.send_message(OWNER_ID, text, parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.warning(f"Could not notify owner about new user: {e}")
