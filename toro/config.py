import logging
import os
from enum import Enum
from gallery_dl import output

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PRIVATE_CHANNEL_ID = os.getenv("PRIVATE_CHANNEL_ID")
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID")
MAX_VIDEO_MINUTES = 600
MAX_DESCRIPTION_LENGTH = 900

if not BOT_TOKEN or not PRIVATE_CHANNEL_ID or not ADMIN_USER_ID:
    raise RuntimeError("Unable to get vars from .env")

logger = logging.getLogger(__name__)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

logging.getLogger("gallery-dl").setLevel(logging.DEBUG)
logging.getLogger("ytdl").setLevel(logging.DEBUG)
output.initialize_logging(logging.DEBUG)
output.configure_logging(logging.DEBUG)

class MagicWords(Enum):
    SUCCESS = 0
    ERROR = 1
    TOO_BIG = 2
