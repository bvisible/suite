# //// Neoffice — added file (no upstream equivalent): where the calendar of a mail account is found when a colleague shares
# //// it, or when it is a team's, and whose it is said to be (suite/calendar/api; get_account_apps). The mail server is
# //// played: what it answers is given, the accounts are records of the site.
from __future__ import annotations

from collections import defaultdict
from types import SimpleNamespace
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

ME, MARIE = "essais+calendar-mailbox@neoemail.ch", "essais+calendar-marie@neoemail.ch"
MINE, COLLEAGUE, UNKNOWN, TEAM = "sharedtest1", "sharedtest2", "sharedtest3", "sharedtest4"
READ = {"mayReadItems": True, "mayWriteAll": False}
WRITE = {"mayReadItems": True, "mayWriteAll": True}
CALENDARS = {
    MINE: [{"id": "home", "name": "Home", "myRights": WRITE}],
    COLLEAGUE: [
        {"id": "boards", "name": "Boards", "myRights": WRITE},
        {"id": "leaves", "name": "Leaves", "myRights": READ},
    ],
    UNKNOWN: [{"id": "shifts", "name": "Shifts", "myRights": READ}],
    TEAM: [
        {"id": "workshop", "name": "Workshop", "myRights": WRITE},
        {"id": "holidays", "name": "Holidays", "myRights": READ},
    ],
}


def _record(doctype: str, **values) -> None:
    """A row as it is once the mail server has been asked: none of the document's own calls to it."""

    doc = frappe.get_doc({"doctype": doctype, **values})
    if not doc.name:
        doc.set_new_name()
    doc.db_insert()


class TestSharedMailCalendars(IntegrationTestCase):
    def setUp(self):
        from suite.mail.doctype.user_account.user_account import account_apps_cache_key

        for user, name in ((ME, "Paul"), (MARIE, "Marie")):
            if not frappe.db.exists("User", user):
                frappe.get_doc(
                    {
                        "doctype": "User",
                        "email": user,
                        "first_name": name,
                        "last_name": "Exemple",
                        "send_welcome_email": 0,
                        "roles": [{"role": "Desk User"}],
                    }
                ).insert(ignore_permissions=True)
            frappe.db.delete("User Settings", {"user": user})
            _record("User Settings", user=user, username=user)
        for account, login, personal in (
            (MINE, ME, 1),
            (COLLEAGUE, MARIE, 1),
            (UNKNOWN, "someone@elsewhere.invalid", 1),
            (TEAM, "workshop", 0),
        ):
            _record("JMAP Account", name=account, account_id=account, _name=login, is_personal=personal)
            _record("User Account", user=ME, account=account)
        self.addCleanup(frappe.db.rollback)

        frappe.set_user(ME)
        self.addCleanup(frappe.set_user, "Administrator")
        self.keys = [f"calendar|shared_calendars|{ME}", account_apps_cache_key(ME)]
        self.forget()
        self.addCleanup(self.forget)
        client = SimpleNamespace(capabilities=SimpleNamespace(attrs={"calendars": True}))
        for place in ("suite.calendar.api", "suite.mail.jmap"):
            for name, played in (
                ("get_account_client", lambda account: client),
                ("get_across_accounts", lambda client, accounts, call: {a: CALENDARS[a] for a in accounts}),
            ):
                patched = mock.patch(f"{place}.{name}", played)
                patched.start()
                self.addCleanup(patched.stop)

    def forget(self):
        for key in self.keys:
            frappe.cache.delete_value(key)

    def test_a_colleagues_calendar_is_in_the_list_to_read_or_to_modify(self):
        from suite.calendar.api import _shared_calendars

        self.assertEqual(
            sorted(_shared_calendars()),
            [f"{COLLEAGUE}|boards", f"{COLLEAGUE}|leaves", f"{UNKNOWN}|shifts", f"{TEAM}|holidays"],
        )

    def test_the_switcher_keeps_the_teams_account_and_not_the_colleagues(self):
        from suite.mail.doctype.user_account.user_account import get_account_apps

        self.assertEqual(
            {account: said["calendar"] for account, said in get_account_apps().items()},
            {MINE: True, COLLEAGUE: False, UNKNOWN: False, TEAM: True},
        )

    def test_it_is_said_whose_a_colleagues_calendar_is(self):
        from suite.calendar.api import _calendar_rows

        def fetched(account: str, limit: int) -> list[dict]:
            return [defaultdict(lambda: None, account=account, **row) for row in CALENDARS[account]]

        with mock.patch("suite.calendar.api.fetch_calendars", fetched):
            said = {
                account: {row.get("owner_name") for row in _calendar_rows(account)} for account in CALENDARS
            }
        self.assertEqual(
            said,
            {
                MINE: {None},
                COLLEAGUE: {"Marie Exemple"},
                UNKNOWN: {"someone@elsewhere.invalid"},
                TEAM: {None},
            },
        )
