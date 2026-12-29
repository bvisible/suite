# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.mail.install import RATE_LIMITS
from suite.suite_core.doctype.rate_limit.rate_limit import create_rate_limit


def execute() -> None:
    """Give an existing site the limit a new one gets from `install.add_rate_limits`."""

    method_path = "suite.mail.api.mail.fetch_attachments_as_zip"
    if frappe.db.exists("Rate Limit", {"method_path": method_path}):
        return
    for limit in RATE_LIMITS:
        if limit["method_path"] == method_path:
            create_rate_limit(**limit)
