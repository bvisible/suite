# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe.model.document import Document


class DriveDownload(Document):
    """One person's zip of Drive nodes, built in the background and kept for a day."""

    def autoname(self) -> None:
        self.name = frappe.generate_hash(length=32)
