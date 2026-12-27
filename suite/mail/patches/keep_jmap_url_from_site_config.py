# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def execute() -> None:
    """Save the JMAP URL a site took from its site config, which is no longer read for it."""

    url = (frappe.conf.mail or {}).get("server_url")
    if url and not frappe.db.get_single_value("Mail Settings", "server_url"):
        frappe.db.set_single_value("Mail Settings", "server_url", url, update_modified=False)
