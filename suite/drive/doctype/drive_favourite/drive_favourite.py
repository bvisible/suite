# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe.model.document import Document


class DriveFavourite(Document):
    pass


def on_doctype_update() -> None:
    frappe.db.add_unique("Drive Favourite", ["user", "node"], constraint_name="fav_user_node")
