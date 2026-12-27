# //// Neoffice — added file (no upstream equivalent): whether a calendar that is not one's own is shown, one choice per
# //// person for every screen (24.12.2026).
# ////
# //// Upstream keeps the switch of a calendar on the calendar itself (`isVisible`, on the mail server). The server refuses
# //// it on a calendar somebody shares read only, so the page kept that choice in the browser: the same person had two
# //// lists on two computers, and Neodesk could not know. On a calendar kept in Neoffice it would be the owner's switch.
# //// So a calendar of somebody else, or one from outside (Google...), is shown unless the person hides it, and what
# //// they choose is kept with them. One's own calendar keeps upstream's switch, and the dates of Neoffice the one of
# //// the app that gives them (sources.py).
from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint

from suite.calendar import frappe_hr, shares
from suite.calendar.external import EXTERNAL_ACCOUNT, calendars_for

KEY = "suite_calendars_shown"


def is_own(account: str) -> bool:
    """Whether this is the account of the person who asks: the calendar kept in Neoffice, or their own mail account.
    Not a team's, not a colleague's, not what comes from outside."""

    from suite.calendar.local import is_local_account
    from suite.mail import personal_account

    if account == EXTERNAL_ACCOUNT:
        return False
    if is_local_account(account):
        return frappe.db.get_value("Local Calendar Account", account, "user") == frappe.session.user
    return personal_account(frappe.session.user) == account


def with_choices(rows: list[dict]) -> list[dict]:
    """The calendars of a list, each that is not the person's own as they last left it."""

    own = {account: is_own(account) for account in {row["account"] for row in rows}}
    if all(own.values()):
        return rows
    kept = _kept()
    for row in rows:
        if not own[row["account"]] and row["name"] in kept:
            row["visible"] = kept[row["name"]]
    return rows


def keep(account: str, id: str, visible) -> None:
    """Keeps the choice of the person who asks, for a calendar they are given and that is not theirs."""

    if not _is_given(account, id):
        frappe.throw(_("This calendar does not exist."), frappe.DoesNotExistError)
    # Read again under a lock: two switches flipped one after the other are two requests that can overlap.
    kept = _kept(lock=True)
    kept[f"{account}|{id}"] = 1 if cint(visible) else 0
    frappe.defaults.set_user_default(KEY, json.dumps(kept), user=frappe.session.user)


def _kept(lock: bool = False) -> dict[str, int]:
    raw = frappe.db.get_value(
        "DefaultValue", {"parent": frappe.session.user, "defkey": KEY}, "defvalue", for_update=lock
    )
    try:
        return {name: cint(value) for name, value in (json.loads(raw or "{}") or {}).items()}
    except ValueError:
        return {}


def _is_given(account: str, id: str) -> bool:
    from suite.mail.doctype.user_account.user_account import is_jmap_account_belongs_to_user

    if account == EXTERNAL_ACCOUNT:
        return any(calendar.name == id for calendar in calendars_for(frappe.session.user))
    if account == frappe_hr.ACCOUNT:
        return any(row["id"] == id for row in frappe_hr.calendar_rows(frappe.session.user))
    return bool(is_jmap_account_belongs_to_user(account)) or id in shares.levels_for(
        frappe.session.user, account
    )
