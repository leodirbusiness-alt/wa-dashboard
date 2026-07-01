import os
from pathlib import Path

# ── Directories ──
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SESSION_DIR = DATA_DIR / "pw-session"
DATA_DIR.mkdir(exist_ok=True)
SESSION_DIR.mkdir(exist_ok=True)

# ── WhatsApp ──
GROUP_NAME = os.environ.get("WA_GROUP_NAME", "WhatsApp Group")
MESSAGE_LIMIT = int(os.environ.get("WA_MESSAGE_LIMIT", "1000"))
PHONE_CONFIRM_WAIT = int(os.environ.get("WA_PHONE_CONFIRM_WAIT", "40"))

# ── LLM provider: set via environment variable ──
# Supported: "openrouter" (default, free), "gemini" (free, 20/day vision)
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "openrouter")

# ── OpenRouter (recommended, free tier available) ──
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")

# ── Gemini (for vision tasks, 20 requests/day free) ──
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"

# ── Groq (legacy, not recommended) ──
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"

# ── Output ──
MESSAGES_JSON = DATA_DIR / "messages.json"
STRUCTURED_JSON = DATA_DIR / "structured.json"
DASHBOARD_HTML = BASE_DIR / "index.html"
