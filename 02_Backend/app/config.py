import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger("sportsphere")

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    # No hardcoded secret: fall back to a random one (tokens die on restart).
    JWT_SECRET = secrets.token_urlsafe(48)
    log.warning("JWT_SECRET not set; using a random per-process secret.")

ORGANIZER_INVITE_CODE = os.getenv("ORGANIZER_INVITE_CODE", "")
MONGO_URI = os.getenv("MONGO_URI", "")
MONGO_DB = os.getenv("MONGO_DB", "sportsphere")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

S3_BUCKET = os.getenv("S3_BUCKET", "")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

MAX_UPLOAD_MB = 50
DATA_DIR = os.getenv("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))

# SQL warehouse (historical data). SQLite for dev, PostgreSQL in production.
DATABASE_URL = os.getenv("DATABASE_URL") or (
    "sqlite:///" + os.path.abspath(os.path.join(DATA_DIR, "warehouse.db")).replace("\\", "/"))
