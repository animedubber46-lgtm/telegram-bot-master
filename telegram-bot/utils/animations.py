import asyncio
import logging
from telegram import Message
from telegram.ext import ContextTypes
from config import ANIMATION_FRAMES, ANIMATION_DELAY

logger = logging.getLogger(__name__)


async def animate_text(message: Message, context: ContextTypes.DEFAULT_TYPE) -> Message:
    """
    Show animated loading text by editing the same message multiple times.
    Returns the final message object.
    """
    sent = await message.reply_text("⚡ *Starting Bot...*", parse_mode="Markdown")
    await asyncio.sleep(ANIMATION_DELAY)

    for frame in ANIMATION_FRAMES[1:]:
        try:
            await sent.edit_text(frame, parse_mode="Markdown")
            await asyncio.sleep(ANIMATION_DELAY)
        except Exception as e:
            logger.warning(f"Animation edit failed: {e}")
            break

    return sent


async def animate_loading(message: Message, context: ContextTypes.DEFAULT_TYPE) -> Message:
    """
    Show a short animated 'processing' animation before delivering episode.
    Returns the final message object.
    """
    frames = [
        "🔄 *Processing your request...*",
        "📦 *Fetching your episode...*",
        "🚀 *Almost ready...*",
        "✅ *Episode ready! Sending now...*",
    ]
    sent = await message.reply_text(frames[0], parse_mode="Markdown")
    for frame in frames[1:]:
        await asyncio.sleep(0.6)
        try:
            await sent.edit_text(frame, parse_mode="Markdown")
        except Exception:
            pass
    return sent
