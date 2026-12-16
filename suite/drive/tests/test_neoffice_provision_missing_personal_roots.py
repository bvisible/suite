# //// Neoffice — added file (no upstream equivalent): the patch that gives older accounts their Drive folder.
from __future__ import annotations

from unittest import TestCase
from unittest.mock import call, patch

import frappe
from frappe.tests import IntegrationTestCase

from suite.drive.patches import neoffice_provision_missing_personal_roots as folders
from suite.drive.tests.fixtures import ensure_rootless_user, ensure_user


class TestMissingPersonalRoots(IntegrationTestCase):
    older = "drive-predates@example.com"
    newer = "drive-arrived-after@example.com"

    def test_only_the_accounts_without_a_folder_get_one(self) -> None:
        ensure_rootless_user(self.older)
        ensure_user(self.newer)
        folders.provision_personal_root(self.newer)

        with patch.object(folders, "provision_personal_root") as provision:
            folders.execute()

        self.assertIn(call(self.older), provision.call_args_list)
        self.assertNotIn(call(self.newer), provision.call_args_list)
        self.assertNotIn(call("Administrator"), provision.call_args_list)
        self.assertNotIn(call("Guest"), provision.call_args_list)


class TestOneRefusalDoesNotStopTheRest(TestCase):
    """The patch runs in `bench migrate`: an account it cannot serve must not stop the instance's update."""

    def run_patch(self, refusal: Exception):
        served: list[str] = []

        def provision(user: str) -> None:
            if user == "broken@example.com":
                raise refusal
            served.append(user)

        with (
            patch.object(folders, "frappe") as site,
            patch.object(folders, "provision_personal_root", provision),
        ):
            site.QueryDeadlockError = frappe.QueryDeadlockError
            site.QueryTimeoutError = frappe.QueryTimeoutError
            site.db.sql.return_value = (("broken@example.com",), ("fine@example.com",))
            folders.execute()
        return served, site.log_error

    def test_the_others_are_served_and_the_refusal_is_logged(self) -> None:
        served, logged = self.run_patch(ValueError("no folder for this one"))

        self.assertEqual(served, ["fine@example.com"])
        self.assertEqual(logged.call_count, 1)
        self.assertIn("broken@example.com", str(logged.call_args))

    def test_a_database_that_gave_up_still_stops_the_migration(self) -> None:
        # A deadlock has rolled the whole transaction back: going on would commit a half-done patch.
        with self.assertRaises(frappe.QueryDeadlockError):
            self.run_patch(frappe.QueryDeadlockError("deadlock"))
