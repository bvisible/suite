# //// Neoffice — added file (no upstream equivalent): the requests of Neodesk, the application of our customers' computers.
"""The methods Neodesk calls, and the HTTP verb it calls each of them with.

Neodesk is installed on people's computers. When the server stops taking a verb, every installed version loses that part
at once, without a word, until each person has a new one: upstream's 58da3aa02 left `get_user_info` to POST, Neodesk
asks it with a GET, and its Calendar part was gone from 13 to 23.12.2026.

A line that fails here after a merge: put the verb back on the method, marked `//// Neoffice`. A line goes when no
installed Neodesk makes the request any more, not when its source stops making it.
"""

from __future__ import annotations

import frappe
from frappe.tests import UnitTestCase

REQUESTS = {
    "GET": (
        "/api/method/suite.mail.api.account.get_user_info",
        "/api/method/suite.calendar.api.get_calendars",
        "/api/method/suite.calendar.api.get_calendar_events",
        "/api/method/suite.calendar.feed.get_calendar_feed",
        "/api/method/suite.drive.wopi.craft.get_craft_editor_config",
    ),
    "POST": (
        # From 1.5.4 on, for the window; the popover of the menu bar still asks with a GET, which makes nothing.
        "/api/method/suite.mail.api.account.get_user_info",
        "/api/method/suite.mail.events.ensure_personal_mail_account",
        "/api/method/suite.calendar.local.ensure_local_calendar_account",
        "/api/method/suite.calendar.doctype.calendar.calendar.set_calendar_visibility",
        "/api/method/suite.calendar.doctype.calendar_event.calendar_event.add_calendar_event",
        "/api/method/suite.calendar.doctype.calendar_event.calendar_event.delete_calendar_events",
        "/api/method/suite.calendar.api.edit_calendar_event",
        "/api/method/suite.calendar.feed.enable_calendar_feed",
        "/api/method/suite.calendar.feed.disable_calendar_feed",
        "/api/method/suite.calendar.feed.regenerate_calendar_feed",
        "/api/method/suite.drive.api.sync.dav_path",
        "/api/method/suite.drive.api.sync.register_device",
        "/api/method/suite.drive.api.sync.revoke_device",
        "/api/method/suite.drive.wopi.craft.get_craft_editor_config",
        "/api/method/suite.drive.wopi.craft.save_copy",
        "/api/method/suite.drive.wopi.editor.create_office_file",
    ),
}


class TestNeodeskRequests(UnitTestCase):
    def test_the_server_takes_every_request_of_neodesk(self):
        for verb, paths in REQUESTS.items():
            for path in paths:
                with self.subTest(request=f"{verb} {path}"):
                    method = frappe.get_attr(path.removeprefix("/api/method/"))
                    self.assertIn(verb, frappe.allowed_http_methods_for_whitelisted_func[method])
