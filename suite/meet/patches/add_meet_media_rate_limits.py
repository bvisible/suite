# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.meet.install import MEET_MEDIA_RATE_LIMITS
from suite.suite_core.doctype.rate_limit.rate_limit import create_rate_limit


def execute() -> None:
    """Seed Meet media, chat, activity, and key-exchange rate limits on existing sites."""

    for limit in MEET_MEDIA_RATE_LIMITS:
        if not frappe.db.exists("Rate Limit", {"method_path": limit["method_path"]}):
            create_rate_limit(**limit)
