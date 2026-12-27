import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")

OWNER_ID = int(os.getenv("OWNER_ID", "0"))

MAX_GROUPS = int(os.getenv("MAX_GROUPS", "1000"))
MAX_QUEUE = int(os.getenv("MAX_QUEUE", "50"))

BOT_NAME = "NEXORA MUSIC"
BOT_USERNAME = os.getenv("BOT_USERNAME", "")
SUPPORT_LINK = os.getenv("SUPPORT_LINK", "")
UPDATE_LINK = os.getenv("UPDATE_LINK", "")

DOWNLOAD_DIR = "downloads"

os.makedirs(DOWNLOAD_DIR, exist_ok=True)