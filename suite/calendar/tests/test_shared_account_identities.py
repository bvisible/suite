# //// Neoffice — added file (no upstream equivalent): the calendar of an account that is only shared with a person.
"""A colleague's calendar shared with a person, whose identities the mail server keeps for its owner.

Stalwart before 1.0 refuses the identities of an account to anyone who is not its owner (« You are not an owner of
account … »). Upstream let that refusal through, and one calendar shared by a colleague emptied the whole Calendar page
of the person it was shared with, their own events included (23.12.2026).
"""

from __future__ import annotations

from collections import defaultdict
from unittest import mock

import frappe
from jmap import MethodError

from suite.calendar import api
from suite.calendar.tests.test_calendar_refused_reads import ACCOUNT, USER, RefusedReadsTestCase
from suite.mail import jmap

IDENTITIES = "ParticipantIdentity/get"
EVENT = {
    "id": "e1",
    "master_id": "m1",
    "title": "Review",
    "participants": [{"email": "colleague@example.test", "participation_status": "accepted"}],
}


class CalendarOfASharedAccount(RefusedReadsTestCase):
    def setUp(self) -> None:
        super().setUp()
        for name, value in (("get_account_client", self.client), ("get_user_for_jmap_account", USER)):
            self.enterContext(mock.patch.object(jmap, name, return_value=value))
        self.enterContext(mock.patch.object(frappe.local, "request_cache", defaultdict(dict), create=True))

    def share_only(self) -> None:
        """The server's answer to a person who is not an owner of the account."""

        self.server.fail(IDENTITIES, "forbidden", description=f"You are not an owner of account {ACCOUNT}")

    def test_its_events_are_drawn(self):
        self.share_only()

        self.assertEqual(api.merge_own_copies(ACCOUNT, [EVENT]), [EVENT])

    def test_none_of_its_addresses_is_the_persons(self):
        self.share_only()

        self.assertEqual(api._own_emails(ACCOUNT), set())

    def test_the_persons_own_account_gives_its_addresses(self):
        identity = {"id": "p1", "name": "", "isDefault": True, "calendarAddress": f"mailto:{USER}"}
        self.server.respond(IDENTITIES, {"state": "s", "list": [identity], "notFound": []})

        self.assertEqual(api._own_emails(ACCOUNT), {USER})

    def test_a_server_that_fails_is_not_taken_for_a_refusal(self):
        self.refuse(IDENTITIES)

        with self.assertRaises(MethodError):
            api._own_emails(ACCOUNT)
