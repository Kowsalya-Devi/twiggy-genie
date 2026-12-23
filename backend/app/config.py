import os

from dotenv import load_dotenv

# Read backend/.env (if it exists) and put its values into environment variables.
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# How long a confirmation id from preview_order stays valid.
CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
# Order simulator speed: 10 means a 35-minute delivery plays out in 3.5 minutes (good for demos).
SIM_SPEEDUP = float(os.getenv("SIM_SPEEDUP", "10"))
