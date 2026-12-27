"""Has a user's live connections sign in again once one of their sessions ends."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def after_activity_logged(doc, method: str | None = None) -> None:
    """Frappe logs every session it deletes, whoever asked for it, and commits the two together.

    `realtime/handlers.js` then drops the user's connections. Clients reconnect by themselves, and
    Frappe checks the session of each connection it accepts.
    """
    if doc.operation == "Logout" and doc.user and doc.user != "Guest":
        frappe.publish_realtime("suite_session_ended", {}, user=doc.user, after_commit=True)
