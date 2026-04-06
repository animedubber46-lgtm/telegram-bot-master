import logging
from datetime import datetime, timezone

from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

import database as db
from config import OWNER_ID
from utils.animations import animate_text, animate_loading
from utils.helpers import send_media_by_type, build_deep_link, get_bot_username

logger = logging.getLogger(__name__)


def register_start_handlers(app: Client):
    """Register /start handler."""

    @app.on_message(filters.command("start") & filters.private)
    async def start_handler(client: Client, message: Message):
        user = message.from_user
        user_id = user.id

        # Check if user is banned
        if await db.is_user_banned(user_id):
            await message.reply(
                "🚫 **You have been banned from using this bot.**\n"
                "Contact the owner if you believe this is a mistake."
            )
            return

        # Register user if new
        is_new = await db.upsert_user(
            user_id=user_id,
            first_name=user.first_name or "",
            username=user.username,
        )

        # Notify owner about new user
        if is_new:
            await notify_owner_new_user(client, user)

        # Parse deep link payload
        parts = message.text.split(maxsplit=1)
        payload = parts[1].strip() if len(parts) > 1 else None

        if payload:
            await handle_link_payload(client, message, user_id, payload)
        else:
            await show_welcome(client, message, user.first_name or "Friend")


async def show_welcome(client: Client, message: Message, first_name: str):
    """Show the animated welcome flow then the main welcome message."""
    anim_msg = await animate_text(message)

    welcome_text = (
        f"👋 **Welcome, {first_name}!**\n\n"
        "🎬 This is the **Episode Bot** — your exclusive source for anime episodes.\n\n"
        "📌 Use the links provided by the owner to claim your episodes.\n"
        "🔗 Each link gives you access to a specific episode — **one claim per link**.\n\n"
        "💬 If you have any issues, contact the bot owner."
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Updates Channel", url="https://t.me/your_channel")],
        [InlineKeyboardButton("🆘 Support", url="https://t.me/your_support")],
    ])

    try:
        await anim_msg.edit(welcome_text, reply_markup=keyboard)
    except Exception:
        await message.reply(welcome_text, reply_markup=keyboard)


async def handle_link_payload(client: Client, message: Message, user_id: int, payload: str):
    """Process a deep link payload (link claim flow)."""
    link = await db.get_link(payload)

    if not link or not link.get("active"):
        await message.reply(
            "❌ **Invalid or expired link.**\n\n"
            "This link does not exist or has been removed.\n"
            "Please contact the content provider for a valid link."
        )
        return

    link_id = link["link_id"]
    episode_tag = link["episode_tag"]

    # Check if user already claimed this link
    if await db.has_user_clicked_link(user_id, link_id):
        await message.reply(
            f"❌ **Already Claimed!**\n\n"
            f"You have already claimed **{episode_tag}** from this link.\n"
            f"Each link can only be used once per user.\n\n"
            f"📌 Look out for new episode links!"
        )
        return

    # Show animated loading
    anim_msg = await animate_loading(message)

    # Log the click
    await db.log_click(user_id, link_id, episode_tag)
    await db.increment_link_clicks(link_id)
    await db.increment_episode_claims(episode_tag)

    # Send success message
    success_text = link.get("custom_message") or (
        f"✅ **Congratulations!**\n\n"
        f"You have successfully claimed access to **{episode_tag}**!\n"
        f"Your episode is being delivered now... 🎬"
    )

    button_text = link.get("button_text") or ""
    keyboard = None
    if button_text:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(button_text, callback_data=f"claimed_{link_id}")]
        ])

    try:
        await anim_msg.edit(success_text, reply_markup=keyboard)
    except Exception:
        await message.reply(success_text, reply_markup=keyboard)

    # Send the episode media if available
    file_id = link.get("file_id") or ""
    file_type = link.get("file_type") or ""
    caption = link.get("caption") or f"🎬 **{episode_tag}**\n\nEnjoy the episode!"

    if file_id and file_type:
        try:
            await send_media_by_type(client, message.chat.id, file_id, file_type, caption)
        except Exception as e:
            logger.error(f"Failed to send episode media: {e}")
            await message.reply(
                f"⚠️ Failed to deliver the episode file. Please contact the owner.\n"
                f"Episode: **{episode_tag}**"
            )
    else:
        await message.reply(
            f"📌 **{episode_tag}** has been logged to your account.\n"
            f"The media file has not been attached to this link yet."
        )


async def notify_owner_new_user(client: Client, user):
    """Send new user notification to owner."""
    try:
        username_display = f"@{user.username}" if user.username else "No username"
        joined_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        text = (
            "👤 **New User Started the Bot!**\n\n"
            f"📛 Name: **{user.first_name or 'N/A'} {user.last_name or ''}**\n"
            f"🆔 User ID: `{user.id}`\n"
            f"🔗 Username: {username_display}\n"
            f"⏰ Join time: `{joined_at}`\n"
            f"📱 Phone: _Not accessible via bot API_"
        )
        await client.send_message(OWNER_ID, text)
    except Exception as e:
        logger.warning(f"Could not notify owner about new user: {e}")
