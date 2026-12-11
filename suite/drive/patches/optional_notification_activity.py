# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def execute() -> None:
    """Drop the setter an earlier Cleanup run used to make `Drive Notification.activity` required.

    A notification now points at an activity or at a download, and the DocType
    controller requires exactly one of them. Idempotent.
    """
    frappe.db.delete(
        "Property Setter",
        {"doc_type": "Drive Notification", "field_name": "activity", "property": "reqd"},
    )
    frappe.clear_cache(doctype="Drive Notification")
