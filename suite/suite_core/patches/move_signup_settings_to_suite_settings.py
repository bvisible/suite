# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

FIELDS = ("allow_signup", "signup_domains")


def execute() -> None:
    """Carry a site's signup choice from Mail Settings to Suite Settings, where the fields now live.

    Before model sync, while the old values are sure to be there: a later save of Mail Settings
    drops the values of fields it no longer has.
    """

    saved = frappe.db.get_singles_dict("Mail Settings")
    moved = {field: saved[field] for field in FIELDS if field in saved}
    if moved:
        frappe.db.set_single_value("Suite Settings", moved, update_modified=False)
        frappe.db.delete("Singles", {"doctype": "Mail Settings", "field": ("in", FIELDS)})
