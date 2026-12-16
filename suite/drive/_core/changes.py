"""Coarse, payload-free Drive invalidation after transaction commit."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from collections.abc import Iterable

import frappe
from frappe.utils import now_datetime  # //// Neoffice — for date_folders_above

from suite.drive._core.access import chain_ids

EVENT = "drive:changed"
RECENT_EVENT = "drive:recent"


# //// Neoffice — added: a client that mirrors a folder asks it one thing, « did you move? » (a WebDAV
# //// PROPFIND of depth 0), and the old Drive answered: it re-dated every folder above a change. Upstream
# //// 0.1.0 leaves a folder's `content_modified` empty, so a file added, replaced or removed inside never
# //// showed until the client's next full pass (#4081).
def date_folders_above(node: str) -> None:
    """Stamp the content date of the root and of every folder that holds `node`.

    Root first, then downwards: two writers in sibling folders take these row locks in the same order.
    """
    row = frappe.db.get_value("Drive Node", node, ["name", "root", "path", "kind"], as_dict=True)
    if not row or row.kind == "root":
        return
    now = now_datetime()
    for folder in chain_ids(row)[:-1]:
        frappe.db.set_value("Drive Node", folder, "content_modified", now, update_modified=False)


def emit_for_node(node: str) -> None:
    """Notify the node's owners and current direct or inherited grant holders."""
    row = frappe.db.get_value(
        "Drive Node",
        node,
        ["name", "root", "path", "kind", "owner"],
        as_dict=True,
    )
    if not row:
        return
    ids = set(chain_ids(row))
    if row.kind in ("root", "folder"):
        root = row.name if row.kind == "root" else row.root
        prefix = "%" if row.kind == "root" else f"{row.path or '/'}{row.name}/%"
        descendants = frappe.db.sql(
            """
            SELECT name, owner
            FROM `tabDrive Node`
            WHERE root = %(root)s AND (%(is_root)s OR path LIKE %(prefix)s)
            """,
            {"root": root, "is_root": row.kind == "root", "prefix": prefix},
            as_dict=True,
        )
        ids.update(descendant.name for descendant in descendants)
        owners = {descendant.owner for descendant in descendants if descendant.owner}
    else:
        owners = set()
    if row.owner:
        owners.add(row.owner)
    principals = frappe.get_all(
        "Drive Grant",
        filters={"node": ["in", tuple(ids)]},
        pluck="principal",
    )
    emit_for_principals((*owners, *principals))


def emit_for_principals(principals: Iterable[str]) -> None:
    """Expand user and group principals, then address each user room once."""
    users = set()
    groups = set()
    general = False
    for principal in principals:
        if not isinstance(principal, str) or not principal:
            continue
        if principal == "$GENERAL":
            general = True
        elif principal.startswith("$GROUP:"):
            groups.add(principal.removeprefix("$GROUP:"))
        elif not principal.startswith("$") and principal != "Guest":
            users.add(principal)
    if groups:
        users.update(
            frappe.get_all(
                "User Group Member",
                filters={"parent": ["in", tuple(groups)]},
                pluck="user",
            )
        )
    if general:
        users.update(frappe.get_all("User", filters={"enabled": 1}, pluck="name"))
    users.discard("Guest")
    for user in sorted(users):
        frappe.publish_realtime(EVENT, user=user, after_commit=True)


def emit_for_users(users: Iterable[str]) -> None:
    """Address known personal-record owners without reading the grant graph."""
    emit_for_principals(users)


def emit_recent_for(user: str) -> None:
    """Tell one user's tabs that only their Recent list changed.

    A visit changes no node and nothing another user sees, so it sends this
    narrower event instead of `drive:changed`, and an open page refreshes only
    its Recent reads (§9.5).
    """
    frappe.publish_realtime(RECENT_EVENT, user=user, after_commit=True)
