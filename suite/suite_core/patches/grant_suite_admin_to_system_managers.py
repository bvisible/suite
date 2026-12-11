"""One-time migration of existing business administrators (admin spec §10.2)."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def execute() -> None:
    from suite.suite_core.storage import state

    state()
    for user in frappe.get_all(
        "Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent"
    ):
        if user in ("Administrator", "Guest"):
            continue
        doc = frappe.get_doc("User", user)
        if not any(role.role == "Suite Admin" for role in doc.roles):
            doc.add_roles("Suite Admin")
