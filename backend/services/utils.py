"""
Shared utility functions for the services layer.
"""

from datetime import datetime, timezone
from typing import Optional


def epoch_to_iso(epoch_val: Optional[int]) -> Optional[str]:
    """Convert a Unix epoch timestamp to an ISO-8601 string (UTC).

    Auto-detects seconds vs. milliseconds: values > 1e12 are treated as
    milliseconds (any timestamp after ~2001 in ms).

    Returns None if the input is None.
    """
    if epoch_val is None:
        return None
    if epoch_val > 1e12:
        epoch_val = epoch_val / 1000
    return datetime.fromtimestamp(epoch_val, tz=timezone.utc).isoformat()
