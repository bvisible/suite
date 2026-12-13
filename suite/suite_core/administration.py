"""Business administration, independent of Mail availability (§2 and §4 of the admin spec)."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _

from suite.suite_core import account_state
from suite.utils.user import is_suite_admin, is_user_enabled

ADMIN_ROLES_SQL = """
SELECT parent FROM `tabHas Role`
WHERE role = 'Suite Admin' AND parenttype = 'User'
FOR UPDATE
"""


def require_admin() -> str:
    user = frappe.session.user
    if user == "Guest" or not is_user_enabled(user) or (user != "Administrator" and not is_suite_admin(user)):
        frappe.throw(_("Only an active Suite Admin can administer this site"), frappe.PermissionError)
    return user


def list_users() -> list[dict]:
    require_admin()
    rows = frappe.get_all(
        "User",
        filters={"name": ["not in", ["Administrator", "Guest"]]},
        fields=["name", "email", "full_name", "user_image", "enabled"],
        order_by="full_name asc",
    )
    admins = set(
        frappe.get_all("Has Role", filters={"role": "Suite Admin", "parenttype": "User"}, pluck="parent")
    )
    lifecycle_by_user = account_state.read_all()
    for row in rows:
        row["full_name"] = row["full_name"] or row["name"]
        row["is_admin"] = row["name"] in admins
        row["enabled"] = bool(row["enabled"])
        lifecycle = lifecycle_by_user.get(row["name"], {})
        row["account"] = lifecycle.get("account")
        row["setup_status"] = lifecycle.get("status") or "Active"
        row["must_change_password"] = bool(lifecycle.get("must_change_password"))
    return rows


# //// Neoffice — `vouched_by`: the app that checked its own caller's right (see the comment in the body).
def guard_user_change(
    user: str, *, is_admin: bool | None = None, enabled: bool | None = None, vouched_by: str | None = None
) -> None:
    """Serialize admin demotion/suspension; recovery identities are never targets."""
    # //// Neoffice — an app of ours that already checked the right of its own caller (the crews of the site, the
    # //// account an employee is given) activates or suspends an account it manages: `vouched_by` names it. Only
    # //// the "caller is a Suite Admin" test is skipped: the recovery accounts, the last active admin and the
    # //// account of the caller itself stay protected. Giving or taking the Suite Admin role never skips it (the
    # //// call in `composition/users.py` passes no `vouched_by`). Drop it when upstream lets a server-side caller
    # //// that checked its own right change `enabled`, or when no app of ours does it any more.
    if vouched_by:
        from suite.suite_core.audit import record

        caller = frappe.session.user
        record("users.access_change_vouched", user, vouched_by)
    else:
        caller = require_admin()
    if user in ("Administrator", "Guest"):
        frappe.throw(_("Recovery accounts cannot be changed here"), frappe.PermissionError)
    rows = frappe.db.sql(
        "SELECT name, enabled FROM `tabUser` WHERE name NOT IN ('Administrator', 'Guest') ORDER BY name FOR UPDATE",
        as_dict=True,
    )
    target = next((row for row in rows if row.name == user), None)
    if target is None:
        frappe.throw(_("User does not exist"), frappe.DoesNotExistError)
    if enabled is False and user == caller:
        frappe.throw(_("You cannot disable your own account"), frappe.ValidationError)
    admins = {row[0] for row in frappe.db.sql(ADMIN_ROLES_SQL)}
    removing = is_admin is False or enabled is False
    active = {row.name for row in rows if row.enabled and row.name in admins and row.name != "Administrator"}
    if removing and user in active and len(active) == 1:
        frappe.throw(_("The last active Admin cannot be demoted or disabled"), frappe.ValidationError)


def update_user(
    user: str, *, is_admin: bool | None = None, enabled: bool | None = None, full_name: str | None = None
) -> list[dict]:
    guard_user_change(user, is_admin=is_admin, enabled=enabled)
    doc = frappe.get_doc("User", user)
    if full_name is not None:
        if not full_name.strip():
            frappe.throw(_("A display name is required"))
        first, _separator, last = full_name.strip().partition(" ")
        doc.first_name = first
        doc.last_name = last or None
    if is_admin is not None:
        if is_admin:
            doc.append_roles("Suite Admin")
        else:
            doc.set("roles", [row for row in doc.roles if row.role != "Suite Admin"])
    if enabled is not None:
        doc.enabled = int(enabled)
    doc.save(ignore_permissions=True)
    from suite.api.account import forget_logged_in_users

    forget_logged_in_users()
    from suite.suite_core.audit import record

    record("users.update", user, "completed")
    if user == frappe.session.user and is_admin is False:
        return []
    return list_users()
