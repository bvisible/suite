# //// Neoffice — added file (no upstream equivalent): the switch of a calendar that is not one's own is kept with the
# //// person, for every screen (suite/calendar/shown.py). An outside calendar needs no mail server, so it stands here
# //// for any calendar that is somebody else's.
from __future__ import annotations

from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from suite.calendar import external_store
from suite.calendar.api import edit_calendar, get_calendars_with_shared
from suite.calendar.doctype.calendar.calendar import set_calendar_visibility
from suite.calendar.local import get_local_account
from suite.calendar.shown import KEY

READER = "essais+cal-lecteur@neoemail.ch"
OTHER = "essais+cal-autre@neoemail.ch"
OUTSIDER = "essais+cal-sans-rien@neoemail.ch"


def _desk_user(email: str) -> str:
    if not frappe.db.exists("User", email):
        with mock.patch("suite.mail.events._should_provision_mail", return_value=False):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": "Essai calendrier",
                    "send_welcome_email": 0,
                    "user_type": "System User",
                    "roles": [{"role": "Employee"}] if frappe.db.exists("Role", "Employee") else [],
                }
            ).insert(ignore_permissions=True)
    frappe.db.set_value("User", email, "user_type", "System User")
    return email


class TestWhatIsShown(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for user in (READER, OTHER, OUTSIDER):
            _desk_user(user)
        cls.outside = external_store.upsert_calendar(
            source="Test of what is shown", source_key="outside", calendar_name="Outside", color="#0AA145"
        )
        external_store.replace_assignments(cls.outside, [READER, OTHER])

    def tearDown(self):
        frappe.set_user("Administrator")
        for user in (READER, OTHER):
            frappe.defaults.clear_user_default(KEY, user)

    def rows(self, user: str) -> dict[str, dict]:
        frappe.set_user(user)
        account = get_local_account(user)
        return {row["id"]: row for row in get_calendars_with_shared(account)}

    def test_a_calendar_from_outside_is_shown_until_it_is_hidden(self):
        self.assertEqual(self.rows(READER)[self.outside]["visible"], 1)

        edit_calendar("external", self.outside, visible=False)
        self.assertEqual(self.rows(READER)[self.outside]["visible"], 0)

        edit_calendar("external", self.outside, visible=True)
        self.assertEqual(self.rows(READER)[self.outside]["visible"], 1)

    def test_what_one_person_hides_the_other_still_sees(self):
        frappe.set_user(READER)
        edit_calendar("external", self.outside, visible=False)
        self.assertEqual(self.rows(OTHER)[self.outside]["visible"], 1)

    def test_neodesk_flips_the_same_switch(self):
        frappe.set_user(OTHER)
        set_calendar_visibility("external", self.outside, 0)
        self.assertEqual(self.rows(OTHER)[self.outside]["visible"], 0)
        set_calendar_visibility("external", self.outside, 1)
        self.assertEqual(self.rows(OTHER)[self.outside]["visible"], 1)

    def test_ones_own_calendar_keeps_its_own_switch(self):
        frappe.set_user(READER)
        account = get_local_account(READER)
        own = next(row["id"] for row in get_calendars_with_shared(account) if row["account"] == account)
        edit_calendar(account, own, visible=False)
        self.assertEqual(self.rows(READER)[own]["visible"], 0)
        self.assertFalse(frappe.db.exists("DefaultValue", {"parent": READER, "defkey": KEY}))
        edit_calendar(account, own, visible=True)

    def test_a_calendar_nobody_gave_them_is_refused(self):
        frappe.set_user(OUTSIDER)
        with self.assertRaises(frappe.DoesNotExistError):
            edit_calendar("external", self.outside, visible=False)
        self.assertFalse(frappe.db.exists("DefaultValue", {"parent": OUTSIDER, "defkey": KEY}))

    def test_hiding_does_not_open_the_rest_of_the_calendar(self):
        frappe.set_user(READER)
        with self.assertRaises(Exception):
            edit_calendar("external", self.outside, name="Mine now", visible=True)
        self.assertEqual(self.rows(READER)[self.outside]["_name"], "Outside")
