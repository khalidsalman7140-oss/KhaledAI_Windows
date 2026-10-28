"""Small, device-independent parser for spoken wake phrases."""

import re
from typing import Optional


_WAKE_PREFIX = re.compile(
    r"^\s*(?:يا\s+[\u0600-\u06ff]{2,}|hey\s+[\w-]{2,})[\s،,:!؟?.]*(.*)$",
    re.IGNORECASE,
)


def extract_command_after_wake(text: str) -> Optional[str]:
    """Return trailing command text, empty string for a wake-only phrase, or None."""
    match = _WAKE_PREFIX.match(text or "")
    return match.group(1).strip() if match else None