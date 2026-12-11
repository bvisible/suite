# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe.model.document import Document


class DriveRecent(Document):
    pass


def on_doctype_update() -> None:
    frappe.db.add_unique("Drive Recent", ["user", "node"], constraint_name="recent_user_node")
    frappe.db.add_index("Drive Recent", ["user", "opened_at"], "recent_user_opened")
