# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from collections.abc import Iterable

import frappe
from frappe import _
from frappe.core.doctype.user.user import User, generate_keys
from frappe.utils.caching import request_cache

from suite.utils import user_context

RESERVED_USERS = ("Guest", "Administrator")
GUEST_ROLE = "Suite Guest"
MEMBER_ROLES = ("Suite User", "Suite Admin")  # //// Neoffice — read by `outside_organization`


def is_administrator(user: str) -> bool:
    """Returns True if the user is Administrator else False."""

    return bool(user) and user.strip().casefold() == "administrator"


@request_cache
def has_role(user: str, roles: str | list) -> bool:
    """Returns True if the user has any of the given roles else False."""

    if isinstance(roles, str):
        roles = [roles]

    user_roles = frappe.get_roles(user)
    for role in roles:
        if role in user_roles:
            return True

    return False


@request_cache
def is_system_manager(user: str) -> bool:
    """Returns True if the user is Administrator or System Manager else False."""

    return is_administrator(user) or has_role(user, "System Manager")


@request_cache
def is_suite_admin(user: str) -> bool:
    """Returns True if the user is a Suite Admin else False."""

    return has_role(user, "Suite Admin")


@request_cache
def is_suite_user(user: str) -> bool:
    """Returns True if the user is a Suite User else False."""

    return has_role(user, "Suite User")


def is_suite_guest(user: str) -> bool:
    """Returns True if the user is a Suite Guest, a person from outside the company, else False.

    Frappe's anonymous `Guest` user is a different thing, a visitor who is not
    signed in, and Administrator is never a Suite Guest. The answer is read
    fresh each time, so a role change earlier in the same request counts.
    """
    return user not in RESERVED_USERS and GUEST_ROLE in frappe.get_roles(user)


def suite_guests(users: Iterable[str]) -> set[str]:
    """Answer which of `users` are Suite Guests, in one query."""
    wanted = sorted({user for user in users if user and user not in RESERVED_USERS})
    if not wanted:
        return set()
    return set(
        frappe.get_all(
            "Has Role",
            filters={"parenttype": "User", "role": GUEST_ROLE, "parent": ["in", wanted]},
            pluck="parent",
        )
    )


# //// Neoffice — upstream knows two kinds of account, its members and its Suite Guests, and counts every account that is not a
# //// Suite Guest as the organization. Our sites also hold the accounts of a shop's customers, suppliers and club members:
# //// Website Users with no Suite role, and whatever the staff shared with « everyone in your organization » opened for them
# //// (27.12.2026). The organization is the staff: a desk account, or whoever holds a Suite role. Drop these two when upstream
# //// asks as much of an account.
def is_outside_organization(user: str) -> bool:
    """Returns True for a signed-in account that is not the company's own: a Suite Guest, or a customer of the portal."""
    if user in RESERVED_USERS:
        return False
    roles = set(frappe.get_roles(user))
    if GUEST_ROLE in roles:
        return True
    # //// Neoffice — read before the account's type: the roles are at hand, the account may cost queries.
    if roles.intersection(MEMBER_ROLES):
        return False
    return frappe.get_cached_value("User", user, "user_type") == "Website User"


def outside_organization(users: Iterable[str]) -> set[str]:
    """Answer which of `users` are from outside the company, in two queries (see `is_outside_organization`)."""
    wanted = sorted({user for user in users if user and user not in RESERVED_USERS})
    if not wanted:
        return set()
    portal = frappe.get_all("User", {"name": ["in", wanted], "user_type": "Website User"}, pluck="name")
    held = frappe.get_all(
        "Has Role",
        filters={"parenttype": "User", "role": ["in", [GUEST_ROLE, *MEMBER_ROLES]], "parent": ["in", wanted]},
        fields=["parent", "role"],
    )
    guests = {row.parent for row in held if row.role == GUEST_ROLE}
    members = {row.parent for row in held if row.role != GUEST_ROLE}
    return guests | (set(portal) - members)


MEMBER_RANK = 0
SYSTEM_MANAGER_RANK = 1
ADMINISTRATOR_RANK = 2


def rank(user: str) -> int:
    """Rank Administrator above System Managers, and them above everyone else, Suite Admins included."""
    if is_administrator(user):
        return ADMINISTRATOR_RANK

    return SYSTEM_MANAGER_RANK if "System Manager" in frappe.get_roles(user) else MEMBER_RANK


def is_outranked_by(user: str, other: str) -> bool:
    """Answer whether `other` is a technical identity that `user` has no authority over."""

    return rank(other) > rank(user)


def users_outranking(user: str) -> list[str]:
    """Every user who outranks `user`."""

    caller = rank(user)
    if caller == ADMINISTRATOR_RANK:
        return []
    above = ["Administrator"]
    if caller == MEMBER_RANK:
        filters = {"role": "System Manager", "parenttype": "User", "parent": ("!=", "Administrator")}
        above += frappe.get_all("Has Role", filters, pluck="parent", distinct=True)
    return above


def is_user_enabled(user: str) -> bool:
    """Returns True if the user account is enabled else False."""

    return bool(frappe.db.get_value("User", user, "enabled"))


def assign_role(user: User, role_name: str) -> None:
    """Append `role_name` to an in-memory User doc, creating the Role if missing.

    Meant to be called from a `before_insert` hook so the role is part of the
    document Frappe validates. Assigning roles after insert is too late for
    `User.check_roles_added` (which warns "Newly created user X has no roles
    enabled"), and it costs an extra `User.save` per role.

    When the Role does not yet exist (e.g. programmatic site setup before the
    fixture syncs) it is created without Desk access so it matches its fixture.
    """
    # //// Neoffice — upstream (b0ca89d61a and dde63c9d7e) gives the Suite roles Desk access again. Not here: a Role
    # //// has it unless told otherwise, `User.set_system_user` reads the type off the roles, and a shop's customers
    # //// would be staff. Held by the contracts of NEOFFICE_FORK_MARKERS.md and suite/suite_core/neoffice.py.
    identifier = user.name or user.email
    if not identifier or identifier in RESERVED_USERS:
        return

    if not frappe.db.exists("Role", role_name):
        # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
        frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 0}).insert(
            ignore_permissions=True
        )

    if any(row.role == role_name for row in user.get("roles") or []):
        return

    user.append("roles", {"role": role_name})


def assign_suite_role(user: User, method: str | None = None) -> None:
    """Grant the suite-wide "Suite User" role to a new System User.

    Wired to the User `before_insert` hook so new staff get suite access
    (mail, calendar, meet, ...) before Frappe validates the document — see
    `assign_role` for why assignment happens before insert. A Website User, such
    as another app's customer, is left out.
    """

    if user.user_type == "System User":
        assign_role(user, "Suite User")


@frappe.whitelist(methods=["POST"])
def generate_user_keys(user: str) -> dict:
    """Generates API and Secret keys for the user."""

    user = frappe.db.get_value("User", user, "name") or user
    session_user = frappe.session.user
    if session_user == user or (is_system_manager(session_user) and not is_outranked_by(session_user, user)):
        with user_context("Administrator"):
            return generate_keys(user)

    frappe.throw(_("Not permitted"), frappe.PermissionError)
