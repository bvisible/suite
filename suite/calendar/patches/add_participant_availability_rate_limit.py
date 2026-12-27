# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.calendar.install import PARTICIPANT_AVAILABILITY_RATE_LIMIT
from suite.suite_core.doctype.rate_limit.rate_limit import create_rate_limit


def execute() -> None:
    """Give an existing site the limit a new one gets from `install.add_rate_limits`."""

    method_path = PARTICIPANT_AVAILABILITY_RATE_LIMIT["method_path"]
    if not frappe.db.exists("Rate Limit", {"method_path": method_path}):
        create_rate_limit(**PARTICIPANT_AVAILABILITY_RATE_LIMIT)
