import asyncio
import logging
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

import database as db
from config import OWNER_ID
from utils.helpers import owner_only, send_media_by_type, get_file_id_and_type

logger = logging.getLogger(__name__)

# Delay between messages to avoid flood limits
BROADCAST_DELAY = 0.05


def register_broadcast_handlers(app: Client):
    """Register broadcast-related handlers."""

    @app.on_message(filters.command("broadcast") & filters.private)
    @owner_only
    async def broadcast_handler(client: Client, message: Message):
        """
        /broadcast all | <text>
        /broadcast episode | <episode_tag> | <text>
        /broadcast link | <link_id> | <text>
        
        Or reply to a media message with:
        /broadcast all
        /broadcast episode | <episode_tag>
        /broadcast link | <link_id>
        """
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply(
                "📣 **Broadcast Usage:**\n\n"
                "`/broadcast all | <message text>`\n"
                "`/broadcast episode | <episode_tag> | <message text>`\n"
                "`/broadcast link | <link_id> | <message text>`\n\n"
                "**Or reply to a media file with:**\n"
                "`/broadcast all`\n"
                "`/broadcast episode | <episode_tag>`\n"
                "`/broadcast link | <link_id>`"
            )
            return

        parts = [p.strip() for p in args[1].split("|")]
        target_type = parts[0].lower()

        # Determine target user IDs
        if target_type == "all":
            user_ids = await db.get_all_user_ids()
            target_label = "All Users"
            broadcast_text = parts[1] if len(parts) > 1 else None
        elif target_type == "episode":
            if len(parts) < 2:
                await message.reply("❌ Missing episode tag. Usage: `/broadcast episode | <episode_tag> | <message>`")
                return
            episode_tag = parts[1]
            user_ids = await db.get_users_by_episode(episode_tag)
            target_label = f"Episode: {episode_tag}"
            broadcast_text = parts[2] if len(parts) > 2 else None
        elif target_type == "link":
            if len(parts) < 2:
                await message.reply("❌ Missing link ID. Usage: `/broadcast link | <link_id> | <message>`")
                return
            link_id = parts[1]
            user_ids = await db.get_users_by_link(link_id)
            target_label = f"Link: {link_id}"
            broadcast_text = parts[2] if len(parts) > 2 else None
        else:
            await message.reply("❌ Unknown target. Use `all`, `episode`, or `link`.")
            return

        if not user_ids:
            await message.reply(f"📭 No users found for target: **{target_label}**")
            return

        # Determine media (if replying to a media message)
        replied = message.reply_to_message
        file_id, file_type = None, None
        media_caption = None
        if replied:
            file_id, file_type = get_file_id_and_type(replied)
            media_caption = replied.caption or broadcast_text or ""

        if not broadcast_text and not file_id:
            await message.reply("❌ Please provide a message text or reply to a media file.")
            return

        # Confirm
        status_msg = await message.reply(
            f"📣 **Starting Broadcast**\n\n"
            f"🎯 Target: **{target_label}**\n"
            f"👥 Recipients: **{len(user_ids)}**\n\n"
            f"⏳ Please wait..."
        )

        sent = 0
        failed = 0
        broadcast_id = str(uuid.uuid4())[:8]

        for uid in user_ids:
            try:
                if file_id and file_type:
                    await send_media_by_type(client, uid, file_id, file_type, media_caption)
                else:
                    await client.send_message(uid, broadcast_text)
                sent += 1
            except FloodWait as e:
                logger.warning(f"FloodWait: sleeping {e.value}s")
                await asyncio.sleep(e.value)
                try:
                    if file_id and file_type:
                        await send_media_by_type(client, uid, file_id, file_type, media_caption)
                    else:
                        await client.send_message(uid, broadcast_text)
                    sent += 1
                except Exception:
                    failed += 1
            except (UserIsBlocked, InputUserDeactivated):
                failed += 1
            except Exception as e:
                logger.error(f"Broadcast failed for {uid}: {e}")
                failed += 1

            await asyncio.sleep(BROADCAST_DELAY)

        await db.log_broadcast(broadcast_id, sent, failed, target_label)

        try:
            await status_msg.edit(
                f"✅ **Broadcast Complete!**\n\n"
                f"🎯 Target: **{target_label}**\n"
                f"✅ Sent: **{sent}**\n"
                f"❌ Failed: **{failed}**\n"
                f"📊 Total: **{len(user_ids)}**"
            )
        except Exception:
            await message.reply(
                f"✅ Broadcast done — Sent: **{sent}**, Failed: **{failed}**"
            )
