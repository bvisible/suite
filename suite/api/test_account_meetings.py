# //// Neoffice — added file (no upstream equivalent): who the account answer lets create a meeting.
from __future__ import annotations

from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase

from suite.api import account


class TestWhoMayCreateAMeeting(IntegrationTestCase):
    def person(self, user_type: str, *roles: str) -> str:
        """A user nobody has asked about yet: the account answer is cached per user."""
        email = f"meetings-{uuid4().hex[:10]}@example.com"
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": "Meetings",
                "user_type": user_type,
                "send_welcome_email": 0,
                "roles": [{"role": role} for role in roles],
            }
        ).insert(ignore_permissions=True)
        self.addCleanup(frappe.delete_doc, "User", user.name, force=True, ignore_permissions=True)
        return user.name

    def account_of(self, user: str) -> dict:
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user(user)
        try:
            return account.get_logged_in_user()
        finally:
            frappe.set_user("Administrator")

    def test_a_portal_account_may_not_create_a_meeting(self):
        portal = self.person("Website User")
        # Upstream gives "Suite User" to every new account; on Neoffice the theme takes it off a portal account
        # (users.keep_desk_roles_off_portal_accounts). This app's CI has no theme, so the test takes it off itself.
        frappe.get_doc("User", portal).remove_roles("Suite User")

        self.assertIs(self.account_of(portal)["can_create_meetings"], False)

    def test_a_suite_user_may_create_a_meeting(self):
        colleague = self.person("System User", "Suite User")

        self.assertIs(self.account_of(colleague)["can_create_meetings"], True)
