# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.mail.install import TARGET_RATE_LIMITS
from suite.suite_core.doctype.rate_limit.rate_limit import create_rate_limit


def execute() -> None:
    """Give an existing site the limits a new one gets from `install.add_rate_limits`."""

    for limit in TARGET_RATE_LIMITS:
        if not frappe.db.exists("Rate Limit", {"method_path": limit["method_path"], "key_": limit["key"]}):
            create_rate_limit(**limit)
