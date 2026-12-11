# //// Neoffice — added file (no upstream equivalent): a deleted user's Drive settings do not pass to the next account
# //// made with the same address (the row is named by the e-mail).
from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from suite.drive.webdav.settings import set_user_webdav_enabled
from suite.tests.utils import ensure_user

REUSED = "drive-settings-reused@example.com"


class TestUserTrashDropsDriveSettings(IntegrationTestCase):
    def tearDown(self):
        frappe.set_user("Administrator")
        if frappe.db.exists("User", REUSED):
            frappe.delete_doc("User", REUSED, force=True, ignore_permissions=True)
        frappe.db.delete("Drive Settings", {"user": REUSED})
        super().tearDown()

    def test_the_webdav_opt_in_of_a_deleted_user_is_not_found_by_the_next_account_of_the_address(self):
        ensure_user(REUSED)
        set_user_webdav_enabled(REUSED, True)
        self.assertEqual(frappe.db.get_value("Drive Settings", REUSED, "webdav_enabled"), 1)

        frappe.delete_doc("User", REUSED, force=True, ignore_permissions=True)
        self.assertFalse(frappe.db.exists("Drive Settings", REUSED))

        ensure_user(REUSED)
        self.assertFalse(frappe.db.get_value("Drive Settings", REUSED, "webdav_enabled"))
