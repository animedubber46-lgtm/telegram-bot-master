# Episode Bot — Production-Ready Telegram Bot

A production-grade Telegram bot built with **Python + Pyrogram + MongoDB** that manages episode/video delivery via unique deep links, with full analytics, one-click-per-user enforcement, and an owner admin panel.

---

## Features

- **Deep link generation** — Each link is uniquely tagged to an episode
- **One-click-per-user enforcement** — A user can only claim a specific link once
- **Episode analytics** — Track clicks per link and per episode
- **Broadcast system** — Broadcast to all users, or only those who claimed a specific episode/link
- **2GB media support** — Telegram `file_id` reuse for fast delivery without re-uploading
- **Animated welcome flow** — Multi-step animated text before sending the welcome message
- **Owner admin panel** — Inline keyboard + slash commands for full bot management
- **New user notifications** — Owner is pinged every time a new user starts the bot
- **Railway-ready** — `Procfile`, `requirements.txt`, environment variable support

---

## Project Structure

```
telegram-bot/
├── bot.py                  # Entry point — starts client, registers handlers
├── config.py               # Environment variable loading
├── database.py             # All MongoDB async operations via Motor
├── handlers/
│   ├── start.py            # /start handler, deep link processing, welcome flow
│   ├── admin.py            # Admin panel, /genlink, /links, /ban, media upload, etc.
│   ├── broadcast.py        # /broadcast handler with text and media support
│   ├── links.py            # Extra link utilities (/linkinfo, /clonelink)
│   └── stats.py            # /epstats, /linkstats handlers
├── utils/
│   ├── animations.py       # Animated text frames for welcome and loading
│   └── helpers.py          # Shared utilities (deep links, file ID extraction, etc.)
├── requirements.txt
├── Procfile                # For Railway/Heroku deployment
├── runtime.txt             # Python 3.11
└── .env.example            # Template for environment variables
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in:

| Variable    | Description                                         |
|-------------|-----------------------------------------------------|
| `API_ID`    | Telegram API ID from [my.telegram.org](https://my.telegram.org/apps) |
| `API_HASH`  | Telegram API Hash from [my.telegram.org](https://my.telegram.org/apps) |
| `BOT_TOKEN` | Bot token from [@BotFather](https://t.me/BotFather) |
| `OWNER_ID`  | Your numeric Telegram user ID (get from [@userinfobot](https://t.me/userinfobot)) |
| `MONGO_URI` | MongoDB connection string (e.g. from MongoDB Atlas) |

---

## Running Locally

```bash
pip install -r requirements.txt
python bot.py
```

---

## Deploying to Railway

1. Push this folder to a GitHub repository.
2. Create a new Railway project and connect your repo.
3. Set all environment variables from `.env.example` in Railway's Variables tab.
4. Railway will use the `Procfile` to start the bot as a worker process.

> **Note:** The `Procfile` uses `worker:` (not `web:`) because the bot does not serve HTTP. Make sure Railway runs it as a Worker service.

---

## Owner Commands

| Command | Description |
|---------|-------------|
| `/panel` | Open the admin panel (inline keyboard) |
| `/stats` | View total users, daily new users, link and episode stats |
| `/genlink <episode> \| <message> \| [campaign] \| [button]` | Create a new episode deep link |
| `/links` | List all generated links with click counts |
| `/episodes` | List all episodes with claim counts |
| `/epstats` | Detailed per-episode statistics |
| `/linkstats` | Per-link click statistics (sorted by clicks) |
| `/linkinfo <link_id>` | Detailed info about one link |
| `/clonelink <link_id>` | Clone a link (creates new link ID with same settings) |
| `/delink <link_id>` | Delete a link |
| `/setmsg <link_id> \| <new message>` | Update the custom claim message for a link |
| `/setepisode <link_id> \| <episode_tag>` | Reassign a link to a different episode |
| `/broadcast all \| <message>` | Broadcast text to all users |
| `/broadcast episode \| <tag> \| <message>` | Broadcast to users who claimed a specific episode |
| `/broadcast link \| <link_id> \| <message>` | Broadcast to users who claimed via a specific link |
| `/ban <user_id>` | Ban a user |
| `/unban <user_id>` | Unban a user |
| `/users` | List all users (up to 100) |

### Uploading Episode Media

1. Send a video, document, photo, or audio file to the bot (as owner).
2. The bot will ask for the **link ID** to attach the media to.
3. Reply with the link ID — the media `file_id` is saved to MongoDB.
4. Users who click that link will receive the media automatically.

---

## How Deep Links Work

1. Owner runs `/genlink Episode 10 Hindi Dub | ✅ You got Episode 10! | HindiDub`
2. Bot creates a unique link ID (e.g. `aB3xYz7Kqr1P`) and saves it to MongoDB.
3. Bot returns: `https://t.me/your_bot?start=aB3xYz7Kqr1P`
4. User opens the link → bot receives `/start aB3xYz7Kqr1P`.
5. Bot checks if user already claimed that link.
6. If not: logs the click, sends the animated loading, sends the custom message and episode media.
7. If yes: sends "Already Claimed" message.

---

## MongoDB Collections

| Collection | Purpose |
|------------|---------|
| `users` | All users who started the bot |
| `links` | All generated deep links |
| `episodes` | Episode metadata and claim totals |
| `click_logs` | Per-user, per-link click records |
| `broadcast_logs` | History of broadcast operations |
| `settings` | Bot-wide settings key/value store |
