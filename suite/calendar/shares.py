# //// Neoffice — added file (no upstream equivalent): who a calendar kept in Neoffice is shared with (24.12.2026).
# ////
# //// Upstream shares a calendar through the mail server. A desk user without a mailbox there has a calendar kept in
# //// Frappe (local.py), and sharing it was refused: « Sharing needs a mail account. » Here its owner gives it to a
# //// colleague, to read or to modify; the colleague finds it in their own list, in Neoffice and in Neodesk.
# ////
# //// This file holds who has what. What somebody invited may see and change of the account is guest.py, which every
# //// call on somebody else's account goes through: nothing else in the account is open to them.
from __future__ import annotations

import frappe
from frappe import _

SHARE = "Local Calendar Share"
READ, WRITE = "Read", "Write"

# What a level gives, in the rights of the calendar protocol (JMAP).
RIGHTS = {
    READ: {"mayReadFreeBusy": True, "mayReadItems": True},
    WRITE: {"mayReadFreeBusy": True, "mayReadItems": True, "mayWriteAll": True, "mayWriteOwn": True},
}


def level_of(rights: dict | None) -> str | None:
    """The level a set of rights stands for, None when it opens nothing."""

    rights = rights or {}
    if rights.get("mayWriteAll"):
        return WRITE
    return READ if rights.get("mayReadItems") else None


def given_to(user: str, account: str | None = None) -> list[dict]:
    """Each calendar a desk user is given: its account, its id, its level. A portal user is given none, whatever
    was given to them before they became one."""

    if not user or user == "Guest" or frappe.db.get_value("User", user, "user_type") != "System User":
        return []
    share, calendar = frappe.qb.DocType(SHARE), frappe.qb.DocType("Local Calendar")
    query = (
        frappe.qb.from_(share)
        .inner_join(calendar)
        .on(share.calendar == calendar.name)
        .where(share.user == user)
        .select(calendar.account, share.calendar, share.level)
        .orderby(calendar.creation)
    )
    if account:
        query = query.where(calendar.account == account)
    return query.run(as_dict=True)


def levels_for(user: str, account: str) -> dict[str, str]:
    """`{calendar: level}` of what a person is given in that account."""

    return {row.calendar: row.level for row in given_to(user, account)}


def names_given_to(user: str) -> list[str]:
    """The calendars a person is given, as the list of the page names them (`account|id`)."""

    return [f"{row.account}|{row.calendar}" for row in given_to(user)]


def is_guest(account: str, user: str | None = None) -> bool:
    """Whether that account is somebody else's, who shares something of it with the person who asks."""

    from suite.calendar.local import is_local_account

    user = user or frappe.session.user
    if (
        not is_local_account(account)
        or frappe.db.get_value("Local Calendar Account", account, "user") == user
    ):
        return False
    return bool(given_to(user, account))


def owner_name(account: str) -> str:
    """Whose account it is, for somebody it is shared with; nothing to say of one's own, nor of a mail account."""

    if not is_guest(account):
        return ""
    user, former = frappe.db.get_value("Local Calendar Account", account, ["user", "former_user"])
    return name_of(user) if user else former or ""


def name_of(user: str) -> str:
    return frappe.get_cached_value("User", user, "full_name") or user


def people_of(calendars: list[str]) -> dict[str, dict[str, str]]:
    """`{calendar: {person: level}}`, in the order they were given it."""

    people: dict[str, dict[str, str]] = {}
    if calendars:
        for row in frappe.get_all(
            SHARE, {"calendar": ["in", calendars]}, ["calendar", "user", "level"], order_by="creation asc"
        ):
            people.setdefault(row.calendar, {})[row.user] = row.level
    return people


def colleagues(but: str) -> list[dict]:
    """The people a calendar can be given to: the site's other desk users."""

    return [
        {"id": user.name, "name": user.full_name or user.name, "email": user.email or user.name}
        for user in frappe.get_all(
            "User",
            {"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest", but]]},
            ["name", "full_name", "email"],
            order_by="full_name asc",
        )
    ]


def refusal(owner: str, calendar: str | None, levels: dict[str, str]) -> str | None:
    """Why this list of people cannot be, None when it can. One who has it already stays, even gone since: the rest
    of the list has to remain changeable."""

    kept = people_of([calendar]).get(calendar, {}) if calendar else {}
    if new := levels.keys() - kept.keys():
        offered = {person["id"] for person in colleagues(owner)}
        if new - offered:
            return _("A calendar can only be shared with a colleague who has an account here.")
    return None


def replace(calendar: str, levels: dict[str, str]) -> None:
    """Who has the calendar from now on: the whole list."""

    # The calendar's row is the lock: two lists sent at once would both add the same person.
    frappe.db.get_value("Local Calendar", calendar, "name", for_update=True)
    kept = people_of([calendar]).get(calendar, {})
    if gone := list(kept.keys() - levels.keys()):
        frappe.db.delete(SHARE, {"calendar": calendar, "user": ["in", gone]})
    for user, level in levels.items():
        if user not in kept:
            frappe.get_doc({"doctype": SHARE, "calendar": calendar, "user": user, "level": level}).insert(
                ignore_permissions=True
            )
        elif kept[user] != level:
            frappe.db.set_value(SHARE, {"calendar": calendar, "user": user}, "level", level)


def forget_calendar(calendar: str) -> None:
    frappe.db.delete(SHARE, {"calendar": calendar})


def forget_person(user: str) -> None:
    """Somebody's account is deleted: what they were given goes with it (the link would refuse the deletion)."""

    frappe.db.delete(SHARE, {"user": user})
