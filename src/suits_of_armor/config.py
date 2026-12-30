"""Project settings in one place.

Secrets never live here. They come from environment variables (see .env.example).
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Where things live on disk. data/external and data/cache are gitignored,
# because they hold full contract text or raw downloads (CLAUDE.md rule 10).
DATA_DIR = REPO_ROOT / "data"
EXTERNAL_DIR = DATA_DIR / "external"
CACHE_DIR = DATA_DIR / "cache"
CANDIDATES_DIR = DATA_DIR / "candidates"
LABELS_DIR = DATA_DIR / "labels"
RELEASE_DIR = DATA_DIR / "release"
DB_PATH = DATA_DIR / "cache" / "suits_of_armor.duckdb"

MAUD_DIR = EXTERNAL_DIR / "maud"

# SEC EDGAR. The SEC limit is 10 requests per second; we use half (decision D1).
SEC_MAX_REQUESTS_PER_SECOND = 5
SEC_USER_AGENT_ENV = "SEC_USER_AGENT"


def sec_user_agent() -> str:
    """Return the SEC User-Agent from the environment, or fail loudly.

    The SEC asks automated clients to identify themselves with a name and
    email. We never hard-code one, so the owner's email never enters the repo.
    """
    value = os.environ.get(SEC_USER_AGENT_ENV, "").strip()
    if not value:
        raise RuntimeError(
            f"Set {SEC_USER_AGENT_ENV} (for example in .env) before calling SEC EDGAR."
        )
    return value


# Models (decision D10). Names are chosen in milestone 5; nothing calls a model yet.
MODELS: dict[str, str] = {}

# Hard cost cap per run in U.S. dollars (decision D10). Runs above this need
# the owner's approval first.
COST_CAP_USD = 5.00
