# //// Neoffice — added file (no upstream equivalent). A calendar kept in Neoffice (suite/calendar/local.py) is found by
# //// its user's e-mail, and stayed in place when that user was deleted by force: the next person given the address opened
# //// it. The deletion closes it now; this closes those left before. Remove once every instance has run it.
from __future__ import annotations

import frappe

from suite.calendar.local import close_local_account


def execute() -> None:
    users = frappe.get_all("Local Calendar Account", {"user": ["is", "set"]}, pluck="user")
    known = set(frappe.get_all("User", {"name": ["in", users]}, pluck="name")) if users else set()
    for user in users:
        if user not in known:
            close_local_account(user)
