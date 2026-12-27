# Copyright (c) 2025, Frappe and Contributors
# See license.txt

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe.exceptions import ValidationError
from frappe.tests import IntegrationTestCase
from frappe.tests.test_api import FrappeAPITestCase

EXTRA_TEST_RECORD_DEPENDENCIES = []
IGNORE_TEST_RECORD_DEPENDENCIES = []


class IntegrationTestMeetRoom(IntegrationTestCase):
    """
    Integration tests for MeetRoom.
    Use this class for testing interactions between multiple components.
    """

    def test_generic_save_cannot_enable_e2ee(self):
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open"}).insert()
        room.e2ee_enabled = True

        with self.assertRaisesRegex(ValidationError, "dedicated meeting policy"):
            room.save()

    def test_cohost_cannot_promote_through_generic_document_save(self):
        owner = frappe.session.user
        cohost = self._ensure_user("room-cohost@example.com", "Room Cohost")
        target = self._ensure_user("room-target@example.com", "Room Target")
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open"}).insert()
        room.add_user_to_table("co_hosts", cohost, save=True, ignore_permissions=True)
        room.add_user_to_table("members", target, save=True, ignore_permissions=True)
        frappe.set_user(cohost)
        room = frappe.get_doc("Meet Room", room.name)
        room.append("co_hosts", {"user": target})

        with self.assertRaisesRegex(ValidationError, "dedicated meeting methods"):
            room.save()

        frappe.set_user(owner)
        room.reload()
        self.assertNotIn(target, room.get_co_hosts())

    def test_remove_member_requires_host_or_cohost_and_preserves_owner(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        owner = self._ensure_user("room-remove-owner@example.com", "Room Owner")
        member = self._ensure_user("room-remove-member@example.com", "Room Member")
        outsider = self._ensure_user("room-remove-outsider@example.com", "Room Outsider")
        for email in (owner, member, outsider):
            frappe.get_doc("User", email).add_roles("Suite User")

        frappe.set_user(owner)
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "restricted"}).insert()
        room.add_user_to_table("members", member, save=True, ignore_permissions=True)

        frappe.set_user(outsider)
        with self.assertRaises(frappe.PermissionError):
            room.remove_member(member)

        frappe.set_user(owner)
        self.assertFalse(room.remove_member(owner))
        room.reload()
        self.assertIn(owner, room.get_members())
        self.assertIn(member, room.get_members())

    def test_member_cannot_change_room_settings(self):
        member = self._ensure_user("room-member@example.com", "Room Member")
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open"}).insert()
        room.add_user_to_table("members", member, save=True, ignore_permissions=True)
        frappe.set_user(member)
        room = frappe.get_doc("Meet Room", room.name)
        room.host_only_chat = 1

        with self.assertRaises(frappe.PermissionError):
            room.save()

    def test_global_guest_policy_cannot_be_bypassed(self):
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open", "allow_guest": 0}).insert()
        frappe.db.set_single_value("Meet Settings", "allow_guest", 0)
        frappe.clear_cache(doctype="Meet Settings")
        room.allow_guest = 1

        with self.assertRaisesRegex(ValidationError, "dedicated meeting methods"):
            room.save()
        with self.assertRaisesRegex(ValidationError, "disabled globally"):
            room.update_settings(allow_guest=1)

    def test_participant_tables_require_dedicated_methods(self):
        user = self._ensure_user("room-waiting@example.com", "Room Waiting")
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "restricted"}).insert()
        room.append("waiting_room", {"user": user})

        with self.assertRaisesRegex(ValidationError, "dedicated meeting methods"):
            room.save()

        room.reload()
        room.add_waiting_room_user(user, save=True)
        room.reload()
        self.assertEqual(room.get_waiting_room(), [user])

    def test_every_access_field_rejects_generic_document_updates(self):
        user = self._ensure_user("room-protected@example.com", "Room Protected")
        mutations = {
            "owner": lambda room: room.set("owner", user),
            "title": lambda room: room.set("title", "Changed outside the room API"),
            "calendar_event": lambda room: room.set("calendar_event", "event-1"),
            "allow_guest": lambda room: room.set("allow_guest", not room.allow_guest),
            "meeting_type": lambda room: room.set("meeting_type", "restricted"),
            "host_only_chat": lambda room: room.set("host_only_chat", 1),
            "members": lambda room: room.append("members", {"user": user}),
            "co_hosts": lambda room: room.append("co_hosts", {"user": user}),
            "waiting_room": lambda room: room.append("waiting_room", {"user": user}),
            "banned_users": lambda room: room.append("banned_users", {"user": user}),
        }

        for fieldname, mutate in mutations.items():
            with self.subTest(fieldname=fieldname):
                room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open"}).insert()
                mutate(room)
                with self.assertRaisesRegex(ValidationError, "dedicated meeting methods"):
                    room.save()

    def _ensure_user(self, email: str, first_name: str) -> str:
        if not frappe.db.exists("User", email):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": first_name,
                    "enabled": 1,
                    "new_password": "password",
                }
            ).insert(ignore_permissions=True)
        return email


class TestMeetRoomAPI(FrappeAPITestCase):
    version = "v2"

    # //// Neoffice — frappe version-15 opens the test's session (login_as) with frappe.local.request_ip, which
    # //// frappe.init sets; a test that ran before in the same process can leave the local without it, and both
    # //// tests of this class died on « AttributeError: request_ip ». Their request comes from this machine.
    def setUp(self):
        super().setUp()
        if getattr(frappe.local, "request_ip", None) is None:
            frappe.local.request_ip = "127.0.0.1"

    # //// Neoffice — added method (no upstream equivalent). The session goes in the test client's cookie, as a
    # //// browser sends it: the v2 document-method route of frappe version-15 hands the whole body to the method, and
    # //// the `sid` these tests put in it answered 500 (« unexpected keyword argument 'sid' »; frappe develop takes it
    # //// out of the arguments). werkzeug's test client replaces the Cookie header with its jar's cookies for the
    # //// request's host, and that host is « localhost » whatever the URL says (a full URL's host is not used without
    # //// a base_url): the cookie goes in the jar for localhost, werkzeug's default, and leaves it after the test.
    def _post_signed_in(self, path, data):
        self.TEST_CLIENT.set_cookie("sid", self.sid)
        self.addCleanup(self.TEST_CLIENT.delete_cookie, "sid")
        return self.post(path, data)

    def test_document_method_route(self):
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "open"}).insert()

        # //// Neoffice — signed in by the test client's cookie (see _post_signed_in).
        response = self._post_signed_in(
            self.resource("Meet Room", room.name, "method", "get_waiting_room_details"),
            {},  # //// Neoffice — no `sid` in the body.
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["data"], {"meeting_id": room.name, "waiting_users": []})

    def test_document_method_returns_the_mutated_room(self):
        room = frappe.get_doc({"doctype": "Meet Room", "meeting_type": "restricted"}).insert()
        room.append("waiting_room", {"user": "guest:test", "user_name": "Test Guest"})
        room.allow_controlled_update("waiting_room")
        room.save()

        # //// Neoffice — signed in by the test client's cookie (see _post_signed_in).
        response = self._post_signed_in(
            self.resource("Meet Room", room.name, "method", "approve_join_request"),
            {"user_id": "guest:test"},  # //// Neoffice — no `sid` in the body.
        )

        self.assertEqual(response.status_code, 200)
        # //// Neoffice — the v2 route of frappe version-15 answers with the method's return value only (develop also
        # //// sends the mutated document as `docs`, which the Meet lobby does not read: useLobby removes the person
        # //// itself). The room is read back from the database, in a transaction begun after the request's commit.
        frappe.db.rollback()
        room.reload()
        self.assertEqual(room.get_waiting_room(), [])
        self.assertIn("guest:test", [row.user for row in room.members])
