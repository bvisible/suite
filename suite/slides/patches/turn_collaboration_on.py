# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.content import log
from suite.slides.content import APP, turn_on


def execute() -> None:
    """Turn Slides' collaboration on, which it then stays."""
    already_on = log.mode(APP) == "on"
    turn_on()
    if not already_on:
        row = {"parent": "Suite Collab Settings", "parentfield": "apps", "app": APP}
        frappe.db.set_value("Suite Collab App", row, "conversion_paused", 1)
        frappe.clear_document_cache("Suite Collab Settings", "Suite Collab Settings")
