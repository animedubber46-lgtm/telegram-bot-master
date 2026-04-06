import asyncio
import logging
from pyrogram.types import Message
from config import ANIMATION_FRAMES, ANIMATION_DELAY

logger = logging.getLogger(__name__)


async def animate_text(message: Message) -> Message:
    """
    Show animated loading text by editing the same message multiple times.
    Returns the final message object.
    """
    msg = await message.reply("⚡ **Starting Bot...**")
    await asyncio.sleep(ANIMATION_DELAY)

    for frame in ANIMATION_FRAMES[1:]:
        try:
            await msg.edit(frame)
            await asyncio.sleep(ANIMATION_DELAY)
        except Exception as e:
            logger.warning(f"Animation edit failed: {e}")
            break

    return msg


async def animate_loading(message: Message) -> Message:
    """
    Show a short animated 'processing' animation before delivering episode.
    Returns the final message object.
    """
    frames = [
        "🔄 **Processing your request...**",
        "📦 **Fetching your episode...**",
        "🚀 **Almost ready...**",
        "✅ **Episode ready! Sending now...**",
    ]
    msg = await message.reply(frames[0])
    for frame in frames[1:]:
        await asyncio.sleep(0.6)
        try:
            await msg.edit(frame)
        except Exception:
            pass
    return msg
