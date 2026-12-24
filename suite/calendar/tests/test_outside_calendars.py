# //// Neoffice — added file (no upstream equivalent): a person's calendars at Google, Outlook or Apple, followed from the
# //// settings of the calendar (suite/calendar/outside.py). The app that reads them is played by a small one, with the
# //// functions the file asks for; the requests are the ones the screens send, each as the person who would.
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from suite.calendar import external_store, outside
from suite.calendar import sources as erp_sources
from suite.calendar.api import (
    create_calendar,
    delete_calendar,
    edit_calendar,
    get_calendar_events_with_shared,
    get_calendars_with_shared,
    search_calendar_events_with_shared,
)
from suite.calendar.local import get_local_account
from suite.calendar.tests.test_shares import OWNER, PORTAL, STRANGER, _as, _user

ADDRESS = "https://calendar.example.org/ical/secret-token-123/basic.ics"
SOURCE = "Test of the calendars from outside"
MEETING = {
    "uid": "1",
    "title": "Séance",
    "location": "Salle bleue",
    "description": "Ordre du jour",
    "starts_on": "2026-10-05 09:00:00",
    "ends_on": "2026-10-05 10:30:00",
}


class Reader:
    """An app that reads calendars from outside: it keeps them in Suite's store, and remembers what it was asked."""

    SERVICES = ("Google", "Other")

    def __init__(self):
        self.kept = {}  # id -> {user, calendar, ...}
        self.asked = []

    def outside_calendars(self, user):
        return {
            each["calendar"]: {
                "id": id,
                "service": each["service"],
                "read_at": each["read_at"],
                "trouble": each["trouble"],
            }
            for id, each in self.kept.items()
            if each["user"] == user
        }

    def add_outside_calendar(self, user, service, address, color):
        if "refused" in address:
            frappe.throw("This address does not lead to a calendar.")
        id = frappe.generate_hash(length=10)
        calendar = external_store.upsert_calendar(SOURCE, id, "Privé", color)
        external_store.replace_events(calendar, [MEETING])
        external_store.replace_assignments(calendar, [user])
        self.kept[id] = {
            "user": user,
            "calendar": calendar,
            "service": service,
            "read_at": "2026-10-05T07:00:00Z",
            "trouble": "",
        }
        return calendar

    def change_outside_calendar(self, user, id, title, color):
        self.asked.append(("change", user, id, title, color))

    def read_outside_calendar(self, user, id):
        self.kept[id].update(
            read_at="2026-10-05T08:00:00Z", trouble="The calendar address could not be found."
        )

    def remove_outside_calendar(self, user, id):
        external_store.remove_calendar(self.kept.pop(id)["calendar"])


class TestTheCalendarsFromOutside(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for user in (OWNER, STRANGER, PORTAL):
            _user(user)

    def setUp(self):
        self.app = Reader()
        patcher = mock.patch.object(outside, "_provider", return_value=self.app)
        patcher.start()
        self.addCleanup(patcher.stop)

    def account(self, user):
        with _as(user):
            return get_local_account(user)

    def follow(self, user=OWNER, address=ADDRESS):
        with _as(user):
            return outside.follow_calendar(self.account(user), "Google", address).split("|")[1]

    def rows(self, user=OWNER):
        with _as(user):
            return {row["id"]: row for row in get_calendars_with_shared(self.account(user))}

    def test_it_is_in_the_list_with_where_it_comes_from_and_a_colour_of_its_own(self):
        before = {row["palette"] for row in self.rows().values()}
        calendar = self.follow()
        row = self.rows()[calendar]
        self.assertEqual((row["account"], row["_name"], row["may_write_all"]), ("external", "Privé", 0))
        self.assertEqual(row["may_delete"], 1, "the person may stop following it")
        state = {"service": "Google", "read_at": "2026-10-05T07:00:00Z", "trouble": ""}
        self.assertEqual(row["outside"], state, "and not what the app calls it")
        self.assertTrue(row["palette"])
        self.assertNotIn(row["palette"], before)
        self.assertEqual(self.rows(STRANGER).keys() & {row["id"]}, set())

    def test_it_does_not_take_the_colour_of_a_list_of_dates(self):
        # On 24.12.2026 a Google calendar came out violet beside the « Events » of Neoffice: nothing told them apart.
        dates = {
            "id": "erp-event",
            "_name": "Events",
            "account": "erp",
            "color": "violet",
            "virtual": 1,
            "empty": 0,
        }
        worn = {row["palette"] for row in self.rows().values()}
        with mock.patch.object(erp_sources, "virtual_calendars", side_effect=lambda account: [dict(dates)]):
            followed = self.follow()
            with _as(OWNER):
                made = create_calendar(self.account(OWNER), "Une couleur libre").split("|")[1]
        rows = self.rows()
        taken = rows[followed]["palette"]
        self.assertNotIn(taken, {*worn, "violet"})
        self.assertNotIn(rows[made]["palette"], {*worn, taken, "violet"})

    def test_an_event_says_where_it_is(self):
        calendar = self.follow()
        with _as(OWNER):
            window = (self.account(OWNER), "2026-10-05T00:00:00Z", "2026-10-06T00:00:00Z", "Europe/Zurich")
            (event,) = [e for e in get_calendar_events_with_shared(*window) if e["account"] == "external"]
            self.assertEqual(
                (event["title"], event["start"], event["duration"]),
                ("Séance", "2026-10-05T09:00:00", "PT1H30M"),
            )
            self.assertEqual(event["locations"], [{"_name": "Salle bleue"}])
            self.assertEqual(event["calendars"][0]["calendar_id"], calendar)
            found = search_calendar_events_with_shared(
                self.account(OWNER), "bleue", filters={"after": "2026-10-01", "before": "2026-10-30"}
            )
            self.assertEqual([each["title"] for each in found], ["Séance"])

    def test_the_place_is_kept_and_a_change_of_place_is_written(self):
        calendar = external_store.upsert_calendar(SOURCE, "place", "Privé")
        self.assertEqual(external_store.replace_events(calendar, [MEETING])["created"], 1)
        again = external_store.replace_events(calendar, [MEETING])
        self.assertEqual(again, {"created": 0, "updated": 0, "removed": 0})
        moved = external_store.replace_events(calendar, [{**MEETING, "location": ""}])
        self.assertEqual(moved["updated"], 1)
        self.assertIsNone(frappe.db.get_value("External Calendar Event", {"calendar": calendar}, "location"))

    def test_a_refusal_is_told_to_the_person_and_adds_nothing(self):
        before = self.rows().keys()
        with self.assertRaisesRegex(frappe.ValidationError, "does not lead to a calendar"):
            self.follow(address="https://refused.example.org/a.ics")
        self.assertEqual(self.rows().keys(), before)

    def test_its_name_its_colour_and_its_removal_go_through_the_calls_of_any_calendar(self):
        calendar = self.follow()
        with _as(OWNER):
            edit_calendar("external", calendar, name="  Famille ", color="#8C3F3F")
            self.assertEqual(
                self.app.asked, [("change", OWNER, next(iter(self.app.kept)), "Famille", "#8C3F3F")]
            )
            with self.assertRaises(frappe.ValidationError):
                edit_calendar("external", calendar, name="   ")
            edit_calendar("external", calendar, visible=False)
            self.assertEqual(len(self.app.asked), 1, "the switch is the person's, the app is not told")
        self.assertEqual(self.rows()[calendar]["visible"], 0)
        with _as(OWNER):
            delete_calendar("external", calendar)
        self.assertNotIn(calendar, self.rows())
        self.assertFalse(frappe.db.exists("External Calendar", calendar))

    def test_read_again_answers_its_new_state(self):
        calendar = self.follow()
        with _as(OWNER):
            state = outside.read_again(calendar)
        expected = {
            "service": "Google",
            "read_at": "2026-10-05T08:00:00Z",
            "trouble": "The calendar address could not be found.",
        }
        self.assertEqual(state, expected)
        self.assertEqual(self.rows()[calendar]["outside"], expected)

    def test_somebody_else_s_calendar_does_not_exist_and_a_portal_user_has_none(self):
        calendar = self.follow()
        asks = (
            lambda: edit_calendar("external", calendar, name="À moi"),
            lambda: delete_calendar("external", calendar),
            lambda: outside.read_again(calendar),
        )
        for user, refusal in ((STRANGER, frappe.DoesNotExistError), (PORTAL, frappe.PermissionError)):
            for ask in asks:
                with self.subTest(user=user), _as(user), self.assertRaises(refusal):
                    ask()
        for user in (PORTAL, "Guest"):
            with self.subTest(user=user), _as(user):
                with self.assertRaises(frappe.PermissionError):
                    outside.follow_calendar(self.account(OWNER), "Google", ADDRESS)
                with self.assertRaises(frappe.PermissionError):
                    outside.get_services()
        with _as(STRANGER), self.assertRaises(frappe.ValidationError):  # the account is not theirs
            outside.follow_calendar(self.account(OWNER), "Google", ADDRESS)
        self.assertEqual((len(self.app.kept), self.app.asked), (1, []))

    def test_a_calendar_of_the_company_is_nobody_s_to_name_or_remove(self):
        holidays = external_store.upsert_calendar(SOURCE, "holidays", "Jours fériés", site_wide=True)
        row = self.rows()[holidays]
        self.assertEqual((row.get("outside"), row["may_delete"]), (None, 0))
        with _as(OWNER), self.assertRaises(frappe.DoesNotExistError):
            delete_calendar("external", holidays)

    def test_the_address_never_comes_back(self):
        self.follow()
        self.assertNotIn("secret-token", json.dumps(self.rows(), default=str))

    def test_without_an_app_that_reads_them_nothing_is_offered(self):
        with _as(OWNER):
            self.assertEqual(outside.get_services(), ["Google", "Other"])
        with mock.patch.object(outside, "_provider", return_value=None), _as(OWNER):
            self.assertEqual(outside.get_services(), [])
            with self.assertRaises(frappe.PermissionError):
                outside.follow_calendar(self.account(OWNER), "Google", ADDRESS)
            with self.assertRaises(frappe.DoesNotExistError):
                edit_calendar("external", "x", name="y")
            get_calendars_with_shared(self.account(OWNER))

    def test_the_app_is_the_one_the_hook_names(self):
        mock.patch.stopall()
        app = SimpleNamespace(SERVICES=("Google",))
        with (
            mock.patch.object(
                frappe,
                "get_hooks",
                side_effect=lambda hook, *a, **k: ["an.app"] if hook == outside.HOOK else [],
            ),
            mock.patch.object(frappe, "get_module", return_value=app),
        ):
            self.assertIs(outside._provider(), app)
