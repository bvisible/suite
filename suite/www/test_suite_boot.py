# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import unittest
from unittest import mock

from suite.www import suite as www


class SuiteBoot(unittest.TestCase):
    def setUp(self):
        self.frappe = self.enterContext(mock.patch("suite.www.suite.frappe"))
        self.frappe.session.user = "alice@example.com"
        self.frappe.local.site = "test.localhost"
        self.frappe.get_system_settings.return_value = 0
        self.frappe.conf.get.side_effect = lambda key, default=None: default
        self.frappe.conf.developer_mode = 0
        self.frappe._dict.side_effect = lambda d: d
        self.enterContext(mock.patch("suite.www.suite.get_max_file_size", return_value=1024 * 1024 * 1024))

        self.get_onboarding_state = self.enterContext(
            mock.patch(
                "suite.www.suite.get_onboarding_state",
                return_value={"is_onboarded": True, "can_onboard": True},
            )
        )
        # //// Neoffice — get_boot carries the reader's catalog: stubbed, the real one reads the site.
        self.reader_translations = self.enterContext(
            mock.patch("suite.www.suite.reader_translations", return_value={"Favorites": "Favoris"})
        )
        self.get_workspace = self.enterContext(
            mock.patch(
                "suite.www.suite.get_workspace",
                return_value={"workspace_name": "Acme", "workspace_logo": "/files/logo.png"},
            )
        )
        self.public_links_allowed = self.enterContext(
            mock.patch("suite.www.suite.public_links_allowed", return_value=True)
        )
        self.enterContext(mock.patch("suite.www.suite.get_week_start", return_value="Monday"))
        self.roots = {"personal": {"node": "root-1", "title": "My files"}, "organization": None}
        self.root_locations = self.enterContext(
            mock.patch("suite.www.suite.drive.root_locations", return_value=self.roots)
        )

    def test_logged_in_boot_shape(self):
        boot = www.get_boot()
        self.assertEqual(boot["suite_workspace_name"], "Acme")
        self.assertEqual(boot["suite_workspace_logo"], "/files/logo.png")
        self.assertEqual(boot["site_name"], "test.localhost")
        self.assertEqual(boot["socketio_port"], 9000)
        self.assertEqual(boot["push_relay_server_url"], "")
        self.assertIs(boot["disable_slides_service_worker"], False)
        self.assertEqual(boot["max_file_size"], 1024 * 1024 * 1024)
        self.assertEqual(boot["drive_roots"], self.roots)
        self.assertIs(boot["suite_allow_public_links"], True)
        self.assertNotIn("suite_flip_shell", boot)
        self.assertNotIn("suite_flip_files", boot)

    def test_a_workspace_without_public_links_tells_its_signed_in_page(self):
        self.public_links_allowed.return_value = False
        self.assertIs(www.get_boot()["suite_allow_public_links"], False)

    def test_kill_switch_reaches_the_boot(self):
        self.frappe.conf.get.side_effect = lambda key, default=None: (
            1 if key == "disable_slides_service_worker" else default
        )
        self.assertIs(www.get_boot()["disable_slides_service_worker"], True)

    def test_guest_boot_is_redacted(self):
        self.frappe.session.user = "Guest"
        boot = www.get_boot()
        self.assertIs(boot["suite_is_onboarded"], False)
        self.assertIs(boot["suite_can_onboard"], False)
        self.assertEqual(boot["suite_workspace_name"], "")
        self.assertEqual(boot["suite_workspace_logo"], "")
        self.assertIsNone(boot["drive_roots"])
        self.assertIs(boot["suite_allow_public_links"], False)
        self.get_onboarding_state.assert_not_called()
        self.public_links_allowed.assert_not_called()
        self.get_workspace.assert_not_called()
        self.root_locations.assert_not_called()

    def test_a_guest_page_follows_the_readers_system_theme(self):
        self.frappe.session.user = "Guest"
        self.assertEqual(www.get_desk_theme(), "Automatic")

    # //// Neoffice — added tests: the page's boot carries the reader's catalog, so every route of the SPA
    # //// and the Neoffice cockpit read French from the first paint (maintenance#1194). A guest gets it too:
    # //// a shared link or a meeting room is read in the site's language.
    def test_the_boot_carries_the_readers_catalog(self):
        self.assertEqual(www.get_boot()["translatedMessages"], {"Favorites": "Favoris"})

    def test_a_guest_boot_carries_the_sites_catalog(self):
        self.frappe.session.user = "Guest"
        self.assertEqual(www.get_boot()["translatedMessages"], {"Favorites": "Favoris"})
        self.reader_translations.assert_called_once_with()

    # //// Neoffice — added tests: the calendar's week starts on the site's first day of the week, which the
    # //// page's boot carries (window.first_day_of_the_week, read by frontend/neoffice-calendar-i18n.ts, #1346).
    def test_the_boot_carries_the_sites_first_day_of_the_week(self):
        # //// Neoffice — upstream reads it itself since the merge of 27.12.2026 (`get_week_start`, mocked in setUp)
        self.assertEqual(www.get_boot()["first_day_of_the_week"], "Monday")
