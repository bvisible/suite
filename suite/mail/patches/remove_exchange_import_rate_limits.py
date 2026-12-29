# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

METHOD_PATHS = (
    "suite.mail.api.account.create_mail_import",
    "suite.mail.api.account.create_calendar_import",
    "suite.mail.api.account.create_contacts_import",
)


def execute() -> None:
    """Drop the limits of the exchange imports, whose methods are gone."""

    for method_path in METHOD_PATHS:
        frappe.db.delete("Rate Limit", {"method_path": method_path})
        frappe.cache.hdel("rate_limits", method_path)
