"""Configuration read from the environment (the .env file at the project root)."""
import os

from dotenv import load_dotenv

load_dotenv()

# Bot token, from the Discord developer portal
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()

# Discord ID of the main owner, who always has full bot permissions
MAIN_OWNER_ID = int(os.getenv("MAIN_OWNER_ID", "0").strip() or 0)
