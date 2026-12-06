# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import re
from typing import ClassVar
from unittest.mock import patch

import frappe
from frappe.email.email_body import get_formatted_html  # //// Neoffice — see TestDriveEmailsAreContentOf…
from frappe.tests import IntegrationTestCase, UnitTestCase
from frappe.utils.jinja import get_email_from_template  # //// Neoffice — idem
from lxml import html as lxml_html  # //// Neoffice — idem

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
    # //// Neoffice — no `drive_logo_inline_images` patch any more: the e-mail has no Drive logo (#3877).
    @patch("suite.suite_core.suite_email.is_suite_cloud_configured", return_value=False)
    @patch("suite.suite_core.suite_email.frappe.sendmail")
    def test_send_share_email_queues_email(self, sendmail, _configured):
        send_share_email("user@example.com", "Ana", "file", "report.pdf", "/drive/file-1")

        sendmail.assert_called_once()
        self.assertNotIn("now", sendmail.call_args.kwargs)
        self.assertEqual(
            sendmail.call_args.kwargs["args"]["message"], 'Ana shared a file with you: "report.pdf"'
        )
        self.assertTrue(sendmail.call_args.kwargs["args"]["link"].endswith("/drive/file-1"))


# //// Neoffice — added tests (no upstream equivalent): the Drive's e-mails are the CONTENT of the site's one e-mail
# //// design, never a second design inside it. They were whole cards (their own grey page, a table fixed at 600 px, their
# //// own logo and footer) put inside the site's envelope: two frames one in the other, and on a phone the inner 600 px
# //// cut the text and the button off (neoffice-maintenance#3877).
# A phone is 320 px wide at the least, and the site's envelope keeps about 90 px of margin on each side of its content.
PHONE_SAFE_WIDTH = 200
TAP_TARGET = 44  # px: the smallest height a finger hits reliably (Apple, Material)
WIDTH_ATTRIBUTE = re.compile(r"^\s*(\d+)\s*(?:px)?\s*$")
WIDTH_IN_STYLE = re.compile(r"(?:^|;)\s*(?:min-|max-)?width\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)
DOCUMENT_TAG = re.compile(r"<\s*(?:html|head|body)\b|<!doctype", re.IGNORECASE)


def wide_elements(markup: str, limit: int = PHONE_SAFE_WIDTH) -> int:
    """How many elements of `markup` fix a width, in pixels, wider than `limit`."""

    count = 0
    for element in lxml_html.document_fromstring(markup).iter():
        if not isinstance(element.tag, str):  # a comment, the mail clients' conditional blocks included
            continue
        widths = [float(m) for m in WIDTH_IN_STYLE.findall(element.get("style") or "")]
        attribute = WIDTH_ATTRIBUTE.match(element.get("width") or "")
        if attribute:
            widths.append(float(attribute.group(1)))
        if widths and max(widths) > limit:
            count += 1
    return count


def render_drive_share(item_name: str = "report.pdf") -> str:
    """The share e-mail's body as `frappe.sendmail` renders it, from what `send_share_email` hands it."""

    with (
        patch("suite.suite_core.suite_email.is_suite_cloud_configured", return_value=False),
        patch("suite.suite_core.suite_email.frappe.sendmail") as sendmail,
    ):
        send_share_email("user@example.com", "Ana", "file", item_name, "/drive/file-1")
    kwargs = sendmail.call_args.kwargs
    return get_email_from_template(kwargs["template"], kwargs["args"])[0]


class TestDriveEmailsAreContentOfTheSitesEnvelope(IntegrationTestCase):
    INVITATION: ClassVar[dict[str, str]] = {
        "invite_link": "https://example.com/drive/invite",
        "user": "ana@example.com",
    }

    def bodies(self):
        return {
            "share": render_drive_share(),
            "invitation": get_email_from_template("drive_invitation", self.INVITATION)[0],
            "invitation to a team": get_email_from_template(
                "drive_invitation", {**self.INVITATION, "team_name": "Accounts"}
            )[0],
        }

    def test_a_drive_email_is_a_fragment_not_a_document(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                self.assertIsNone(DOCUMENT_TAG.search(body), "the envelope of the site is the only document")

    def test_a_drive_email_has_no_page_nor_header_nor_footer_of_its_own(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                self.assertNotIn("embed=", body, "a second logo: the envelope shows the company's")
                self.assertNotIn("#f3f3f3", body, "a second grey page inside the envelope's white card")
                self.assertNotIn("This email was sent by Neoffice", body, "a second footer")

    def test_a_drive_email_fixes_no_width_a_phone_cannot_hold(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                self.assertEqual(wide_elements(body), 0, "a fixed width wider than a phone's content area")

    def test_inside_the_envelope_a_drive_email_adds_no_fixed_width(self):
        envelope_alone = wide_elements(get_formatted_html("Subject", "<p>Hello</p>"))
        for name, body in self.bodies().items():
            with self.subTest(name):
                email = get_formatted_html("Subject", body)
                self.assertEqual(wide_elements(email), envelope_alone)
                self.assertEqual(
                    len(re.findall(r"<html\b", email, re.IGNORECASE)), 1, "one envelope, one document"
                )

    def test_the_button_is_a_tap_target_and_is_read_on_a_phone(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                (button,) = lxml_html.document_fromstring(body).xpath(
                    "//a[@href][contains(@style, 'padding')]"
                )
                style = dict(
                    (k.strip().lower(), v.strip())
                    for k, _, v in (part.partition(":") for part in button.get("style").split(";") if part)
                )
                padding = float(re.match(r"[\d.]+", style["padding"]).group())
                line_height = float(re.match(r"[\d.]+", style["line-height"]).group())
                self.assertGreaterEqual(2 * padding + line_height, TAP_TARGET)
                self.assertGreaterEqual(float(re.match(r"[\d.]+", style["font-size"]).group()), 15)

    def test_a_name_chosen_by_the_sharer_is_text_in_the_email_not_markup(self):
        body = render_drive_share('<a href="https://example.org">Open</a> & "more"')
        self.assertNotIn('<a href="https://example.org">', body)
        self.assertIn("&lt;a href=", body)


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
