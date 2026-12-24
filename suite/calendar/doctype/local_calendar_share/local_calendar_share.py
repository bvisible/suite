# //// Neoffice — added file (no upstream equivalent): see the DocType's description and suite/calendar/shares.py.
# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from uuid import uuid7

import frappe
from frappe.model.document import Document


class LocalCalendarShare(Document):
    def autoname(self) -> None:
        self.name = str(uuid7())


def on_doctype_update() -> None:
    """One row for a calendar and a person: a second would outlive the first, and keep the calendar open to them."""

    frappe.db.add_unique("Local Calendar Share", ["calendar", "user"], constraint_name="unique_calendar_user")
