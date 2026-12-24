"""Central configuration loaded from environment variables."""
import os

from dotenv import load_dotenv

load_dotenv()


def _bool(name, default=False):
    v = (os.getenv(name) or "").strip().lower()
    if not v:
        return default
    return v in ("1", "true", "yes", "on")


class Config:
    PORT = int(os.getenv("PORT") or 5000)
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-secret-change-me"
    DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()
    APP_URL = (os.getenv("APP_URL") or os.getenv("PUBLIC_URL") or "").strip().rstrip("/")

    GOOGLE_CLIENT_ID = (os.getenv("GOOGLE_CLIENT_ID") or "").strip()
    GOOGLE_CLIENT_SECRET = (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip()
    GOOGLE_REDIRECT_URI = (os.getenv("GOOGLE_REDIRECT_URI") or "").strip()
    GOOGLE_AUTH_REDIRECT_URI = (os.getenv("GOOGLE_AUTH_REDIRECT_URI") or "").strip()

    OPENROUTER_BASE_URL = (os.getenv("OPENROUTER_BASE_URL") or "https://openrouter.ai/api/v1").rstrip("/")
    OPENROUTER_MODEL = (os.getenv("OPENROUTER_MODEL") or "nvidia/nemotron-3.5-lightning:free").strip()
    OPENROUTER_STT_MODEL = (os.getenv("OPENROUTER_STT_MODEL") or "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free").strip()
    STT_MODEL = (os.getenv("STT_MODEL") or "whisper-large-v3-turbo").strip()

    SESSION_COOKIE = "clera_session"
    SESSION_MAX_AGE = 30 * 24 * 3600

    @classmethod
    def google_configured(cls):
        return bool(cls.GOOGLE_CLIENT_ID and cls.GOOGLE_CLIENT_SECRET)
