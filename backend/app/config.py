import os

from dotenv import load_dotenv

# Read backend/.env (if it exists) and put its values into environment variables.
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
