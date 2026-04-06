import logging
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

import database as db
from config import OWNER_ID
from utils.helpers import owner_only, generate_link_id, build_deep_link, get_bot_username, get_file_id_and_type

logger = logging.getLogger(__name__)

# In-memory state for multi-step owner commands
_owner_state: dict = {}


def register_admin_handlers(app: Client):
    """Register all admin/owner-only command handlers."""

    # ─── /panel ───────────────────────────────────────────────────────────────

    @app.on_message(filters.command("panel") & filters.private)
    @owner_only
    async def panel_handler(client: Client, message: Message):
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
        await message.reply(
            "🛠 **Admin Panel**\n\nSelect an action below:",
            reply_markup=keyboard,
        )

    # ─── /stats ───────────────────────────────────────────────────────────────

    @app.on_message(filters.command("stats") & filters.private)
    @owner_only
    async def stats_handler(client: Client, message: Message):
        await send_stats(client, message.chat.id)

    async def send_stats(client: Client, chat_id: int):
        total = await db.get_total_users()
        daily = await db.get_daily_new_users()
        all_links = await db.get_all_links()
        all_episodes = await db.get_all_episodes()

        link_summary = ""
        for link in all_links[:10]:
            link_summary += f"\n  🔗 `{link['link_id']}` — {link['episode_tag']} — **{link['clicks']}** clicks"

        ep_summary = ""
        for ep in all_episodes[:10]:
            ep_summary += f"\n  🎬 {ep['episode_tag']} — **{ep.get('total_claims', 0)}** claims"

        text = (
            "📊 **Bot Statistics**\n\n"
            f"👥 Total Users: **{total}**\n"
            f"🆕 New Today: **{daily}**\n"
            f"🔗 Total Links: **{len(all_links)}**\n"
            f"🎬 Total Episodes: **{len(all_episodes)}**\n"
        )
        if link_summary:
            text += f"\n**Top Links:**{link_summary}"
        if ep_summary:
            text += f"\n\n**Episodes:**{ep_summary}"

        await client.send_message(chat_id, text)

    # ─── /genlink ─────────────────────────────────────────────────────────────

    @app.on_message(filters.command("genlink") & filters.private)
    @owner_only
    async def genlink_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply(
                "📎 **Generate a New Link**\n\n"
                "Usage:\n"
                "`/genlink <episode_tag> | <custom_message> | [campaign] | [button_text]`\n\n"
                "Example:\n"
                "`/genlink Episode 10 Hindi Dub | ✅ You got Episode 10! Enjoy. | HindiDub | 🎬 Watch Now`\n\n"
                "_Fields separated by `|`_"
            )
            return

        parts = [p.strip() for p in args[1].split("|")]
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
            created_by=message.from_user.id,
        )
        await db.upsert_episode(episode_tag)

        bot_username = await get_bot_username(client)
        deep_link = build_deep_link(bot_username, link_id)

        await message.reply(
            f"✅ **Link Created Successfully!**\n\n"
            f"🎬 Episode: **{episode_tag}**\n"
            f"📢 Campaign: {campaign or 'N/A'}\n"
            f"🔑 Link ID: `{link_id}`\n\n"
            f"🔗 **Deep Link:**\n`{deep_link}`\n\n"
            f"Share this link with your users. Each user can click it once."
        )

    # ─── /links ───────────────────────────────────────────────────────────────

    @app.on_message(filters.command("links") & filters.private)
    @owner_only
    async def links_handler(client: Client, message: Message):
        all_links = await db.get_all_links()
        if not all_links:
            await message.reply("📭 No links created yet. Use `/genlink` to create one.")
            return

        bot_username = await get_bot_username(client)
        text = "🔗 **All Generated Links:**\n\n"
        for link in all_links:
            status = "✅ Active" if link.get("active") else "❌ Inactive"
            text += (
                f"• `{link['link_id']}` — **{link['episode_tag']}**\n"
                f"  Clicks: **{link['clicks']}** | {status}\n"
                f"  Link: `{build_deep_link(bot_username, link['link_id'])}`\n\n"
            )

        # Split if too long
        if len(text) > 4000:
            text = text[:4000] + "\n_(truncated — too many links)_"

        await message.reply(text)

    # ─── /episodes ────────────────────────────────────────────────────────────

    @app.on_message(filters.command("episodes") & filters.private)
    @owner_only
    async def episodes_handler(client: Client, message: Message):
        episodes = await db.get_all_episodes()
        if not episodes:
            await message.reply("📭 No episodes tracked yet.")
            return

        text = "🎬 **Episode Statistics:**\n\n"
        for ep in episodes:
            text += f"• **{ep['episode_tag']}** — {ep.get('total_claims', 0)} claims\n"

        await message.reply(text)

    # ─── /delink ──────────────────────────────────────────────────────────────

    @app.on_message(filters.command("delink") & filters.private)
    @owner_only
    async def delink_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply("Usage: `/delink <link_id>`")
            return

        link_id = args[1].strip()
        link = await db.get_link(link_id)
        if not link:
            await message.reply(f"❌ Link `{link_id}` not found.")
            return

        await db.delete_link(link_id)
        await message.reply(f"🗑 Link `{link_id}` ({link['episode_tag']}) has been deleted.")

    # ─── /setmsg ──────────────────────────────────────────────────────────────

    @app.on_message(filters.command("setmsg") & filters.private)
    @owner_only
    async def setmsg_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply(
                "Usage: `/setmsg <link_id> | <new custom message>`\n\n"
                "Example:\n`/setmsg abc123XYZ | ✅ You solved the shortener! Here is Episode 10.`"
            )
            return

        parts = args[1].split("|", 1)
        if len(parts) < 2:
            await message.reply("❌ Missing `|` separator. Example: `/setmsg <link_id> | <message>`")
            return

        link_id = parts[0].strip()
        new_msg = parts[1].strip()
        link = await db.get_link(link_id)
        if not link:
            await message.reply(f"❌ Link `{link_id}` not found.")
            return

        from database import db as _db
        await _db.links.update_one({"link_id": link_id}, {"$set": {"custom_message": new_msg}})
        await message.reply(f"✅ Custom message updated for link `{link_id}`.")

    # ─── /setepisode ──────────────────────────────────────────────────────────

    @app.on_message(filters.command("setepisode") & filters.private)
    @owner_only
    async def setepisode_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply(
                "Usage: `/setepisode <link_id> | <episode_tag>`\n\n"
                "Reassigns a link to a different episode tag."
            )
            return

        parts = args[1].split("|", 1)
        if len(parts) < 2:
            await message.reply("❌ Missing `|` separator.")
            return

        link_id = parts[0].strip()
        episode_tag = parts[1].strip()
        link = await db.get_link(link_id)
        if not link:
            await message.reply(f"❌ Link `{link_id}` not found.")
            return

        from database import db as _db
        await _db.links.update_one({"link_id": link_id}, {"$set": {"episode_tag": episode_tag}})
        await db.upsert_episode(episode_tag)
        await message.reply(f"✅ Link `{link_id}` is now tagged to episode **{episode_tag}**.")

    # ─── /ban and /unban ──────────────────────────────────────────────────────

    @app.on_message(filters.command("ban") & filters.private)
    @owner_only
    async def ban_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply("Usage: `/ban <user_id>`")
            return
        try:
            target_id = int(args[1].strip())
        except ValueError:
            await message.reply("❌ Invalid user ID.")
            return
        await db.ban_user(target_id)
        await message.reply(f"🚫 User `{target_id}` has been banned.")

    @app.on_message(filters.command("unban") & filters.private)
    @owner_only
    async def unban_handler(client: Client, message: Message):
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.reply("Usage: `/unban <user_id>`")
            return
        try:
            target_id = int(args[1].strip())
        except ValueError:
            await message.reply("❌ Invalid user ID.")
            return
        await db.unban_user(target_id)
        await message.reply(f"✅ User `{target_id}` has been unbanned.")

    # ─── /users ───────────────────────────────────────────────────────────────

    @app.on_message(filters.command("users") & filters.private)
    @owner_only
    async def users_handler(client: Client, message: Message):
        total = await db.get_total_users()
        daily = await db.get_daily_new_users()

        cursor = await db.get_all_users_cursor()
        lines = []
        async for user in cursor:
            un = f"@{user['username']}" if user.get("username") else "no_username"
            joined = user["joined_at"].strftime("%Y-%m-%d") if user.get("joined_at") else "N/A"
            lines.append(f"`{user['user_id']}` | {user.get('first_name','N/A')} | {un} | {joined}")

        header = f"👥 **Total Users: {total}** (Today: {daily})\n\n"
        body = "\n".join(lines[:100])
        if len(lines) > 100:
            body += f"\n\n_...and {len(lines) - 100} more_"

        text = header + body
        if len(text) > 4000:
            text = text[:4000] + "\n_(truncated)_"

        await message.reply(text)

    # ─── Media upload for episode ──────────────────────────────────────────────

    @app.on_message(
        (filters.video | filters.document | filters.photo | filters.audio) & filters.private
    )
    @owner_only
    async def media_upload_handler(client: Client, message: Message):
        """
        Owner uploads a media file. Bot prompts for link_id to attach it to.
        """
        file_id, file_type = get_file_id_and_type(message)
        if not file_id:
            return

        caption = message.caption or ""
        _owner_state[message.from_user.id] = {
            "action": "awaiting_link_for_media",
            "file_id": file_id,
            "file_type": file_type,
            "caption": caption,
        }

        await message.reply(
            f"📁 **Media received!**\n\n"
            f"Type: `{file_type}`\n"
            f"File ID: `{file_id}`\n\n"
            f"Now send me the **link ID** you want to attach this media to.\n"
            f"Or send `/cancel` to abort."
        )

    @app.on_message(filters.text & filters.private & ~filters.command(""))
    async def text_state_handler(client: Client, message: Message):
        """Handle multi-step text input from owner."""
        user_id = message.from_user.id
        if user_id != OWNER_ID:
            return

        state = _owner_state.get(user_id)
        if not state:
            return

        if message.text.strip().lower() == "/cancel":
            _owner_state.pop(user_id, None)
            await message.reply("❌ Action cancelled.")
            return

        if state["action"] == "awaiting_link_for_media":
            link_id = message.text.strip()
            link = await db.get_link(link_id)
            if not link:
                await message.reply(f"❌ Link `{link_id}` not found. Try again or `/cancel`.")
                return

            await db.update_link_file(link_id, state["file_id"], state["file_type"], state["caption"])
            await db.upsert_episode(link["episode_tag"], state["file_id"], state["file_type"], state["caption"])
            _owner_state.pop(user_id, None)

            await message.reply(
                f"✅ Media attached to link `{link_id}` (Episode: **{link['episode_tag']}**).\n\n"
                f"Users who claim this link will now receive the media."
            )

    # ─── Inline callback buttons ───────────────────────────────────────────────

    @app.on_callback_query(filters.regex(r"^admin_"))
    async def admin_callback(client: Client, query: CallbackQuery):
        if query.from_user.id != OWNER_ID:
            await query.answer("🚫 Access denied.", show_alert=True)
            return

        data = query.data

        if data == "admin_stats":
            await query.answer()
            await send_stats(client, query.message.chat.id)

        elif data == "admin_links":
            await query.answer()
            all_links = await db.get_all_links()
            if not all_links:
                await query.message.reply("📭 No links yet.")
            else:
                bot_username = await get_bot_username(client)
                text = "🔗 **Links:**\n\n"
                for link in all_links[:20]:
                    text += f"• `{link['link_id']}` — {link['episode_tag']} — {link['clicks']} clicks\n"
                await query.message.reply(text)

        elif data == "admin_episodes":
            await query.answer()
            episodes = await db.get_all_episodes()
            if not episodes:
                await query.message.reply("📭 No episodes.")
            else:
                text = "🎬 **Episodes:**\n\n"
                for ep in episodes:
                    text += f"• **{ep['episode_tag']}** — {ep.get('total_claims', 0)} claims\n"
                await query.message.reply(text)

        elif data == "admin_genlink":
            await query.answer()
            await query.message.reply(
                "Use the command:\n"
                "`/genlink <episode_tag> | <custom_message> | [campaign] | [button_text]`"
            )

        elif data == "admin_broadcast_menu":
            await query.answer()
            await query.message.reply(
                "Use the command:\n"
                "`/broadcast all | <message>`\n"
                "`/broadcast episode | <episode_tag> | <message>`\n"
                "`/broadcast link | <link_id> | <message>`"
            )

        elif data == "admin_ban_menu":
            await query.answer()
            await query.message.reply("Use `/ban <user_id>` or `/unban <user_id>`.")
