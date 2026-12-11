"""Persistent access prerequisites. Never stores a temporary password or invitation token."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime


def read(user: str) -> dict:
    return (
        frappe.db.get_value(
            "Suite Account State",
            user,
            ["account", "operation", "status", "must_change_password", "temporary_expires_at"],
            as_dict=True,
        )
        or {}
    )


def read_all() -> dict[str, dict]:
    """Every user's state at once, keyed by user, for directory listings."""
    return {
        state.name: state
        for state in frappe.get_all(
            "Suite Account State",
            fields=["name", "account", "operation", "status", "must_change_password", "temporary_expires_at"],
        )
    }


def write(user: str, **values) -> None:
    frappe.db.get_value("User", user, "name", for_update=True)
    doc = (
        frappe.get_doc("Suite Account State", user)
        if frappe.db.exists("Suite Account State", user)
        else frappe.get_doc({"doctype": "Suite Account State", "user": user})
    )
    doc.update(values)
    doc.save(ignore_permissions=True)


def require_temporary_valid(user: str) -> None:
    state = read(user)
    if state.get("must_change_password") and (
        not state.get("temporary_expires_at") or get_datetime(state["temporary_expires_at"]) <= now_datetime()
    ):
        frappe.throw(
            _("Your temporary password has expired. Ask an Admin for a replacement."),
            frappe.AuthenticationError,
        )
