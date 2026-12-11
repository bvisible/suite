# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.content import log
from suite.writer.content import APP, turn_on


def execute() -> None:
    """Turn Writer's collaboration on, which it then stays.

    A first turn-on pauses the background conversion until the owner unpauses it after the restart; a document
    someone opens still converts (suite.content.conversions).
    """
    already_on = log.mode(APP) == "on"
    turn_on()
    if not already_on:
        row = {"parent": "Suite Collab Settings", "parentfield": "apps", "app": APP}
        frappe.db.set_value("Suite Collab App", row, "conversion_paused", 1)
        frappe.clear_document_cache("Suite Collab Settings", "Suite Collab Settings")
