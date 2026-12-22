# //// Neoffice — added file (no upstream equivalent): a file of the Drive on a task between colleagues (neoffice_theme
# //// `tasks`, 22.12.2026). Frappe's permissions open a Drive Node to nobody but a System Manager: the Drive alone knows who
# //// reads a file. The theme therefore asks it, by three hooks (suite/hooks.py): how a file is named and where it opens, who
# //// may open it, and how whoever is given the task gets to read it. Nothing reads them on a site without the theme.
"""What the tasks between colleagues ask of the Drive."""

from __future__ import annotations

from collections.abc import Iterable

import frappe
from frappe import _

from suite.drive._core import access
from suite.drive._core.nodes import FOLDER_KINDS, node_url
from suite.drive._core.roles import MANAGE, READ
from suite.drive.framework import ACCESS_NODE_FIELDS, principals_for


def places(names: Iterable[str]) -> dict[str, dict]:
    """Return {name: {title, kind, route}} of these nodes, the ones the reader may open (`open_to` was asked first)."""
    rows = frappe.get_all(
        "Drive Node", filters={"name": ["in", list(names)]}, fields=["name", "title", "kind"]
    )
    return {
        row.name: {
            "title": row.title,
            "kind": _("Folder") if row.kind in FOLDER_KINDS else _("File"),
            "route": node_url(row.name, kind=row.kind),
        }
        for row in rows
    }


def open_to(names: Iterable[str], user: str) -> list[str]:
    """Return those of these nodes `user` reads. A trashed file is on no card."""
    rows = frappe.get_all(
        "Drive Node", filters={"name": ["in", list(names)], "state": "Active"}, fields=ACCESS_NODE_FIELDS
    )
    principals = principals_for(user)
    return [row.name for row in rows if access.check(row, READ, principals)]


def share_with(name: str, user: str) -> None:
    """Let `user` read this node, when the session user manages it.

    A whole root is never shared this way, and somebody a deny keeps out stays out: the task goes to them all the same,
    and the sheet says that they cannot open the file. The task's own notice tells them, so the Drive's bell does not.
    """
    node = frappe.db.get_value("Drive Node", name, ACCESS_NODE_FIELDS, as_dict=True)
    if not node or node.kind == "root" or node.state != "Active":
        return
    giver = principals_for(frappe.session.user)
    if access.check(node, MANAGE, giver) and not access.is_blocked(node, principals_for(user)):
        access.grant(name, user, READ, giver, tell_target=False)
