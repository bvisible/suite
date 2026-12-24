# //// Neoffice — added file (no upstream equivalent): the calendars a person keeps at Google, Outlook or Apple, followed
# //// from the settings of the calendar (24.12.2026).
# ////
# //// Upstream draws a calendar held for another system (external.py) and leaves everything else to the integration that
# //// fills it: nobody could add their own from the page, name it, or see that it had stopped being read. An app that
# //// reads such calendars offers it here by the hook `suite_outside_calendars` (one module, below). The page then adds,
# //// names, colours, reads again and removes them, always for the person who asks; without such an app it offers nothing.
# ////
# //// The module offers, `user` being that person:
# ////   SERVICES                                             the services it reads: "Google", "Outlook", "iCloud", "Other"
# ////   outside_calendars(user)                              {calendar: {id, service, read_at, trouble}}
# ////   add_outside_calendar(user, service, address, color)  the calendar, or a ValidationError that says why not
# ////   change_outside_calendar(user, id, title, color)
# ////   read_outside_calendar(user, id)
# ////   remove_outside_calendar(user, id)
# //// `calendar` is an External Calendar, `id` what the app calls it, `read_at` the last reading that went well (ISO 8601,
# //// universal time) and `trouble` a sentence when the last one did not.
# ////
# //// The address of such a calendar is a password: it goes to the app, and nothing here keeps, answers or logs it.
from __future__ import annotations

import frappe
from frappe import _

from suite.calendar.palette import BY_NAME, next_color
from suite.utils.rate_limiter import dynamic_rate_limit

HOOK = "suite_outside_calendars"


def _provider():
    """The app that reads them; None where there is none."""

    for path in frappe.get_hooks(HOOK) or []:
        return frappe.get_module(path)
    return None


def _person() -> str:
    """Who asks: a desk user. A portal user has no calendar here."""

    user = frappe.session.user
    if user == "Guest" or frappe.db.get_value("User", user, "user_type") != "System User":
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    return user


def _own(user: str, calendar: str):
    """The app and what it calls that calendar of the person's; somebody else's does not exist for them."""

    provider = _provider()
    found = provider.outside_calendars(user).get(calendar) if provider else None
    if not found:
        frappe.throw(_("This calendar does not exist."), frappe.DoesNotExistError)
    return provider, found["id"]


def with_state(rows: list[dict]) -> list[dict]:
    """The calendars from outside of the list, those the person follows with where they come from, when they were last read
    and what went wrong. The others (the holidays of the company) come from an integration and stay as they are."""

    provider = _provider() if rows else None
    if not provider:
        return rows
    known = provider.outside_calendars(frappe.session.user)
    for row in rows:
        if found := known.get(row["id"]):
            row["outside"] = {key: found[key] for key in ("service", "read_at", "trouble")}
            row["may_delete"] = 1
    return rows


def change(calendar: str, name: str | None, color: str | None) -> None:
    """The name and the colour are kept here: nothing is written at the source."""

    user = _person()
    provider, id = _own(user, calendar)
    provider.change_outside_calendar(user, id, name, color)


def remove(calendar: str) -> None:
    user = _person()
    provider, id = _own(user, calendar)
    provider.remove_outside_calendar(user, id)


@frappe.whitelist()
def get_services() -> list[str]:
    """What the page may offer to add: nothing where no app reads such calendars."""

    _person()
    provider = _provider()
    return list(provider.SERVICES) if provider else []


# permission-check: ok get_calendars_with_shared refuses another's account; the calendar is added for the session user
@frappe.whitelist(methods=["POST"])
@dynamic_rate_limit()
def follow_calendar(account: str, service: str, address: str) -> str:
    """Adds a calendar of the person's, read at once, and answers its `external|id` name. It wears the first colour that no
    calendar of their list has."""

    from suite.calendar.api import get_calendars_with_shared
    from suite.calendar.external import EXTERNAL_ACCOUNT

    user = _person()
    provider = _provider()
    if not provider:
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    worn = [row["palette"] or row["color"] for row in get_calendars_with_shared(account)]
    calendar = provider.add_outside_calendar(user, service, address, BY_NAME[next_color(worn)].light)
    return f"{EXTERNAL_ACCOUNT}|{calendar}"


# permission-check: ok _own refuses a calendar the session user does not follow
@frappe.whitelist(methods=["POST"])
@dynamic_rate_limit()
def read_again(calendar: str) -> dict:
    """Reads it now rather than at the next quarter of an hour, and answers its state."""

    user = _person()
    provider, id = _own(user, calendar)
    provider.read_outside_calendar(user, id)
    state = provider.outside_calendars(user).get(calendar) or {}
    return {key: state.get(key) for key in ("service", "read_at", "trouble")}
