# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class DriveComment(Document):
    def validate(self) -> None:
        thread_node = frappe.db.get_value("Drive Comment Thread", self.thread, "node")
        if not thread_node or thread_node != self.node:
            frappe.throw(_("A Drive comment must name the same node as its thread"))


def on_doctype_update() -> None:
    frappe.db.add_index("Drive Comment", ["thread", "creation"], "comment_thread")
    frappe.db.add_unique("Drive Comment", ["node", "client_id"], constraint_name="comment_node_client")
