# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class DriveNotification(Document):
    """One person's inbox entry."""

    def validate(self):
        if sum(map(bool, (self.activity, self.download, self.inbox_message))) != 1:
            frappe.throw(_("A Drive notification contains one activity, download, or message"))


def on_doctype_update() -> None:
    frappe.db.add_unique("Drive Notification", ["activity", "to_user"], constraint_name="notif_activity_user")
    frappe.db.add_index("Drive Notification", ["to_user", "`read`", "creation"], "notif_inbox")
