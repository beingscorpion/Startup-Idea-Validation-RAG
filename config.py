"""Environment loading and module constants."""
from __future__ import annotations

import os
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent
_EXPERIMENTS_DIR = _PACKAGE_DIR.parent
_REPO_ROOT = _EXPERIMENTS_DIR.parent


def _load_local_env() -> None:
    """Load KEY=VALUE lines from experiments/.env and repo-root .env (no python-dotenv)."""
    for env_path in (_EXPERIMENTS_DIR / ".env", _REPO_ROOT / ".env"):
        if not env_path.is_file():
            continue
        for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if not key or key in os.environ:
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            os.environ[key] = value


_load_local_env()

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_FALLBACK_MODELS: list[str] = [
    "llama-3.1-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
]
MAX_EXA_SEARCHES = 2
MAX_Q1_FOLLOWUPS = 3
MAX_SLOT_FOLLOWUPS = 2
MAX_EXA_RESULTS_FOR_SYNTHESIS = 3
MAX_CHARS_PER_SEARCH_PAYLOAD = 2500
MAX_TOTAL_SYNTHESIS_CHARS = 6000

DEFAULT_US_JURISDICTION = "US"
REGION_SCOPE = "US"
