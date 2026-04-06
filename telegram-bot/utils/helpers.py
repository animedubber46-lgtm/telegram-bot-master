import secrets
import string
import logging
from datetime import datetime, timezone
from functools import wraps
from telegram import Bot, Message, Update
from telegram.ext import ContextTypes
from telegram.error import BadRequest
from config import OWNER_ID

logger = logging.getLogger(__name__)


def generate_link_id(length: int = 12) -> str:
    """Generate a random alphanumeric link ID."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def format_datetime(dt: datetime) -> str:
    if dt is None:
        return "N/A"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def build_deep_link(bot_username: str, payload: str) -> str:
    return f"https://t.me/{bot_username}?start={payload}"


async def _send_with_fallback(send_fn, caption: str, **kwargs):
    """
    Try to send with Markdown formatting first.
    If Telegram rejects the caption due to invalid entities,
    retry with plain text so the media always gets delivered.
    """
    try:
        await send_fn(caption=caption, parse_mode="Markdown", **kwargs)
    except BadRequest as e:
        if "parse" in str(e).lower() or "entities" in str(e).lower():
            # Caption has unescaped Markdown — strip formatting and retry
            logger.warning(f"Markdown parse error in caption, retrying as plain text: {e}")
            await send_fn(caption=caption, parse_mode=None, **kwargs)
        else:
            raise


async def send_media_by_type(bot: Bot, chat_id: int, file_id: str, file_type: str, caption: str = None):
    """Send media based on its type using stored file_id."""
    try:
        if file_type == "video":
            await _send_with_fallback(bot.send_video, caption, chat_id=chat_id, video=file_id)
        elif file_type == "photo":
            await _send_with_fallback(bot.send_photo, caption, chat_id=chat_id, photo=file_id)
        elif file_type == "audio":
            await _send_with_fallback(bot.send_audio, caption, chat_id=chat_id, audio=file_id)
        else:
            # document is the safe fallback for any unrecognised type
            await _send_with_fallback(bot.send_document, caption, chat_id=chat_id, document=file_id)
    except Exception as e:
        logger.error(f"Failed to send media to {chat_id}: {e}")
        raise


def get_file_id_and_type(message: Message):
    """Extract file_id and type from a Telegram message."""
    if message.video:
        return message.video.file_id, "video"
    elif message.document:
        return message.document.file_id, "document"
    elif message.photo:
        return message.photo[-1].file_id, "photo"
    elif message.audio:
        return message.audio.file_id, "audio"
    return None, None


def owner_only(func):
    """Decorator to restrict handler to owner only."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        if update.effective_user.id != OWNER_ID:
            await update.message.reply_text(
                "🚫 *Access Denied*\n\nThis command is restricted to the bot owner.",
                parse_mode="Markdown",
            )
            return
        return await func(update, context, *args, **kwargs)
    return wrapper
