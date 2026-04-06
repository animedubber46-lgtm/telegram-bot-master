import logging
from pyrogram import Client, filters
from pyrogram.types import Message

import database as db
from utils.helpers import owner_only, generate_link_id, build_deep_link, get_bot_username

logger = logging.getLogger(__name__)


def register_link_handlers(app: Client):
    """Additional link-related handlers (bulk ops, etc.)."""

    @app.on_message(filters.command("linkinfo") & filters.private)
    @owner_only
    async def linkinfo_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply("Usage: `/linkinfo <link_id>`")
            return

        link_id = args[1].strip()
        link = await db.get_link(link_id)
        if not link:
            await message.reply(f"❌ Link `{link_id}` not found.")
            return

        bot_username = await get_bot_username(client)
        deep_link = build_deep_link(bot_username, link_id)
        status = "✅ Active" if link.get("active") else "❌ Inactive"
        has_media = "Yes" if link.get("file_id") else "No"

        text = (
            f"🔗 **Link Info: `{link_id}`**\n\n"
            f"🎬 Episode: **{link['episode_tag']}**\n"
            f"📢 Campaign: {link.get('campaign') or 'N/A'}\n"
            f"💬 Custom Message: _{link.get('custom_message', 'N/A')}_\n"
            f"🎛 Button Text: {link.get('button_text') or 'N/A'}\n"
            f"📁 Media Attached: {has_media}\n"
            f"📊 Clicks: **{link['clicks']}**\n"
            f"📌 Status: {status}\n"
            f"📅 Created: {link['created_at'].strftime('%Y-%m-%d %H:%M')}\n\n"
            f"🔗 Deep Link:\n`{deep_link}`"
        )
        await message.reply(text)

    @app.on_message(filters.command("clonelink") & filters.private)
    @owner_only
    async def clonelink_handler(client: Client, message: Message):
        """Clone an existing link with a new link ID."""
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply("Usage: `/clonelink <source_link_id>`")
            return

        source_id = args[1].strip()
        source = await db.get_link(source_id)
        if not source:
            await message.reply(f"❌ Link `{source_id}` not found.")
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
            created_by=message.from_user.id,
        )

        bot_username = await get_bot_username(client)
        deep_link = build_deep_link(bot_username, new_link_id)

        await message.reply(
            f"✅ **Link Cloned!**\n\n"
            f"Original: `{source_id}`\n"
            f"New Link ID: `{new_link_id}`\n"
            f"Episode: **{source['episode_tag']}**\n\n"
            f"🔗 New Deep Link:\n`{deep_link}`"
        )
