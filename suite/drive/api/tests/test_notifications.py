# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from suite.drive.api.notifications import (  # //// Neoffice — #3549
    create_notification,
    mark_as_read,
    send_share_email,
)
from suite.tests.utils import ensure_user

RECIPIENT = "drive-notifications-recipient@example.com"
OTHER_USER = "drive-notifications-other@example.com"
PLAIN_SHARER = "drive-notifications-plain@example.com"  # //// Neoffice — #3549


class TestShareEmail(UnitTestCase):
    @patch("suite.drive.api.notifications.drive_logo_inline_images", return_value=[])
    @patch("suite.suite_core.suite_email.is_suite_cloud_configured", return_value=False)
    @patch("suite.suite_core.suite_email.frappe.sendmail")
    def test_send_share_email_queues_email(self, sendmail, _configured, _inline_images):
        send_share_email("user@example.com", "Ana", "file", "report.pdf", "/drive/file-1")

        sendmail.assert_called_once()
        self.assertNotIn("now", sendmail.call_args.kwargs)
        self.assertEqual(
            sendmail.call_args.kwargs["args"]["message"], 'Ana shared a file with you: "report.pdf"'
        )
        self.assertTrue(sendmail.call_args.kwargs["args"]["link"].endswith("/drive/file-1"))


# //// Neoffice — added test (no upstream equivalent): a sharer without the right to create a Drive Notification
# //// (an accountant filing a scan) still notifies the recipient (neoffice-maintenance#3549).
class TestShareNotificationOfAPlainSharer(IntegrationTestCase):
    def test_the_recipient_is_notified_whatever_the_sharer_may_create(self):
        ensure_user(RECIPIENT)
        ensure_user(PLAIN_SHARER)
        # //// Neoffice — #3871: a site built by `install-app` (the CI's) gives every new user "Suite User", which may
        # //// create a Drive Notification; the sharer this test is about may not, so take the role off. A site that
        # //// carries the theme never gives it, and there this is a no-op.
        frappe.get_doc("User", PLAIN_SHARER).remove_roles("Suite User")
        frappe.clear_cache(user=PLAIN_SHARER)
        folder = frappe.get_doc(
            {
                "doctype": "File",
                "file_name": f"zz-share-{frappe.generate_hash(length=8)}",
                "is_folder": 1,
                "folder": "Home",
            }
        ).insert(ignore_permissions=True)
        access = patch("suite.drive.api.permissions.get_user_access_for_user", return_value={"read": 1})

        with access, self.set_user(PLAIN_SHARER):
            self.assertFalse(frappe.has_permission("Drive Notification", "create"))
            self.assertTrue(create_notification(PLAIN_SHARER, RECIPIENT, "Share", folder, "shared"))

        self.assertTrue(
            frappe.db.exists("Drive Notification", {"to_user": RECIPIENT, "notif_doctype_name": folder.name})
        )


class TestMarkAsRead(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_user(RECIPIENT)
        ensure_user(OTHER_USER)

    def setUp(self):
        self.notification = frappe.get_doc(
            {
                "doctype": "Drive Notification",
                "to_user": RECIPIENT,
                "from_user": OTHER_USER,
                "message": "A file was shared with you",
                "read": 0,
            }
        ).insert(ignore_permissions=True)

    def test_recipient_can_mark_own_notification_as_read(self):
        with self.set_user(RECIPIENT):
            mark_as_read(name=self.notification.name)

        self.assertTrue(frappe.db.get_value("Drive Notification", self.notification.name, "read"))

    def test_other_user_cannot_mark_notification_as_read(self):
        with self.set_user(OTHER_USER):
            mark_as_read(name=self.notification.name)

        self.assertFalse(frappe.db.get_value("Drive Notification", self.notification.name, "read"))

    def test_mark_all_only_touches_own_notifications(self):
        with self.set_user(OTHER_USER):
            mark_as_read(all=True)

        self.assertFalse(frappe.db.get_value("Drive Notification", self.notification.name, "read"))
