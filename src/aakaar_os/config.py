"""Server configuration, risk tiers, and default settings."""

from __future__ import annotations

from enum import Enum


# ---------------------------------------------------------------------------
# Server identity
# ---------------------------------------------------------------------------

SERVER_NAME = "aakaar-os"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2026-07-28"


# ---------------------------------------------------------------------------
# Risk tiers
# ---------------------------------------------------------------------------

class RiskTier(str, Enum):
    R0 = "R0"  # read-only, low sensitivity
    R1 = "R1"  # reversible user setting
    R2 = "R2"  # user-data or privacy impact
    R3 = "R3"  # privileged / system-wide / disruptive


# ---------------------------------------------------------------------------
# Limits & defaults
# ---------------------------------------------------------------------------

MAX_SEARCH_RESULTS = 50
MAX_LOG_LINES = 100
MAX_FILE_READ_BYTES = 1_048_576  # 1 MB
MAX_SAMPLE_WINDOW_SECONDS = 10
MAX_COPIES_PRINT = 10
DEFAULT_PAGINATION_LIMIT = 25
