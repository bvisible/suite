import frappe
from frappe.tests import IntegrationTestCase

from suite.api import preferences


class TestPreferences(IntegrationTestCase):
    def setUp(self):
        self.user = "prefs-user@example.com"
        if not frappe.db.exists("User", self.user):
            # //// Neoffice — a Website User, as upstream's test had it until its Suite role gave Desk access.
            frappe.get_doc(
                {"doctype": "User", "email": self.user, "first_name": "Prefs", "user_type": "Website User"}
            ).insert(ignore_permissions=True)

    # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
    def test_a_website_user_reads_and_changes_their_own_preferences(self):
        with self.set_user(self.user):
            self.assertEqual(preferences.get_preferences()["email"], self.user)
            changed = preferences.update_preferences(first_name="Renamed")
        self.assertEqual(changed["first_name"], "Renamed")
        self.assertEqual(frappe.db.get_value("User", self.user, "first_name"), "Renamed")
