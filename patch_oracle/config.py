"""Settings, read from environment variables with sensible defaults."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
RAW_DIR = DATA_DIR / "raw"
CHANGES_FILE = DATA_DIR / "changes.jsonl"
REJECTED_FILE = DATA_DIR / "rejected.jsonl"
LOG_FILE = Path(os.getenv("LOG_FILE", "log.jsonl"))
CHROMA_DIR = os.getenv("CHROMA_DIR", "chroma_db_v2")
COLLECTION = "patch_changes"

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-6")
CLAUDE_EFFORT = os.getenv("CLAUDE_EFFORT", "high")  # low, medium, high, xhigh or max
TOP_K = int(os.getenv("TOP_K", "15"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
ASKS_PER_MINUTE = int(os.getenv("ASKS_PER_MINUTE", "10"))
ASKS_PER_DAY = int(os.getenv("ASKS_PER_DAY", "300"))
