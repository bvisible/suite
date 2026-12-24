# //// Neoffice — added file (no upstream equivalent): the calendar of a desk user who has no mailbox
# //// (maintenance#1387, suite/calendar/local.py). Everything goes through the endpoints the calendar's screens call,
# //// on a local account: no mail server is needed, and none is touched (the users are made with the mailbox
# //// provisioning switched off, so a clone of a site with Stalwart does not create real mailboxes).
from __future__ import annotations

from contextlib import contextmanager
from unittest import mock

import frappe
from frappe.handler import execute_cmd
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request

from suite.tests.utils import ABSENT, restore_local

DESK = "local-calendar-desk@example.com"
OTHER = "local-calendar-other@example.com"
PORTAL = "local-calendar-portal@example.com"
FIRST_VISIT = "local-calendar-first-visit@example.com"  # no calendar until a test asks
TWICE = "local-calendar-twice@example.com"  # no account until a test asks
NEODESK = "local-calendar-neodesk@example.com"  # no account until a test asks
ZURICH = "Europe/Zurich"
USER_INFO = "/api/method/suite.mail.api.account.get_user_info"
MAKE_THE_CALENDAR = "/api/method/suite.calendar.local.ensure_local_calendar_account"


def _user(email: str, user_type: str) -> str:
    if not frappe.db.exists("User", email):
        with mock.patch("suite.mail.events._should_provision_mail", return_value=False):
            user = frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": "Local calendar",
                    "send_welcome_email": 0,
                    "user_type": user_type,
                    "roles": [{"role": "System Manager"}] if user_type == "System User" else [],
                }
            )
            user.insert(ignore_permissions=True)
    frappe.db.set_value("User", email, {"user_type": user_type, "time_zone": ZURICH})
    return email


def _events(
    account: str, start: str = "2026-10-01T00:00:00Z", end: str = "2026-11-30T00:00:00Z"
) -> list[dict]:
    from suite.calendar.api import get_calendar_events

    return get_calendar_events(account, start, end, ZURICH)


@contextmanager
def _request(verb: str):
    previous = getattr(frappe.local, "request", ABSENT)
    set_request(method=verb, path="/")
    try:
        yield
    finally:
        restore_local("request", previous)


def _ask(verb: str, path: str):
    """What the server answers to `verb` on `path`, and the database as that request leaves it: Frappe keeps what a
    POST wrote and rolls back what a GET wrote (frappe.app.sync_database)."""

    with _request(verb):
        frappe.db.savepoint("asked")
        try:
            return execute_cmd(path.removeprefix("/api/method/"))
        finally:
            if verb == "GET":
                frappe.db.rollback(save_point="asked")


class TestLocalCalendar(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for doctype in ("local_calendar_account", "local_calendar", "local_calendar_event"):
            frappe.reload_doc("calendar", "doctype", doctype)
        _user(DESK, "System User")
        _user(OTHER, "System User")
        _user(PORTAL, "Website User")
        _user(FIRST_VISIT, "System User")
        _user(TWICE, "System User")
        _user(NEODESK, "System User")

    def setUp(self):
        # The guard's way: where a mailbox could be made but was not, it asks for the local account.
        from suite.calendar.local import ensure_local_calendar_account

        frappe.set_user(DESK)
        self.account = ensure_local_calendar_account()

    def tearDown(self):
        frappe.set_user("Administrator")

    def test_a_desk_user_without_a_mailbox_gets_a_calendar_of_his_own(self):
        from suite.calendar.api import get_calendars
        from suite.mail.api.account import get_user_info

        info = get_user_info()
        self.assertEqual(info.accounts, [])
        self.assertTrue(self.account.startswith("local-"))
        self.assertNotIn("|", self.account)
        self.assertEqual(info.local_calendar_account, self.account)  # the same one, made once
        defaults = [calendar for calendar in get_calendars(self.account) if calendar["default"]]
        self.assertEqual(len(defaults), 1)
        self.assertEqual(defaults[0]["may_write_all"], 1)

    def test_administrator_who_never_gets_a_mailbox_gets_a_calendar(self):
        # Jérémy, 09.10, on osiris as Administrator: « Aucun compte de calendrier pour le moment ».
        from suite.mail.api.account import get_user_info

        frappe.set_user("Administrator")
        with _request("POST"):  # as the calendar's page asks
            account = get_user_info().local_calendar_account
        self.assertTrue(account and account.startswith("local-"))

    def test_neodesk_finds_the_calendar_with_a_get(self):
        # Neodesk asks with a GET. Closed to it by a merge (upstream's 58da3aa02), the method answered 403 and the
        # application took its Calendar part away without a word, on every computer (13 to 23.12.2026).
        info = _ask("GET", USER_INFO)
        self.assertEqual((info.name, info.accounts), (DESK, []))
        self.assertEqual(info.local_calendar_account, self.account)

    def test_a_get_answers_a_person_whose_settings_are_not_made_yet(self):
        # The method makes the missing row and reads the person through it: a GET answers from a row it does not keep.
        frappe.set_user(NEODESK)
        frappe.db.delete("User Settings", {"user": NEODESK})
        self.assertEqual(_ask("GET", USER_INFO).name, NEODESK)
        self.assertFalse(frappe.db.exists("User Settings", {"user": NEODESK}))

    def test_a_get_never_names_a_calendar_it_does_not_keep(self):
        # Made on a GET, the calendar was gone with the answer that named it: another one at every opening of Neodesk,
        # and every read of it refused (eleven in one week for one person). None is said instead, and Neodesk then
        # asks for one with a POST.
        frappe.set_user(NEODESK)
        with mock.patch("suite.calendar.local.mailbox_possible", return_value=False):
            self.assertIsNone(_ask("GET", USER_INFO).local_calendar_account)
            made = _ask("POST", MAKE_THE_CALENDAR)
            self.assertTrue(made.startswith("local-"))
            self.assertEqual(_ask("GET", USER_INFO).local_calendar_account, made)

    def test_where_a_mailbox_can_be_made_the_guard_tries_it_first(self):
        from suite.calendar.local import ensure_local_calendar_account
        from suite.mail.api.account import get_user_info

        frappe.set_user("Administrator")  # only Administrator may give a user the System Manager role
        fresh = _user("local-calendar-fresh@example.com", "System User")
        frappe.set_user(fresh)
        with mock.patch("suite.calendar.local.mailbox_possible", return_value=True):
            self.assertIsNone(get_user_info().local_calendar_account)
        self.assertTrue(ensure_local_calendar_account().startswith("local-"))

    def test_a_portal_user_gets_no_calendar(self):
        from suite.calendar.local import ensure_local_calendar_account
        from suite.mail.api.account import get_user_info

        frappe.set_user(PORTAL)
        self.assertIsNone(get_user_info().local_calendar_account)
        self.assertIsNone(ensure_local_calendar_account())

    def test_an_event_is_made_found_changed_and_deleted_through_the_calendar(self):
        from suite.calendar.api import edit_calendar_event
        from suite.calendar.doctype.calendar_event.calendar_event import (
            add_calendar_event,
            delete_calendar_events,
        )

        id = add_calendar_event(
            self.account,
            title="Visite de chantier",
            start="2026-10-12T09:00:00",
            duration="PT1H30M",
            time_zone=ZURICH,
            description="Avec le maître d'ouvrage",
            locations=[{"name": "Lausanne"}],
        )
        found = [event for event in _events(self.account) if event["id"] == id]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["title"], "Visite de chantier")
        self.assertEqual(found[0]["start"], "2026-10-12T09:00:00")
        self.assertEqual(found[0]["duration"], "PT1H30M")
        self.assertEqual(found[0]["time_zone"], ZURICH)
        self.assertEqual([location["_name"] for location in found[0]["locations"]], ["Lausanne"])
        self.assertEqual(len(found[0]["calendars"]), 1)

        edit_calendar_event(self.account, id, title="Visite reportée", start="2026-10-13T14:00:00")
        found = [event for event in _events(self.account) if event["id"] == id]
        self.assertEqual((found[0]["title"], found[0]["start"]), ("Visite reportée", "2026-10-13T14:00:00"))

        delete_calendar_events(self.account, [id])
        self.assertFalse([event for event in _events(self.account) if event["id"] == id])

    def test_a_weekly_series_unrolls_in_the_period_and_one_occurrence_can_go(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            add_calendar_event,
            delete_calendar_event_instance,
        )

        master = add_calendar_event(
            self.account,
            title="Point d'équipe",
            start="2026-10-05T08:30:00",
            duration="PT30M",
            time_zone=ZURICH,
            recurrence_rule={
                "@type": "RecurrenceRule",
                "frequency": "weekly",
                "byDay": [{"day": "mo"}],
                "count": 4,
            },
        )
        series = sorted(
            (event for event in _events(self.account) if event.get("master_id") == master),
            key=lambda event: event["start"],
        )
        self.assertEqual(
            [event["start"] for event in series],
            ["2026-10-05T08:30:00", "2026-10-12T08:30:00", "2026-10-19T08:30:00", "2026-10-26T08:30:00"],
        )
        self.assertTrue(all(event["recurrence_id"] for event in series))

        delete_calendar_event_instance(self.account, master, series[1]["recurrence_id"])
        left = [event["start"] for event in _events(self.account) if event.get("master_id") == master]
        self.assertEqual(sorted(left), ["2026-10-05T08:30:00", "2026-10-19T08:30:00", "2026-10-26T08:30:00"])

    def test_a_series_keeps_its_wall_clock_across_the_change_of_hour(self):
        # Switzerland leaves summer time on 25.10.2026: 08:30 there is 06:30 UTC before, 07:30 UTC after.
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event
        from suite.calendar.local import LocalJMAPConnection, occurrences, parse_utc

        master = add_calendar_event(
            self.account,
            title="Café du lundi",
            start="2026-10-19T08:30:00",
            duration="PT15M",
            time_zone=ZURICH,
            recurrence_rule={"@type": "RecurrenceRule", "frequency": "weekly", "count": 2},
        )
        event = LocalJMAPConnection(self.account, DESK).event(master)
        utc = [
            instance["_start_utc"].strftime("%H:%M")
            for instance in occurrences(
                event, parse_utc("2026-10-01T00:00:00Z"), parse_utc("2026-11-30T00:00:00Z"), ZURICH
            )
        ]
        self.assertEqual(utc, ["06:30", "07:30"])

    def test_an_all_day_event_covers_its_day(self):
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

        id = add_calendar_event(
            self.account,
            title="Fête du personnel",
            start="2026-10-16T00:00:00",
            duration="P1D",
            time_zone=ZURICH,
            show_without_time=True,
        )
        on_the_day = [
            event
            for event in _events(self.account, "2026-10-16T00:00:00Z", "2026-10-16T12:00:00Z")
            if event["id"] == id
        ]
        self.assertEqual(len(on_the_day), 1)
        self.assertEqual(on_the_day[0]["show_without_time"], 1)
        self.assertFalse(
            [
                event
                for event in _events(self.account, "2026-10-18T00:00:00Z", "2026-10-19T00:00:00Z")
                if event["id"] == id
            ]
        )

    def test_another_user_cannot_read_or_write_my_calendar(self):
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

        # A System Manager may act on any account, as on a mail account: the other user is not one.
        frappe.set_user("Administrator")
        frappe.get_doc("User", OTHER).remove_roles("System Manager")
        frappe.set_user(OTHER)
        with self.assertRaises(frappe.ValidationError):
            _events(self.account)
        with self.assertRaises(frappe.ValidationError):
            add_calendar_event(
                self.account, title="Intrus", start="2026-10-12T09:00:00", duration="PT1H", time_zone=ZURICH
            )

    def test_a_local_calendar_sends_no_invitation(self):
        # With the client-side invitations on, adding an event with a participant queues the sending of an
        # invitation, which goes out through the mail server: a local calendar never queues it.
        from suite.calendar.doctype.calendar_event import calendar_event

        with (
            mock.patch.object(calendar_event, "custom_event_invites_enabled", return_value=True),
            mock.patch.object(calendar_event, "acting_as_organizer", return_value=True),
            mock.patch.object(calendar_event, "_enqueue_event_notification") as queued,
        ):
            calendar_event.add_calendar_event(
                self.account,
                title="Avec un invité",
                start="2026-10-14T10:00:00",
                duration="PT1H",
                time_zone=ZURICH,
                participants=[{"email": "guest@example.com", "name": "Guest", "roles": {"attendee": True}}],
                send_scheduling_messages=True,
            )
        queued.assert_not_called()

    def test_the_people_of_a_new_event_keep_their_names(self):
        # The form writes a person's name as it read it, `_name`: a new event kept their address in its place, and the
        # page then made a name out of the address.
        from suite.calendar.api import edit_calendar_event
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

        people = [
            {"email": DESK, "_name": "Heidi Exemple", "participation_status": "ACCEPTED"},
            {"email": "compta@example.com"},
        ]
        when = {"start": "2026-10-12T09:00:00", "duration": "PT1H", "time_zone": ZURICH}
        event = add_calendar_event(self.account, title="Avec des noms", participants=people, **when)

        def names():
            row = next(row for row in _events(self.account) if row["id"] == event)
            return {person["email"]: person["_name"] for person in row["participants"]}

        kept = {DESK: "Heidi Exemple", "compta@example.com": "compta@example.com"}
        self.assertEqual(names(), kept)
        edit_calendar_event(self.account, event, title="Toujours avec des noms")
        self.assertEqual(names(), kept)

    def test_a_search_by_person_or_by_place_finds_those_events_alone(self):
        from suite.calendar.api import search_calendar_events_with_shared
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

        when = {"start": "2026-10-12T09:00:00", "duration": "PT1H", "time_zone": ZURICH}
        lucie = {"email": "lucie@example.com", "name": "Lucie Exemple", "roles": {"attendee": True}}
        add_calendar_event(self.account, title="Recherche avec Lucie", participants=[lucie], **when)
        add_calendar_event(self.account, title="Recherche au dépôt", locations=[{"name": "Hangar 7"}], **when)

        def found(text=None, **filters):
            events = search_calendar_events_with_shared(self.account, text, time_zone=ZURICH, filters=filters)
            return sorted(event["title"] for event in events if event["title"].startswith("Recherche"))

        self.assertEqual(found(attendee="lucie"), ["Recherche avec Lucie"])
        self.assertEqual(found("Lucie Exemple"), ["Recherche avec Lucie"])
        self.assertEqual(found("hangar"), ["Recherche au dépôt"])
        self.assertEqual(found(organizer=DESK), ["Recherche au dépôt", "Recherche avec Lucie"])
        self.assertEqual(found(organizer="lucie"), [])

    def test_a_change_that_names_no_uid_keeps_the_events(self):
        from suite.calendar.doctype.calendar_event.calendar_event import (
            add_calendar_event,
            update_calendar_event,
        )

        when = {"start": "2026-10-12T09:00:00", "duration": "PT1H", "time_zone": ZURICH}
        event = add_calendar_event(self.account, title="Avant", **when)
        uid = next(row["uid"] for row in _events(self.account) if row["id"] == event)
        update_calendar_event(self.account, event, title="Après", **when)
        changed = next(row for row in _events(self.account) if row["id"] == event)
        self.assertEqual((changed["title"], changed["uid"]), ("Après", uid))

    def test_a_calendar_is_added_renamed_hidden_and_removed_with_its_events(self):
        from suite.calendar.api import get_calendars
        from suite.calendar.doctype.calendar.calendar import (
            add_calendar,
            delete_calendars,
            set_calendar_visibility,
            update_calendar,
        )
        from suite.calendar.doctype.calendar_event.calendar_event import add_calendar_event

        calendar = add_calendar(self.account, name="Chantiers", color="#5F8A5A")
        update_calendar(self.account, calendar, name="Chantiers 2026", color="#5F8A5A")
        set_calendar_visibility(self.account, calendar, 0)
        mine = {c["id"]: c for c in get_calendars(self.account)}[calendar]
        self.assertEqual((mine["_name"], mine["visible"], mine["default"]), ("Chantiers 2026", 0, 0))

        id = add_calendar_event(
            self.account,
            calendar_ids=[calendar],
            title="Dalle",
            start="2026-10-20T07:00:00",
            duration="PT8H",
            time_zone=ZURICH,
        )
        self.assertEqual(
            [c["calendar_id"] for c in next(e for e in _events(self.account) if e["id"] == id)["calendars"]],
            [calendar],
        )

        delete_calendars(self.account, [calendar])
        self.assertNotIn(calendar, {c["id"] for c in get_calendars(self.account)})
        self.assertFalse([event for event in _events(self.account) if event["id"] == id])

    def test_every_row_of_the_list_says_the_colour_it_wears(self):
        # Neodesk and the page draw what the row says (suite/calendar/palette.py), in light and in dark.
        from suite.calendar.api import (
            create_calendar,
            delete_calendar,
            edit_calendar,
            get_calendars,
            get_calendars_with_shared,
        )

        created = create_calendar(self.account, "Workshop")
        self.addCleanup(delete_calendar, self.account, created.split("|")[1])
        edit_calendar(self.account, created.split("|")[1], color="#db7706")  # a colour offered until today
        for rows in (get_calendars(self.account), get_calendars_with_shared(self.account)):
            colours = {row["name"]: row["palette"] for row in rows}
            self.assertEqual(colours[created], "ochre")
            default = next(row for row in rows if row["default"])
            self.assertEqual(
                (default["palette"], default["color_light"], default["color_dark"]),
                ("blue", "#2F7DE1", "#3C94F4"),
            )

    def test_a_calendar_made_without_a_colour_keeps_the_first_free_one(self):
        from suite.calendar.api import create_calendar, delete_calendar, get_calendars

        names = [create_calendar(self.account, title) for title in ("One", "Two")]
        for name in names:
            self.addCleanup(delete_calendar, self.account, name.split("|")[1])
        stored = {row["name"]: row["color"] for row in get_calendars(self.account)}
        self.assertEqual([stored[name] for name in names], ["#5B3FD0", "#0AA145"])

    def test_what_needs_a_mail_account_says_so(self):
        from jmap import MethodError

        from suite.mail.jmap import get_account_client

        client = get_account_client(self.account)

        # A method of the calendars capability the account does not implement: the server's own answer, from the
        # transport that stands for the mail server (suite.calendar.local.LocalTransport).
        with self.assertRaises(MethodError) as raised:
            with client.batch() as b:
                handle = b.calendars.calendar_event_notification.get()
            handle.result  # the answer of a call is read from its handle
        self.assertEqual(raised.exception.type, "unknownMethod")

        # A capability the account lacks is not offered at all: no mail, and no parsing of a calendar file.
        self.assertEqual(sorted(client.capabilities.attrs), ["calendars", "core"])
        with self.assertRaises(AttributeError):
            with client.batch() as b:
                b.mail

    def test_the_account_is_answered_through_a_real_jmap_client(self):
        from suite.calendar import jmap_events
        from suite.mail.jmap import get_account_client, get_cached_calendars

        client = get_account_client(self.account)
        self.assertEqual(client.default_account, self.account)

        calendars = get_cached_calendars(self.account)
        self.assertEqual([c["isDefault"] for c in calendars], [True])
        self.assertTrue(calendars[0]["myRights"]["mayWriteAll"])
        self.assertEqual(jmap_events.get_events(client, []), [])

    def test_a_meet_room_is_attached_to_an_event_of_a_local_calendar(self):
        from suite.meet.api.schedule import create_meet_link, create_scheduled_meeting

        made = create_scheduled_meeting(
            account=self.account,
            title="Revue en visio",
            start="2026-10-15T15:00:00",
            duration="PT45M",
            time_zone=ZURICH,
        )
        self.assertIn("/meet/", made["meeting_url"])
        event = next(event for event in _events(self.account) if event["id"] == made["event_id"])
        self.assertIn(made["meeting_url"], [link["href"] for link in event["links"]])
        self.assertIn("/meet/", create_meet_link(self.account, title="Point")["meeting_url"])

    def test_participants_are_suggested_from_the_sites_users(self):
        from suite.mail.api.mail import get_email_suggestions

        # A desk user, found by a piece of his address (the other test user loses his desk role in another test).
        found = get_email_suggestions(self.account, "local-calendar-desk")
        self.assertEqual([suggestion["email"] for suggestion in found], [DESK])

    def test_an_alert_falls_due_and_rings_once(self):
        from datetime import timedelta

        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        id = calendar_event.add_calendar_event(
            self.account,
            title="Rendez-vous chez le notaire",
            start="2026-11-03T14:00:00",  # 13:00 UTC in Zurich
            duration="PT1H",
            time_zone=ZURICH,
            alerts=[
                {"type": "OffsetTrigger", "relative_to": "Start", "offset": "-PT15M", "action": "Display"}
            ],
        )
        due = parse_utc("2026-11-03T12:45:00Z")
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=due - timedelta(minutes=5))
            sent.assert_not_called()
            deliver_due_alerts(now=due + timedelta(seconds=30))
            deliver_due_alerts(now=due + timedelta(seconds=90))  # the next minute: it does not ring twice
        sent.assert_called_once_with(
            DESK, {"accountId": self.account, "calendarEventId": id, "recurrenceId": None}
        )

    def test_a_late_run_still_rings_what_fell_due_since_the_last_one(self):
        # The every-minute job waits in the queue behind the others on a busy site: on the hub (10.10) one run was
        # skipped and the next came two minutes later. What fell due since the last run still rings.
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        reminder = {"type": "OffsetTrigger", "relative_to": "Start", "offset": "-PT15M", "action": "Display"}
        id = calendar_event.add_calendar_event(
            self.account,
            title="Livraison",
            start="2026-11-12T10:00:00",  # 09:00 UTC; the reminder at 08:45 UTC
            duration="PT1H",
            time_zone=ZURICH,
            alerts=[reminder],
        )
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=parse_utc("2026-11-12T08:44:00Z"))  # the last run before it fell due
            deliver_due_alerts(now=parse_utc("2026-11-12T08:52:00Z"))  # eight minutes later
        sent.assert_called_once_with(
            DESK, {"accountId": self.account, "calendarEventId": id, "recurrenceId": None}
        )

    def test_a_run_after_a_long_stop_does_not_ring_stale_reminders(self):
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        reminder = {"type": "OffsetTrigger", "relative_to": "Start", "offset": "-PT15M", "action": "Display"}
        calendar_event.add_calendar_event(
            self.account,
            title="Inventaire du soir",
            start="2026-11-13T10:00:00",  # the reminder at 08:45 UTC
            duration="PT1H",
            time_zone=ZURICH,
            alerts=[reminder],
        )
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=parse_utc("2026-11-13T08:00:00Z"))  # the last run, then the site stops
            deliver_due_alerts(now=parse_utc("2026-11-13T09:30:00Z"))  # 45 minutes too late to help
        sent.assert_not_called()

    def test_a_meeting_put_off_after_its_reminder_rings_again(self):
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        # The screen sends an alert back with its uid when the event is edited or dragged.
        alerts = [
            {
                "uid": "reminder",
                "type": "OffsetTrigger",
                "relative_to": "Start",
                "offset": "-PT15M",
                "action": "Display",
            }
        ]
        fields = {"title": "Réunion de chantier", "duration": "PT1H", "time_zone": ZURICH, "alerts": alerts}
        id = calendar_event.add_calendar_event(self.account, start="2026-11-06T10:00:00", **fields)
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=parse_utc("2026-11-06T08:45:30Z"))
            calendar_event.update_calendar_event(self.account, id, start="2026-11-06T15:00:00", **fields)
            deliver_due_alerts(now=parse_utc("2026-11-06T13:45:30Z"))
        self.assertEqual(sent.call_count, 2)

    def test_an_event_on_its_calendars_default_alerts_rings_too(self):
        from datetime import timedelta

        from suite.calendar.api import get_calendars
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        get_calendars(self.account)  # seeds the calendars' default alerts: 10 minutes before
        id = calendar_event.add_calendar_event(
            self.account,
            title="Appel fournisseur",
            start="2026-11-04T10:00:00",
            duration="PT30M",
            time_zone=ZURICH,
            use_default_alerts=True,
        )
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=parse_utc("2026-11-04T08:50:00Z") + timedelta(seconds=20))
        sent.assert_called_once_with(
            DESK, {"accountId": self.account, "calendarEventId": id, "recurrenceId": None}
        )

    def test_the_alert_shows_the_local_event_to_its_owner(self):
        from suite.calendar.doctype.calendar_event import calendar_event

        id = calendar_event.add_calendar_event(
            self.account, title="Inventaire", start="2026-11-05T08:00:00", duration="PT2H", time_zone=ZURICH
        )
        alert = {"accountId": self.account, "calendarEventId": id, "recurrenceId": None}
        with mock.patch.object(frappe, "publish_realtime") as published:
            calendar_event.send_event_alert_notification(DESK, alert)
            calendar_event.send_event_alert_notification(OTHER, alert)  # not his account: nothing shown
        # Only the alerts: an error written meanwhile publishes its own list update.
        shown = [call for call in published.call_args_list if call.args[:1] == ("calendar_alert",)]
        self.assertEqual(len(shown), 1)
        self.assertEqual(shown[0].args[1]["title"], "Inventaire")
        self.assertEqual(shown[0].kwargs["user"], DESK)

    def test_the_alert_speaks_its_users_language(self):
        # The job that sends an alert runs in the site's default language: on the hub (10.10) the toast told a
        # French-speaking user "Sat, 10 Oct at 10:00 AM".
        from suite.calendar.doctype.calendar_event import calendar_event

        # The word "à" comes from the compiled French catalogue (.mo), which the CI bench never builds: without it
        # the message stays English and this test would judge the bench, not the alert (red 11 and 12 October).
        if frappe._("{0} at {1}", lang="fr") == "{0} at {1}":
            self.skipTest("the French catalogue is not compiled on this bench")

        frappe.db.set_value("User", DESK, "language", "fr")
        frappe.cache.hdel("lang", DESK)
        self.addCleanup(frappe.cache.hdel, "lang", DESK)
        self.addCleanup(setattr, frappe.local, "lang", frappe.local.lang)
        frappe.local.lang = "en"  # the job's
        id = calendar_event.add_calendar_event(
            self.account, title="Inventaire", start="2026-11-05T08:00:00", duration="PT2H", time_zone=ZURICH
        )
        with mock.patch.object(frappe, "publish_realtime") as published:
            calendar_event.send_event_alert_notification(
                DESK, {"accountId": self.account, "calendarEventId": id, "recurrenceId": None}
            )
        shown = [call.args[1] for call in published.call_args_list if call.args[:1] == ("calendar_alert",)]
        self.assertEqual(shown[0]["body"], "jeu. 5 nov. à 08:00")

    def test_an_occurrence_changed_alone_rings_by_its_own_reminder(self):
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        reminder = {"type": "OffsetTrigger", "relative_to": "Start", "offset": "-PT15M", "action": "Display"}
        master = calendar_event.add_calendar_event(
            self.account,
            title="Point d'équipe",
            start="2026-11-09T09:00:00",  # Mondays at 09:00 in Zurich, 08:00 UTC
            duration="PT30M",
            time_zone=ZURICH,
            recurrence_rule={"@type": "RecurrenceRule", "frequency": "weekly", "count": 3},
            alerts=[reminder],
        )
        # The second Monday is reminded an hour ahead instead.
        calendar_event.update_calendar_event_instance(
            self.account, master, "2026-11-16T09:00:00", {"alerts": [reminder | {"offset": "-PT1H"}]}
        )
        rang = []
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            for moment in (
                "2026-11-09T07:45:30Z",
                "2026-11-16T07:00:30Z",
                "2026-11-16T07:45:30Z",
                "2026-11-23T07:45:30Z",
            ):
                sent.reset_mock()
                deliver_due_alerts(now=parse_utc(moment))
                rang += [(moment, call.args[1]["recurrenceId"]) for call in sent.call_args_list]
        self.assertEqual(
            rang,
            [
                ("2026-11-09T07:45:30Z", "2026-11-09T09:00:00"),
                ("2026-11-16T07:00:30Z", "2026-11-16T09:00:00"),
                ("2026-11-23T07:45:30Z", "2026-11-23T09:00:00"),
            ],
        )

    def test_one_broken_event_does_not_keep_the_others_from_ringing(self):
        from suite.calendar.doctype.calendar_event import calendar_event
        from suite.calendar.local import deliver_due_alerts, parse_utc

        def add(title):
            reminder = {
                "type": "OffsetTrigger",
                "relative_to": "Start",
                "offset": "-PT15M",
                "action": "Display",
            }
            return calendar_event.add_calendar_event(
                self.account,
                title=title,
                start="2026-11-10T10:00:00",
                duration="PT1H",
                time_zone=ZURICH,
                alerts=[reminder],
            )

        def break_(id):
            data = frappe.parse_json(frappe.db.get_value("Local Calendar Event", id, "data"))
            for alert in data["alerts"].values():
                alert["trigger"]["offset"] = "a quarter of an hour"
            frappe.db.set_value("Local Calendar Event", id, "data", frappe.as_json(data))

        # Read newest first: a broken event on each side of the sound one, whatever the order.
        broken = [add("Abîmé avant")]
        sound = add("Intact")
        broken.append(add("Abîmé après"))
        for id in broken:
            break_(id)
            self.addCleanup(frappe.db.delete, "Local Calendar Event", {"name": id})

        def logged():
            return frappe.db.count(
                "Error Log", {"method": "Local calendar alert skipped an unreadable event"}
            )

        before = logged()
        with mock.patch.object(calendar_event, "send_event_alert_notification") as sent:
            deliver_due_alerts(now=parse_utc("2026-11-10T08:45:30Z"))
            deliver_due_alerts(now=parse_utc("2026-11-10T08:46:30Z"))  # the next minute
        self.assertEqual([call.args[1]["calendarEventId"] for call in sent.call_args_list], [sound])
        self.assertEqual(logged() - before, 2)  # each broken event once, not once a minute

    def test_two_requests_of_a_first_visit_make_one_default_calendar(self):
        # The screen asks for the calendars from several places at once: on the hub (10.10), two requests of the
        # first visit each found none and each made a default calendar, 16 ms apart.
        from suite.calendar.local import LocalJMAPConnection, get_local_account

        connection = LocalJMAPConnection(get_local_account(FIRST_VISIT), FIRST_VISIT)
        connection.calendars()  # the first request makes the default calendar
        rows = connection.calendar_rows
        reads = []

        def read_before_the_first_request_committed(*args, **kwargs):
            reads.append(kwargs)
            return [] if len(reads) == 1 else rows(*args, **kwargs)

        with mock.patch.object(
            connection, "calendar_rows", side_effect=read_before_the_first_request_committed
        ):
            seen = connection.calendars()  # the second request
        self.assertEqual(len([calendar for calendar in seen if calendar.get("isDefault")]), 1)
        self.assertEqual(frappe.db.count("Local Calendar", {"account": connection.account}), 1)

    def test_two_requests_of_a_first_visit_make_one_account(self):
        from suite.calendar.local import get_local_account

        made = get_local_account(TWICE)
        get_value = frappe.db.get_value

        def not_committed_yet(doctype, filters=None, *args, **kwargs):
            # The account the other request made, which a plain read does not see before it commits.
            if (
                doctype == "Local Calendar Account"
                and filters == {"user": TWICE}
                and not kwargs.get("for_update")
            ):
                return None
            return get_value(doctype, filters, *args, **kwargs)

        with mock.patch.object(frappe.db, "get_value", side_effect=not_committed_yet):
            again = get_local_account(TWICE)  # the second request
        self.assertEqual(again, made)
        self.assertEqual(frappe.db.count("Local Calendar Account", {"user": TWICE}), 1)
