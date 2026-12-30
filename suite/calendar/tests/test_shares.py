# //// Neoffice — added file (no upstream equivalent): a calendar kept in Neoffice, shared with a colleague
# //// (suite/calendar/shares.py, 24.12.2026). Everything goes through the endpoints the calendar's screens call, each as
# //// the person who would: the owner, one who may read, one who may modify, one who was not invited, a portal user.
# //// None of them is a System Manager, who may open any account.
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

import frappe
from frappe.tests import IntegrationTestCase

OWNER = "essais+calendar-owner@neoemail.ch"
READER = "essais+calendar-reader@neoemail.ch"
WRITER = "essais+calendar-writer@neoemail.ch"
STRANGER = "essais+calendar-stranger@neoemail.ch"
PORTAL = "essais+calendar-portal@neoemail.ch"
GONE = "essais+calendar-gone@neoemail.ch"
NAMES = {
    OWNER: "Marie",
    READER: "Paul",
    WRITER: "Luc",
    STRANGER: "Anne",
    PORTAL: "Client",
    GONE: "Parti",
}
ZURICH = "Europe/Zurich"
READ = {"may_read_free_busy": 1, "may_read_items": 1}
WRITE = {**READ, "may_write_all": 1}


def _user(email: str) -> None:
    kind = "Website User" if email == PORTAL else "System User"
    if not frappe.db.exists("User", email):
        with mock.patch("suite.mail.events._should_provision_mail", return_value=False):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": NAMES[email],
                    "last_name": "Exemple",
                    "send_welcome_email": 0,
                    "user_type": kind,
                }
            ).insert(ignore_permissions=True)
    frappe.db.set_value("User", email, {"user_type": kind, "time_zone": ZURICH, "enabled": 1})
    frappe.clear_cache(user=email)


@contextmanager
def _as(user: str):
    """A request of that person's: Suite keeps what it read for the length of one, so it starts empty."""

    def forget():
        if (memo := getattr(frappe.local, "request_cache", None)) is not None:
            memo.clear()

    previous = frappe.session.user
    forget()
    frappe.set_user(user)
    try:
        yield
    finally:
        frappe.set_user(previous)
        forget()


def _events(account: str, start="2026-10-01T00:00:00Z", end="2026-11-30T00:00:00Z") -> list[dict]:
    from suite.calendar.api import get_calendar_events_with_shared

    return get_calendar_events_with_shared(account, start, end, ZURICH)


def _add(account: str, calendar: str | None, title: str, start: str = "2026-10-12T09:00:00", **more) -> str:
    from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

    return add_calendar_event(
        account,
        title=title,
        start=start,
        duration="PT1H",
        time_zone=ZURICH,
        calendar_ids=[calendar] if calendar else None,
        **more,
    )


class TestSharedCalendars(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for doctype in (
            "local_calendar_account",
            "local_calendar",
            "local_calendar_event",
            "local_calendar_share",
        ):
            frappe.reload_doc("calendar", "doctype", doctype)
        for email in NAMES:
            _user(email)

    def setUp(self):
        from suite.calendar.api import create_calendar, get_calendars
        from suite.calendar.local import get_local_account

        _user(GONE)  # a test may have sent them away
        self.accounts = {}
        for email in (OWNER, READER, WRITER, STRANGER):
            with _as(email):
                self.accounts[email] = get_local_account(email)
        self.account = self.accounts[OWNER]
        with _as(OWNER):
            self.own = next(row["id"] for row in get_calendars(self.account) if row["default"])
            self.direction = create_calendar(self.account, "Direction").split("|")[1]
            self.meeting = _add(self.account, self.direction, "Séance de direction")
            self.dentist = _add(self.account, self.own, "Dentiste", "2026-10-13T09:00:00")

    def tearDown(self):
        frappe.set_user("Administrator")
        for account in self.accounts.values():
            for name in frappe.get_all("Local Calendar", {"account": account}, pluck="name"):
                frappe.db.delete("Local Calendar Share", {"calendar": name})
            frappe.db.delete("Local Calendar Event", {"account": account})
            frappe.db.delete("Local Calendar", {"account": account})

    # helpers

    def share(self, levels: dict[str, dict], calendar: str | None = None) -> None:
        from suite.calendar.doctype.calendar.calendar import share_calendar

        with _as(OWNER):
            share_calendar(
                self.account,
                calendar or self.direction,
                [{"principal_id": user, **rights} for user, rights in levels.items()],
            )

    def list_of(self, user: str) -> dict[str, dict]:
        from suite.calendar.api import get_calendars_with_shared

        with _as(user):
            return {row["name"]: row for row in get_calendars_with_shared(self.accounts[user])}

    def titles_of(self, user: str) -> list[str]:
        with _as(user):
            return [event["title"] for event in _events(self.accounts[user])]

    def stored(self, id: str) -> dict:
        return json.loads(frappe.db.get_value("Local Calendar Event", id, "data") or "{}")

    # what the person invited sees

    def test_a_shared_calendar_is_in_the_colleagues_list_with_its_owners_name(self):
        self.share({READER: READ})
        rows = self.list_of(READER)
        row = rows.pop(f"{self.account}|{self.direction}")
        self.assertEqual((row["_name"], row["owner_name"]), ("Direction", "Marie Exemple"))
        self.assertEqual((row["visible"], row["default"]), (1, 0))
        self.assertEqual((row["may_write_all"], row["may_delete"], row["may_admin"]), (0, 0, 0))
        self.assertEqual(row["share_with"], [])  # who else has it is the owner's to know
        self.assertEqual({each["account"] for each in rows.values()}, {self.accounts[READER]})

    def test_one_who_may_modify_is_told_so(self):
        self.share({WRITER: WRITE})
        row = self.list_of(WRITER)[f"{self.account}|{self.direction}"]
        self.assertEqual((row["may_write_all"], row["may_delete"], row["may_admin"]), (1, 0, 0))

    def test_it_wears_the_same_colour_for_both(self):
        self.share({READER: READ})
        name = f"{self.account}|{self.direction}"
        colours = ("palette", "color_light", "color_dark")
        theirs, mine = self.list_of(READER)[name], self.list_of(OWNER)[name]
        self.assertEqual([theirs[key] for key in colours], [mine[key] for key in colours])

    def test_a_reader_sees_the_shared_calendar_and_nothing_else_of_the_owners(self):
        from suite.calendar.api import get_calendars, search_calendar_events_with_shared
        from suite.calendar.doctype.calendar.calendar import fetch_calendars, get_calendar
        from suite.calendar.doctype.calendar_event.calendar_event import get_calendar_events

        self.share({READER: READ})
        self.assertEqual(self.titles_of(READER), ["Séance de direction"])
        with _as(READER):
            own = self.accounts[READER]
            found = search_calendar_events_with_shared(own, "direction", time_zone=ZURICH)
            self.assertEqual([event["title"] for event in found], ["Séance de direction"])
            self.assertEqual(search_calendar_events_with_shared(own, "dentiste", time_zone=ZURICH), [])
            # The same with the owner's account named outright, as anybody can in a request.
            self.assertEqual([event["title"] for event in _events(self.account)], ["Séance de direction"])
            self.assertEqual([row["id"] for row in get_calendars(self.account)], [self.direction])
            self.assertEqual([row["id"] for row in fetch_calendars(self.account)], [self.direction])
            self.assertEqual(get_calendar_events(self.account, [self.dentist]), [])
            hidden = {"calendar": f"{self.account}|{self.own}"}
            self.assertEqual(
                search_calendar_events_with_shared(own, "dentiste", time_zone=ZURICH, filters=hidden), []
            )
            self.assertRaises(frappe.ValidationError, get_calendar, self.account, self.own)

    def test_the_whole_account_asked_at_once_names_no_hidden_event(self):
        from suite.calendar import jmap_events
        from suite.mail.jmap import get_account_client

        self.share({READER: READ})
        with _as(READER):
            client = get_account_client(self.account)
            self.assertEqual([event["id"] for event in jmap_events.get_events(client)], [self.meeting])
            with client.batch() as b:
                handle = b.calendars.calendar_event.get()
            self.assertEqual(handle.result.not_found, [])

    # what a reader cannot do

    def test_a_reader_changes_nothing(self):
        from suite.calendar.api import create_calendar, delete_calendar, edit_calendar
        from suite.calendar.doctype.calendar.calendar import share_calendar, update_calendar
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            update_calendar_event,
        )

        self.share({READER: READ})
        before = self.stored(self.meeting)
        kept = frappe.db.get_value("Local Calendar", self.direction, "data")
        changed = {"start": "2026-10-12T11:00:00", "duration": "PT1H", "time_zone": ZURICH}
        refused = {
            "adds": lambda: _add(self.account, self.direction, "Intrus"),
            "changes": lambda: update_calendar_event(
                self.account, self.meeting, title="Changé", calendar_ids=[self.direction], **changed
            ),
            "deletes": lambda: delete_calendar_events(self.account, [self.meeting]),
            "renames": lambda: edit_calendar(self.account, self.direction, name="À moi"),
            "recolours": lambda: edit_calendar(self.account, self.direction, color="#123456"),
            "makes it the default": lambda: edit_calendar(self.account, self.direction, default=True),
            "rewrites": lambda: update_calendar(self.account, self.direction, "À moi"),
            "removes": lambda: delete_calendar(self.account, self.direction),
            "shares": lambda: share_calendar(
                self.account, self.direction, [{"principal_id": STRANGER, **READ}]
            ),
            "makes one there": lambda: create_calendar(self.account, "Chez toi", "#123456"),
        }
        for what, act in refused.items():
            with self.subTest(what), _as(READER):
                self.assertRaises(frappe.ValidationError, act)
        self.assertEqual(self.stored(self.meeting), before)
        self.assertEqual(frappe.db.get_value("Local Calendar", self.direction, "data"), kept)
        self.assertEqual(frappe.db.count("Local Calendar", {"account": self.account}), 2)
        self.assertEqual(frappe.db.count("Local Calendar Event", {"account": self.account}), 2)

    # what one who may modify can do, and cannot

    def test_one_who_may_modify_writes_there_and_the_owner_sees_it(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            update_calendar_event,
        )

        self.share({WRITER: WRITE})
        with _as(WRITER):
            added = _add(self.account, self.direction, "Budget", "2026-10-14T09:00:00")
        with _as(OWNER):
            event = next(event for event in _events(self.account) if event["id"] == added)
        self.assertEqual((event["title"], event["organizer"]), ("Budget", WRITER))

        with _as(WRITER):
            update_calendar_event(
                self.account,
                added,
                title="Budget 2027",
                start="2026-10-15T10:00:00",
                duration="PT2H",
                time_zone=ZURICH,
                calendar_ids=[self.direction],
            )
        self.assertIn("Budget 2027", self.titles_of(OWNER))
        # What a colleague wrote in it is the owner's to change too: one event, and nobody's copy (guest_copy.invited).
        with _as(OWNER):
            update_calendar_event(
                self.account,
                added,
                title="Budget 2028",
                start="2026-10-15T14:00:00",
                duration="PT1H",
                time_zone=ZURICH,
                calendar_ids=[self.direction],
            )
        self.assertIn("Budget 2028", self.titles_of(OWNER))
        with _as(WRITER):
            delete_calendar_events(self.account, [added])
        self.assertNotIn("Budget 2028", self.titles_of(OWNER))

    def test_one_who_may_modify_writes_nowhere_else_in_the_account(self):
        from suite.calendar.api import delete_calendar, edit_calendar
        from suite.calendar.doctype.calendar.calendar import share_calendar
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            update_calendar_event,
        )

        self.share({WRITER: WRITE})
        changed = {"start": "2026-10-13T11:00:00", "duration": "PT1H", "time_zone": ZURICH}
        refused = {
            "adds in the owner's other calendar": lambda: _add(self.account, self.own, "Intrus"),
            "adds without saying where": lambda: _add(self.account, None, "Intrus"),
            "changes an event they cannot see": lambda: update_calendar_event(
                self.account, self.dentist, title="Changé", calendar_ids=[self.direction], **changed
            ),
            "deletes one they cannot see": lambda: delete_calendar_events(self.account, [self.dentist]),
            "moves one to the owner's other calendar": lambda: update_calendar_event(
                self.account, self.meeting, title="Déplacé", calendar_ids=[self.own], **changed
            ),
            "renames": lambda: edit_calendar(self.account, self.direction, name="À moi"),
            "makes it the default": lambda: edit_calendar(self.account, self.direction, default=True),
            "removes": lambda: delete_calendar(self.account, self.direction),
            "shares": lambda: share_calendar(
                self.account, self.direction, [{"principal_id": STRANGER, **READ}]
            ),
        }
        for what, act in refused.items():
            with self.subTest(what), _as(WRITER):
                # No calendar named, and none of theirs is a default one: the mail module's own words for it.
                self.assertRaises((frappe.ValidationError, ValueError), act)
        self.assertEqual(sorted(self.titles_of(OWNER)), ["Dentiste", "Séance de direction"])
        self.assertFalse(frappe.db.exists("Local Calendar Share", {"user": STRANGER}))

    def test_an_event_that_is_also_in_a_calendar_kept_back_is_read_and_not_changed(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            add_calendar_event,
            delete_calendar_events,
        )

        with _as(OWNER):
            both = add_calendar_event(
                self.account,
                title="Dans les deux",
                start="2026-10-16T09:00:00",
                duration="PT1H",
                time_zone=ZURICH,
                calendar_ids=[self.own, self.direction],
            )
        self.share({WRITER: WRITE})
        with _as(WRITER):
            event = next(event for event in _events(self.accounts[WRITER]) if event["id"] == both)
            self.assertEqual([row["calendar_id"] for row in event["calendars"]], [self.direction])
            self.assertRaises(frappe.ValidationError, delete_calendar_events, self.account, [both])
        self.assertTrue(frappe.db.exists("Local Calendar Event", both))

    def test_one_occurrence_of_a_series_can_be_changed_and_taken_out(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_event_instance,
            update_calendar_event_instance,
        )

        weekly = {"frequency": "weekly", "interval": 1, "count": 4}
        with _as(OWNER):
            series = _add(
                self.account, self.direction, "Hebdo", "2026-10-05T08:00:00", recurrence_rule=weekly
            )
        self.share({READER: READ, WRITER: WRITE})
        with _as(WRITER):
            update_calendar_event_instance(
                self.account, series, "2026-10-12T08:00:00", {"title": "Hebdo, salle 2"}
            )
            delete_calendar_event_instance(self.account, series, "2026-10-19T08:00:00")
        with _as(READER):
            self.assertRaises(
                frappe.ValidationError,
                update_calendar_event_instance,
                self.account,
                series,
                "2026-10-26T08:00:00",
                {"title": "Non"},
            )
        hebdo = sorted(title for title in self.titles_of(OWNER) if title.startswith("Hebdo"))
        self.assertEqual(hebdo, ["Hebdo", "Hebdo", "Hebdo, salle 2"])

    def test_a_date_moved_alone_to_a_calendar_kept_back_is_gone_for_the_others(self):
        from suite.calendar.doctype.calendar_event.calendar_event import update_calendar_event_instance

        weekly = {"frequency": "weekly", "interval": 1, "count": 3}
        with _as(OWNER):
            moved = _add(
                self.account, self.direction, "Colloque", "2026-10-08T08:00:00", recurrence_rule=weekly
            )
            update_calendar_event_instance(
                self.account,
                moved,
                "2026-10-15T08:00:00",
                {"title": "Chez le notaire", "calendar_ids": [self.own]},
            )
            series = _add(
                self.account, self.direction, "Hebdo", "2026-10-09T08:00:00", recurrence_rule=weekly
            )
        before = self.stored(series)
        self.share({READER: READ, WRITER: WRITE})
        for user in (READER, WRITER):
            titles = self.titles_of(user)
            self.assertEqual(titles.count("Colloque"), 2, user)
            self.assertNotIn("Chez le notaire", titles, user)
        self.assertIn("Chez le notaire", self.titles_of(OWNER))
        # Nor does one who may modify put a date where they are given nothing.
        with _as(WRITER):
            for calendars in ([self.own], [self.own, self.direction], []):
                self.assertRaises(
                    frappe.ValidationError,
                    update_calendar_event_instance,
                    self.account,
                    series,
                    "2026-10-16T08:00:00",
                    {"calendar_ids": calendars},
                )
        self.assertEqual(self.stored(series), before)

    # what is private

    def test_a_private_event_is_busy_time_and_nothing_more_for_the_others(self):
        from suite.calendar.api import search_calendar_events_with_shared
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            get_calendar_events,
            update_calendar_event,
        )

        with _as(OWNER):
            private = _add(
                self.account,
                self.direction,
                "Entretien confidentiel",
                "2026-10-20T14:00:00",
                privacy="Private",
                description="Le détail",
                locations=[{"name": "Bureau de Marie"}],
                links=[{"href": "https://meet.example.com/abc", "content_type": "text/html"}],
                participants=[{"email": "guest@example.com", "name": "Invité", "roles": {"attendee": True}}],
                alerts=[{"action": "Display", "type": "OffsetTrigger", "offset": "-PT10M"}],
            )
        before = self.stored(private)
        self.share({READER: READ, WRITER: WRITE})
        for user in (READER, WRITER):
            with self.subTest(user), _as(user):
                [event] = get_calendar_events(self.account, [private])
                self.assertEqual(event["title"], "Busy")
                self.assertEqual((event["start"], event["duration"]), ("2026-10-20T14:00:00", "PT1H"))
                self.assertEqual(event["privacy"], "Private")
                for key in ("description", "locations", "links", "participants", "alerts", "organizer"):
                    self.assertFalse(event[key], key)
                own = self.accounts[user]
                self.assertEqual(search_calendar_events_with_shared(own, "confidentiel"), [])
                self.assertNotIn("confidentiel", json.dumps(_events(own), default=str).lower())
                self.assertRaises(frappe.ValidationError, delete_calendar_events, self.account, [private])
                self.assertRaises(
                    frappe.ValidationError,
                    update_calendar_event,
                    self.account,
                    private,
                    title="Lisible",
                    start="2026-10-20T14:00:00",
                    duration="PT1H",
                    time_zone=ZURICH,
                    privacy="Public",
                    calendar_ids=[self.direction],
                )
        self.assertEqual(self.stored(private), before)
        self.assertIn("Entretien confidentiel", self.titles_of(OWNER))

    def test_an_occurrence_made_private_alone_is_busy_time_too(self):
        from suite.calendar import jmap_events
        from suite.calendar.doctype.calendar_event.calendar_event import (
            update_calendar_event,
            update_calendar_event_instance,
        )
        from suite.mail.jmap import get_account_client

        weekly = {"frequency": "weekly", "interval": 1, "count": 3}
        with _as(OWNER):
            series = _add(
                self.account, self.direction, "Point", "2026-10-06T08:00:00", recurrence_rule=weekly
            )
            update_calendar_event_instance(
                self.account,
                series,
                "2026-10-13T08:00:00",
                {"title": "Licenciement", "description": "Le détail", "privacy": "private"},
            )
        before = self.stored(series)
        self.share({WRITER: WRITE})
        with _as(WRITER):
            titles = sorted(
                event["title"] for event in _events(self.accounts[WRITER]) if event["uid"] == before["uid"]
            )
            self.assertEqual(titles, ["Busy", "Point", "Point"])
            # The series itself carries its changed dates: they say no more.
            raw = json.dumps(jmap_events.get_events(get_account_client(self.account), [series]))
            self.assertNotIn("Licenciement", raw)
            self.assertNotIn("Le détail", raw)
            # Rewriting the series would write over what the writer was not shown.
            self.assertRaises(
                frappe.ValidationError,
                update_calendar_event,
                self.account,
                series,
                title="Point",
                start="2026-10-06T09:00:00",
                duration="PT1H",
                time_zone=ZURICH,
                recurrence_rule=weekly,
                calendar_ids=[self.direction],
            )
        self.assertEqual(self.stored(series), before)

    def test_a_private_series_stays_private_on_the_dates_changed_alone(self):
        from suite.calendar.doctype.calendar_event.calendar_event import update_calendar_event_instance

        weekly = {"frequency": "weekly", "interval": 1, "count": 3}
        with _as(OWNER):
            series = _add(
                self.account,
                self.direction,
                "Médecin",
                "2026-10-07T08:00:00",
                recurrence_rule=weekly,
                privacy="Private",
            )
            update_calendar_event_instance(
                self.account,
                series,
                "2026-10-14T08:00:00",
                {"title": "Médecin, contrôle", "privacy": "public"},
            )
        self.share({READER: READ})
        with _as(READER):
            said = json.dumps(_events(self.accounts[READER]), default=str)
        self.assertNotIn("Médecin", said)
        self.assertEqual(said.count('"title": "Busy"'), 3)

    def test_a_secret_event_is_not_there_at_all_for_the_others(self):
        from suite.calendar import jmap_events
        from suite.mail.jmap import get_account_client

        with _as(OWNER):
            secret = _add(self.account, self.direction, "Secret", "2026-10-21T14:00:00")
            with get_account_client(self.account).batch() as b:
                b.calendars.calendar_event.set(update={secret: {"privacy": "secret"}})
        self.share({READER: READ})
        self.assertEqual(self.titles_of(READER), ["Séance de direction"])
        with _as(READER):
            self.assertEqual(jmap_events.get_events(get_account_client(self.account), [secret]), [])
        self.assertIn("Secret", self.titles_of(OWNER))

    def test_what_somebody_began_and_did_not_save_is_theirs_alone(self):
        from suite.calendar.api import search_calendar_events_with_shared
        from suite.calendar.doctype.calendar_event.calendar_event import update_calendar_event

        self.share({READER: READ, WRITER: WRITE})
        with _as(OWNER):
            begun = _add(self.account, self.direction, "Licenciement", draft=True)
        with _as(WRITER):
            theirs = _add(self.account, self.direction, "Cadeau de Marie", draft=True)

        def found(user: str, title: str) -> list[str]:
            with _as(user):
                rows = search_calendar_events_with_shared(self.accounts[user], title, time_zone=ZURICH)
            return [row["title"] for row in rows]

        for title, author in (("Licenciement", OWNER), ("Cadeau de Marie", WRITER)):
            for user in (OWNER, WRITER, READER):
                with self.subTest(title=title, user=user):
                    self.assertEqual(title in self.titles_of(user), user == author)
                    self.assertEqual(found(user, title), [title] if user == author else [])
        saved = {
            "calendar_ids": [self.direction],
            "title": "Entretien",
            "start": "2026-10-12T09:00:00",
            "duration": "PT1H",
            "time_zone": ZURICH,
        }
        for user, id in ((WRITER, begun), (OWNER, theirs)):
            with self.subTest(changes=user), _as(user), self.assertRaises(frappe.ValidationError):
                update_calendar_event(self.account, id, **saved)
        self.assertEqual(self.stored(begun)["title"], "Licenciement")

        with _as(OWNER):
            update_calendar_event(self.account, begun, **saved, draft=False)
        for user in (OWNER, READER, WRITER):
            with self.subTest(saved=user):
                self.assertIn("Entretien", self.titles_of(user))

    def test_one_who_may_modify_makes_nothing_private_in_somebody_elses_calendar(self):
        from suite.calendar.doctype.calendar_event.calendar_event import update_calendar_event_instance

        self.share({WRITER: WRITE})
        with _as(OWNER):
            weekly = {"frequency": "weekly", "interval": 1, "count": 3}
            series = _add(
                self.account, self.direction, "Point", "2026-10-06T08:00:00", recurrence_rule=weekly
            )
        with _as(WRITER):
            self.assertRaises(
                frappe.ValidationError, _add, self.account, self.direction, "À moi", privacy="Private"
            )
            self.assertRaises(
                frappe.ValidationError,
                update_calendar_event_instance,
                self.account,
                series,
                "2026-10-13T08:00:00",
                {"privacy": "private"},
            )

    # who has it

    def test_the_owner_reads_who_has_it_by_name(self):
        from suite.calendar.doctype.calendar.calendar import get_calendar

        self.share({READER: READ, WRITER: WRITE})
        row = self.list_of(OWNER)[f"{self.account}|{self.direction}"]
        said = {each["principal_id"]: (each["_name"], each["may_write_all"]) for each in row["share_with"]}
        self.assertEqual(said, {READER: ("Paul Exemple", 0), WRITER: ("Luc Exemple", 1)})
        with _as(OWNER):
            detail = get_calendar(self.account, self.direction)
        self.assertEqual({each["principal_id"] for each in detail["share_with"]}, {READER, WRITER})
        self.assertEqual(self.list_of(OWNER)[f"{self.account}|{self.own}"]["share_with"], [])

    def test_a_level_is_changed_in_place_and_the_others_stay(self):
        self.share({READER: READ, WRITER: WRITE})
        self.share({READER: WRITE, WRITER: WRITE})
        levels = dict(
            frappe.get_all(
                "Local Calendar Share", {"calendar": self.direction}, ["user", "level"], as_list=True
            )
        )
        self.assertEqual(levels, {READER: "Write", WRITER: "Write"})

    def test_a_calendar_no_longer_shared_is_closed_at_the_next_call(self):
        self.share({READER: READ})
        self.assertEqual(self.titles_of(READER), ["Séance de direction"])
        self.share({})
        self.assertEqual(self.titles_of(READER), [])
        self.assertNotIn(f"{self.account}|{self.direction}", self.list_of(READER))
        with _as(READER):
            self.assertRaises(frappe.ValidationError, _events, self.account)

    def test_who_was_writing_when_it_was_taken_back_is_told_so(self):
        # the page said « notFound », a word of the protocol, or the name of the owner's account
        from suite.calendar.api import create_calendar
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            update_calendar_event,
        )

        with _as(OWNER):
            other = create_calendar(self.account, "Équipe").split("|")[1]
        changed = {"start": "2026-10-12T11:00:00", "duration": "PT1H", "time_zone": ZURICH}
        acts = {
            "adds": lambda: _add(self.account, self.direction, "Budget"),
            "changes": lambda: update_calendar_event(
                self.account, self.meeting, title="Changé", calendar_ids=[self.direction], **changed
            ),
            "deletes": lambda: delete_calendar_events(self.account, [self.meeting]),
        }
        for still, levels in {"another one stays shared": {WRITER: WRITE}, "nothing is": {}}.items():
            self.share({WRITER: WRITE})
            self.share(levels, other)
            self.share({})
            for what, act in acts.items():
                with self.subTest(what, still=still), _as(WRITER):
                    with self.assertRaisesRegex(
                        frappe.ValidationError, r"^This \w+ is no longer shared with you\.$"
                    ):
                        act()
        self.assertEqual(self.stored(self.meeting)["title"], "Séance de direction")

    def test_an_event_deleted_while_its_owner_has_it_open_is_said_so(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            update_calendar_event,
        )

        with _as(OWNER):
            delete_calendar_events(self.account, [self.dentist])
            acts = {
                "changes": lambda: update_calendar_event(
                    self.account,
                    self.dentist,
                    title="Dentiste, contrôle",
                    start="2026-10-13T10:00:00",
                    duration="PT1H",
                    time_zone=ZURICH,
                    calendar_ids=[self.own],
                ),
                "deletes again": lambda: delete_calendar_events(self.account, [self.dentist]),
            }
            for what, act in acts.items():
                with self.subTest(what):
                    with self.assertRaisesRegex(frappe.ValidationError, r"^This event no longer exists\.$"):
                        act()

    def test_somebody_who_was_not_invited_is_refused_everywhere(self):
        from suite.calendar.api import edit_calendar, get_calendars, search_calendar_events_with_shared
        from suite.calendar.doctype.calendar.calendar import (
            fetch_calendars,
            get_calendar,
            get_shareable_principals,
            set_calendar_visibility,
            share_calendar,
        )
        from suite.calendar.doctype.calendar_event.calendar_event import (
            delete_calendar_events,
            get_calendar_events,
        )
        from suite.meet.api.schedule import create_meet_link

        self.share({READER: READ})
        here = {"calendar": f"{self.account}|{self.direction}"}
        own = self.accounts[STRANGER]
        refused = {
            "the list": lambda: get_calendars(self.account),
            "the list, page by page": lambda: fetch_calendars(self.account),
            "one calendar": lambda: get_calendar(self.account, self.direction),
            "the events": lambda: _events(self.account),
            "one event": lambda: get_calendar_events(self.account, [self.meeting]),
            "the search": lambda: search_calendar_events_with_shared(own, "direction", filters=here),
            "an event added": lambda: _add(self.account, self.direction, "Intrus"),
            "an event deleted": lambda: delete_calendar_events(self.account, [self.meeting]),
            "sharing with oneself": lambda: share_calendar(
                self.account, self.direction, [{"principal_id": STRANGER, **WRITE}]
            ),
            "the switch": lambda: set_calendar_visibility(self.account, self.direction, 0),
            "the switch, the other door": lambda: edit_calendar(self.account, self.direction, visible=False),
            "a room": lambda: create_meet_link(self.account),
        }
        for what, act in refused.items():
            with self.subTest(what), _as(STRANGER):
                self.assertRaises(frappe.ValidationError, act)
        self.assertEqual(self.titles_of(STRANGER), [])
        self.assertNotIn(self.account, {row["account"] for row in self.list_of(STRANGER).values()})
        with _as(STRANGER):
            self.assertEqual(get_shareable_principals(self.account), [])

    # whom it can be given to

    def test_the_colleagues_offered_are_the_sites_other_desk_users(self):
        from suite.calendar.doctype.calendar.calendar import get_shareable_principals

        with _as(OWNER):
            offered = {person["id"]: person["name"] for person in get_shareable_principals(self.account)}
        self.assertEqual(offered[READER], "Paul Exemple")
        self.assertTrue({OWNER, PORTAL, "Administrator", "Guest"}.isdisjoint(offered))

    def test_it_is_given_to_nobody_but_a_colleague(self):
        frappe.db.set_value("User", GONE, "enabled", 0)
        for user in (PORTAL, OWNER, GONE, "Administrator", "Guest", "nobody@neoemail.ch"):
            with self.subTest(user):
                self.assertRaises(frappe.ValidationError, self.share, {user: READ})
        self.assertFalse(frappe.db.count("Local Calendar Share", {"calendar": self.direction}))

    def test_one_who_left_does_not_keep_the_list_from_being_changed(self):
        self.share({GONE: READ})
        frappe.db.set_value("User", GONE, "enabled", 0)
        self.share({GONE: READ, READER: READ})
        self.assertEqual(self.titles_of(READER), ["Séance de direction"])

    def test_a_colleague_who_becomes_a_portal_user_sees_it_no_more(self):
        self.share({READER: READ})
        frappe.db.set_value("User", READER, "user_type", "Website User")
        try:
            frappe.clear_cache(user=READER)
            with _as(READER):
                self.assertRaises(frappe.ValidationError, _events, self.account)
        finally:
            _user(READER)

    # the rest of the page

    def test_each_hides_it_for_themselves_alone(self):
        from suite.calendar.api import edit_calendar

        self.share({READER: READ, WRITER: WRITE})
        name = f"{self.account}|{self.direction}"
        for user in (READER, WRITER):
            with _as(user):
                edit_calendar(self.account, self.direction, visible=False)
            self.assertEqual(self.list_of(user)[name]["visible"], 0)
        self.assertEqual(self.list_of(OWNER)[name]["visible"], 1)

    def test_reading_the_owners_account_leaves_its_reminders_alone(self):
        from suite.calendar.api import get_calendars
        from suite.calendar.doctype.calendar import calendar

        self.share({WRITER: WRITE})
        calendar.forget_default_alerts_seeded(self.account)
        kept = frappe.db.get_value("Local Calendar", self.direction, "data")
        with _as(WRITER), mock.patch.object(calendar, "log_mail_error") as logged:
            get_calendars(self.account)
        logged.assert_not_called()
        self.assertFalse(frappe.cache.get_value(calendar._default_alerts_back_off_key(self.account)))
        self.assertEqual(frappe.db.get_value("Local Calendar", self.direction, "data"), kept)

    def test_a_reminder_rings_for_the_owner_alone(self):
        from suite.calendar import local

        # Ten minutes before it, ten seconds ago.
        start = datetime.now(ZoneInfo(ZURICH)) + timedelta(minutes=9, seconds=50)
        self.share({WRITER: WRITE})
        with _as(WRITER):
            _add(
                self.account,
                self.direction,
                "Bientôt",
                start.strftime("%Y-%m-%dT%H:%M:%S"),
                alerts=[
                    {"action": "Display", "type": "OffsetTrigger", "offset": "-PT10M", "relative_to": "Start"}
                ],
            )
        rung = []
        sender = "suite.calendar.doctype.calendar_event.calendar_event.send_event_alert_notification"
        with (
            _as("Administrator"),
            mock.patch(sender, side_effect=lambda user, alert: rung.append((user, alert))),
        ):
            frappe.cache.delete_value(local.ALERT_MARK)
            local.deliver_due_alerts()
        self.assertEqual([user for user, alert in rung if alert["accountId"] == self.account], [OWNER])

    def test_what_was_begun_and_not_saved_does_not_ring(self):
        from suite.calendar.local import may_ring

        with _as(OWNER):
            alerts = [
                {"action": "Display", "type": "OffsetTrigger", "offset": "-PT10M", "relative_to": "Start"}
            ]
            begun = _add(self.account, self.direction, "Pas fini", draft=True, alerts=alerts)
            saved = _add(self.account, self.direction, "Fini", alerts=alerts)
        self.assertEqual([may_ring(self.stored(id)) for id in (begun, saved)], [False, True])

    def test_the_private_address_of_a_reader_carries_their_own_calendars_only(self):
        from suite.calendar.feed import build_ics

        self.share({READER: READ})
        with _as(READER):
            _add(self.accounts[READER], None, "Chez Paul", frappe.utils.nowdate() + "T09:00:00")
        with _as(OWNER):
            _add(self.account, self.direction, "Chez Marie", frappe.utils.nowdate() + "T10:00:00")
        said = build_ics(READER).decode()
        self.assertIn("Chez Paul", said)
        self.assertNotIn("Chez Marie", said)

    def test_a_meeting_room_goes_with_an_event_one_may_add(self):
        from suite.meet.api.schedule import create_scheduled_meeting

        self.share({READER: READ, WRITER: WRITE})
        said = {
            "title": "Visio",
            "start": "2026-10-22T09:00:00",
            "duration": "PT1H",
            "time_zone": ZURICH,
            "calendar_ids": [self.direction],
        }
        with _as(WRITER):
            made = create_scheduled_meeting(self.account, **said)
        with _as(OWNER):
            event = next(event for event in _events(self.account) if event["id"] == made["event_id"])
        self.assertEqual(event["links"][0]["href"], made["meeting_url"])
        with _as(READER):
            self.assertRaises(frappe.ValidationError, create_scheduled_meeting, self.account, **said)

    def test_a_calendar_that_goes_takes_its_shares_with_it(self):
        from suite.calendar.api import delete_calendar

        self.share({READER: READ})
        with _as(OWNER):
            delete_calendar(self.account, self.direction)
        self.assertFalse(frappe.db.count("Local Calendar Share", {"calendar": self.direction}))
        self.assertEqual(self.titles_of(READER), [])

    def test_somebody_whose_account_is_deleted_leaves_no_share_behind(self):
        from suite.composition import users

        self.share({GONE: READ, READER: READ})
        with (
            mock.patch("suite.drive.install.on_user_trash"),
            mock.patch("suite.mail.events.delete_account"),
            mock.patch("suite.mail.events.delete_user_accounts"),
            mock.patch("suite.mail.events.delete_user_settings"),
        ):
            users.on_trash(frappe.get_doc("User", GONE))
        left = frappe.get_all("Local Calendar Share", {"calendar": self.direction}, pluck="user")
        self.assertEqual(left, [READER])


class TestAnAgendaWhoseOwnerLeft(IntegrationTestCase):
    """The account of a person is deleted: their agenda answers to nobody at that address any more, and the colleagues
    keep what they were given (`close_local_account`)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for doctype in (
            "local_calendar_account",
            "local_calendar",
            "local_calendar_event",
            "local_calendar_share",
        ):
            frappe.reload_doc("calendar", "doctype", doctype)
        for email in (GONE, READER, WRITER, STRANGER):
            _user(email)

    def setUp(self):
        from suite.calendar.api import create_calendar
        from suite.calendar.local import get_local_account

        self.addCleanup(frappe.set_user, "Administrator")
        _user(GONE)  # a test before this one sent them away
        with _as(READER):
            self.mine = get_local_account(READER)
        with _as(GONE):
            self.account = get_local_account(GONE)
            self.sites = create_calendar(self.account, "Chantiers").split("|")[1]
        self.addCleanup(self.throw_away, self.account)

    def throw_away(self, account: str) -> None:
        """A kept agenda is still shared with the same colleague: the next test would read its events with its own."""
        for calendar in frappe.get_all("Local Calendar", {"account": account}, pluck="name"):
            frappe.db.delete("Local Calendar Share", {"calendar": calendar})
        frappe.db.delete("Local Calendar Event", {"account": account})
        frappe.db.delete("Local Calendar", {"account": account})
        frappe.db.delete("Local Calendar Account", {"name": account})

    def write(self) -> None:
        with _as(GONE):
            self.visit = _add(self.account, self.sites, "Visite de chantier")
            _add(self.account, None, "Entretien annuel", "2026-10-13T09:00:00")

    def share(self, **levels: dict) -> None:
        from suite.calendar.doctype.calendar.calendar import share_calendar

        people = {"reader": READER, "writer": WRITER}
        with _as(GONE):
            share_calendar(
                self.account,
                self.sites,
                [{"principal_id": people[who], **rights} for who, rights in levels.items()],
            )

    def leave(self, **how) -> None:
        frappe.set_user("Administrator")
        frappe.delete_doc("User", GONE, ignore_permissions=True, **how)
        self.assertFalse(frappe.db.exists("User", GONE))

    def test_somebody_who_opened_their_calendar_can_be_deleted(self):
        self.write()
        self.leave()

    def test_the_next_person_at_the_address_does_not_open_the_agenda_of_the_former(self):
        from suite.calendar.api import get_calendars
        from suite.calendar.local import get_local_account

        self.write()
        self.leave(force=True)
        _user(GONE)
        with _as(GONE):
            account = get_local_account(GONE)
            self.assertNotEqual(account, self.account)
            self.assertEqual(_events(account), [])
            self.assertRaises(frappe.ValidationError, get_calendars, self.account)

    def test_what_they_wrote_is_kept_and_answers_to_no_user(self):
        self.write()
        self.leave(force=True)
        kept = frappe.db.get_value(
            "Local Calendar Account", self.account, ["user", "former_user"], as_dict=True
        )
        self.assertEqual(kept, {"user": None, "former_user": "Parti Exemple"})
        self.assertEqual(frappe.db.count("Local Calendar Event", {"account": self.account}), 2)

    def test_an_agenda_nobody_wrote_in_goes_with_them(self):
        self.leave(force=True)
        self.assertFalse(frappe.db.exists("Local Calendar Account", self.account))
        self.assertFalse(frappe.db.exists("Local Calendar", {"account": self.account}))

    def test_the_colleagues_keep_the_calendar_they_were_given_as_they_were_given_it(self):
        from suite.calendar.api import get_calendars_with_shared
        from suite.calendar.local import get_local_account

        self.write()
        self.share(reader=READ, writer=WRITE)
        self.leave(force=True)
        with _as(READER):
            rows = {row["id"]: row for row in get_calendars_with_shared(self.mine)}
            self.assertEqual(rows[self.sites]["owner_name"], "Parti Exemple")
            self.assertEqual([event["title"] for event in _events(self.mine)], ["Visite de chantier"])
            self.assertRaises(frappe.ValidationError, _add, self.account, self.sites, "Refusé")
        with _as(WRITER):
            _add(self.account, self.sites, "Réception des travaux", "2026-10-14T09:00:00")
            titles = {event["title"] for event in _events(get_local_account(WRITER))}
            self.assertEqual(titles, {"Visite de chantier", "Réception des travaux"})

    def test_it_opens_to_nobody_else(self):
        from suite.calendar.api import get_calendars
        from suite.calendar.local import local_account_user

        self.write()
        self.share(reader=READ)
        self.leave(force=True)
        with _as(STRANGER):
            self.assertRaises(frappe.ValidationError, get_calendars, self.account)
        with _as("Administrator"):
            self.assertIsNone(local_account_user(self.account))
            self.assertIsNone(local_account_user(self.account, ignore_permissions=True))

    def test_its_reminders_ring_for_nobody(self):
        from suite.calendar import local

        self.write()
        self.leave(force=True)
        self.assertIsNone(local._alert_context(self.account)[0])

    def test_the_ones_left_before_are_closed_by_the_patch(self):
        from suite.calendar.patches.close_the_calendars_of_deleted_users import execute

        self.write()
        frappe.db.set_value("Local Calendar Account", self.account, "user", "essais+parti@neoemail.ch")
        execute()
        execute()
        kept = frappe.db.get_value(
            "Local Calendar Account", self.account, ["user", "former_user"], as_dict=True
        )
        self.assertEqual(kept, {"user": None, "former_user": "essais+parti@neoemail.ch"})
        self.assertEqual(frappe.db.get_value("Local Calendar Account", self.mine, "user"), READER)
