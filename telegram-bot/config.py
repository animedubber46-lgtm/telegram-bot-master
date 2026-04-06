import os

# Telegram API credentials
API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

# Owner Telegram user ID
OWNER_ID = int(os.environ.get("OWNER_ID", 0))

# MongoDB connection string
MONGO_URI = os.environ.get("MONGO_URI", "")

# Database name
DB_NAME = "episode_bot"

# Animation frames shown during welcome
ANIMATION_FRAMES = [
    "⚡ **Starting Bot...**",
    "⚡ **Loading Features...**",
    "⚡ **Checking Access...**",
    "✅ **Welcome to the Episode Bot!**",
]

# Delay between animation frames in seconds
ANIMATION_DELAY = 0.7

# Bot deep link base
BOT_USERNAME_PLACEHOLDER = "your_bot"  # fallback if bot info not fetched
