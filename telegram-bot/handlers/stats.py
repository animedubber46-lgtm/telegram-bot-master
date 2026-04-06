import logging
from pyrogram import Client, filters
from pyrogram.types import Message

import database as db
from utils.helpers import owner_only

logger = logging.getLogger(__name__)


def register_stats_handlers(app: Client):
    """Register stats-related handlers."""

    @app.on_message(filters.command("epstats") & filters.private)
    @owner_only
    async def episode_stats_handler(client: Client, message: Message):
        """Show detailed per-episode statistics."""
        episodes = await db.get_all_episodes()
        if not episodes:
            await message.reply("📭 No episodes tracked yet.")
            return

        text = "🎬 **Detailed Episode Statistics:**\n\n"
        for ep in sorted(episodes, key=lambda x: x.get("total_claims", 0), reverse=True):
            text += (
                f"📺 **{ep['episode_tag']}**\n"
                f"   Claims: **{ep.get('total_claims', 0)}**\n"
                f"   Has Media: {'✅' if ep.get('file_id') else '❌'}\n\n"
            )

        if len(text) > 4000:
            text = text[:4000] + "\n_(truncated)_"

        await message.reply(text)

    @app.on_message(filters.command("linkstats") & filters.private)
    @owner_only
    async def link_stats_handler(client: Client, message: Message):
        """Show per-link click statistics."""
        links = await db.get_all_links()
        if not links:
            await message.reply("📭 No links yet.")
            return

        # Sort by clicks descending
        links_sorted = sorted(links, key=lambda x: x.get("clicks", 0), reverse=True)

        text = "📊 **Link Click Statistics:**\n\n"
        for link in links_sorted:
            text += (
                f"🔗 `{link['link_id']}`\n"
                f"   Episode: **{link['episode_tag']}**\n"
                f"   Clicks: **{link['clicks']}**\n"
                f"   Campaign: {link.get('campaign') or 'N/A'}\n\n"
            )

        if len(text) > 4000:
            text = text[:4000] + "\n_(truncated)_"

        await message.reply(text)
