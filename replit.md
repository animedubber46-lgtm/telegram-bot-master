# Workspace

## Overview

pnpm workspace monorepo using TypeScript (for existing API/canvas artifacts), plus a standalone Python Telegram bot.

## Stack

### Telegram Bot (Python — `telegram-bot/`)
- **Runtime**: Python 3.11
- **Framework**: Pyrogram 2.0.106 + TgCrypto
- **Database**: MongoDB via Motor (async)
- **Entry point**: `telegram-bot/bot.py`
- **Workflow**: "Telegram Bot" — `cd telegram-bot && python bot.py`

### Monorepo (Node.js)
- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Telegram Bot Structure

```
telegram-bot/
├── bot.py                  # Entry point
├── config.py               # Env var loading
├── database.py             # All MongoDB operations (Motor async)
├── handlers/
│   ├── start.py            # /start, deep link payload, welcome animation
│   ├── admin.py            # Admin panel, /genlink, /links, /ban, media upload
│   ├── broadcast.py        # /broadcast — text + media to all/episode/link targets
│   ├── links.py            # /linkinfo, /clonelink
│   └── stats.py            # /epstats, /linkstats
├── utils/
│   ├── animations.py       # Animated text frames
│   └── helpers.py          # Deep link builder, file_id helper, owner_only decorator
├── requirements.txt
├── Procfile                # Railway deployment
├── runtime.txt
└── .env.example
```

## Environment Variables (Secrets)

- `API_ID` — Telegram API ID
- `API_HASH` — Telegram API Hash
- `BOT_TOKEN` — Bot token from @BotFather
- `OWNER_ID` — Owner's Telegram user ID
- `MONGO_URI` — MongoDB connection string
- `SESSION_SECRET` — Pre-existing

## Key Commands

### Telegram Bot
- Run: `cd telegram-bot && python bot.py`

### Monorepo
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks
- `pnpm --filter @workspace/db run push` — push DB schema changes
- `pnpm --filter @workspace/api-server run dev` — run API server locally
