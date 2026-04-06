import secrets
import string
import logging
from datetime import datetime, timezone
from pyrogram import Client
from pyrogram.types import Message

logger = logging.getLogger(__name__)


def generate_link_id(length: int = 12) -> str:
    """Generate a random alphanumeric link ID."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def format_datetime(dt: datetime) -> str:
    """Format a datetime for display."""
    if dt is None:
        return "N/A"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M UTC")


async def get_bot_username(app: Client) -> str:
    """Fetch and return the bot's username."""
    try:
        me = await app.get_me()
        return me.username or "unknown_bot"
    except Exception as e:
        logger.error(f"Failed to get bot username: {e}")
        return "unknown_bot"


def build_deep_link(bot_username: str, payload: str) -> str:
    """Build a Telegram deep link with a payload."""
    return f"https://t.me/{bot_username}?start={payload}"


async def send_media_by_type(client: Client, chat_id: int, file_id: str,
                              file_type: str, caption: str = None):
    """Send media based on its type using stored file_id."""
    try:
        if file_type == "video":
            await client.send_video(chat_id, file_id, caption=caption)
        elif file_type == "document":
            await client.send_document(chat_id, file_id, caption=caption)
        elif file_type == "photo":
            await client.send_photo(chat_id, file_id, caption=caption)
        elif file_type == "audio":
            await client.send_audio(chat_id, file_id, caption=caption)
        else:
            await client.send_document(chat_id, file_id, caption=caption)
    except Exception as e:
        logger.error(f"Failed to send media to {chat_id}: {e}")
        raise


def get_file_id_and_type(message: Message):
    """Extract file_id and type from a Pyrogram message."""
    if message.video:
        return message.video.file_id, "video"
    elif message.document:
        return message.document.file_id, "document"
    elif message.photo:
        return message.photo.file_id, "photo"
    elif message.audio:
        return message.audio.file_id, "audio"
    return None, None


def owner_only(func):
    """Decorator to restrict handler to owner only."""
    from config import OWNER_ID
    import functools

    @functools.wraps(func)
    async def wrapper(client, message, *args, **kwargs):
        if message.from_user.id != OWNER_ID:
            await message.reply(
                "🚫 **Access Denied**\n\nThis command is restricted to the bot owner."
            )
            return
        return await func(client, message, *args, **kwargs)

    return wrapper
