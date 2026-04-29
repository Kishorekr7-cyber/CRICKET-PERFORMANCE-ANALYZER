"""
config.py — Centralized configuration for Cricket Performance Analyzer.
All API keys and settings are read from environment variables or .env file.
No hardcoded secrets.
"""
import os
from dotenv import load_dotenv

# Load .env if present (won't override existing env vars)
load_dotenv(override=False)

# ── Application ───────────────────────────────────────────────────────────────
APP_NAME        = "Cricket Performance Analyzer"
APP_SHORT_NAME  = "CricAnalytica"         # used in logo/brand
APP_VERSION     = "2.0.0"
DEBUG           = os.getenv("FLASK_DEBUG", "false").lower() == "true"
PORT            = int(os.getenv("PORT", 5000))
SECRET_KEY      = os.getenv("SECRET_KEY", "cric-perf-analyzer-dev-key-change-in-prod")

# ── Cricket APIs (all FREE) ───────────────────────────────────────────────────
# 1. cricapi.com — free tier: 100 calls/day, sign up at https://cricapi.com/
CRICAPI_KEY     = os.getenv("CRICAPI_KEY", "")          # optional — set for real data
CRICAPI_BASE    = "https://api.cricapi.com/v1"

# 2. Cricbuzz-Live (unofficial, no key needed)
CRICBUZZ_BASE   = "https://cricbuzz-live.vercel.app"

# ── AI / Chatbot ──────────────────────────────────────────────────────────────
# Priority: OpenAI → Anthropic → built-in rule-based bot
OPENAI_API_KEY      = os.getenv("OPENAI_API_KEY", "")      # https://platform.openai.com/
OPENAI_MODEL        = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

ANTHROPIC_API_KEY   = os.getenv("ANTHROPIC_API_KEY", "")   # https://console.anthropic.com/
ANTHROPIC_MODEL     = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# Which AI backend to use: "openai" | "anthropic" | "auto" | "local"
AI_BACKEND          = os.getenv("AI_BACKEND", "auto")       # "auto" picks first available

# ── Caching ───────────────────────────────────────────────────────────────────
LIVE_CACHE_TTL      = int(os.getenv("LIVE_CACHE_TTL", 55))     # seconds
SCORE_CACHE_TTL     = int(os.getenv("SCORE_CACHE_TTL", 30))    # seconds
API_TIMEOUT         = int(os.getenv("API_TIMEOUT", 5))          # seconds

def ai_backend_active() -> str:
    """Return which AI backend is currently configured."""
    if AI_BACKEND == "openai" and OPENAI_API_KEY:
        return "openai"
    if AI_BACKEND == "anthropic" and ANTHROPIC_API_KEY:
        return "anthropic"
    if AI_BACKEND == "auto":
        if OPENAI_API_KEY:    return "openai"
        if ANTHROPIC_API_KEY: return "anthropic"
    return "local"   # built-in rule-based bot

def cricapi_enabled() -> bool:
    return bool(CRICAPI_KEY)
