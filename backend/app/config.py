import os

from dotenv import load_dotenv

# Read backend/.env (if it exists) and put its values into environment variables.
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
# Neon gives "postgresql://..."; SQLAlchemy also wants to know which driver to use (psycopg).
if DATABASE_URL.startswith(("postgres://", "postgresql://")):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.split("://", 1)[1]
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
# Used automatically when the main model is overloaded or out of quota.
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")

# Where Genie finds our own MCP server. It is the same /mcp that Claude or Cursor connect to.
MCP_URL = os.getenv("MCP_URL", f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp")

# How long a confirmation id from preview_order stays valid.
CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
# Order simulator speed: 10 means a 35-minute delivery plays out in 3.5 minutes (good for demos).
SIM_SPEEDUP = float(os.getenv("SIM_SPEEDUP", "10"))
