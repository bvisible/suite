# //// Neoffice — added file (no upstream equivalent): the activation and suspension of an account by an app of ours
# //// that checked its own caller (`account_change_vouched_by`, see `suite_core/administration.py`).
"""An app of ours that checked its caller's right may activate or suspend an account, and nothing more.

The guard upstream asks every change of `User.enabled` to come from a Suite Admin, wherever the save starts. The people
who manage the crews of a site or give an employee an account are HR or accounting managers: they are not Suite Admins
and must not become ones. The app that checked their right names itself in `flags.account_change_vouched_by`; the
guard then skips the "caller is a Suite Admin" test and nothing else. Every test plays the caller as an account made
here, with the roles of a real job, never as Administrator.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.tests.roles import as_role

from suite.suite_core.administration import guard_user_change
from suite.tests.utils import ensure_user

VOUCHED = "account_change_vouched_by"
JOBS = ("HR Manager", "Accounts Manager")


def _make_role(role: str) -> None:
    if not frappe.db.exists("Role", role):
        frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)


class TestAccountChangeVouchedByTheApp(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = "vouch-admin@example.test"
        self.crew = "vouch-crew@example.test"
        self.clerks = {job: f"vouch-{job.lower().replace(' ', '-')}@example.test" for job in JOBS}
        # The cloud is not configured on a test site; the enabling asks the mail account only where it is.
        self.enterContext(patch("suite.suite_core.utils.is_suite_cloud_configured", return_value=False))
        with self.set_user("Administrator"):
            for job, email in self.clerks.items():
                _make_role(job)
                ensure_user(email)
                frappe.get_doc("User", email).add_roles(job)
            ensure_user(self.admin)
            frappe.get_doc("User", self.admin).add_roles("Suite Admin")
            ensure_user(self.crew)
            frappe.db.set_value("User", self.crew, "enabled", 0)
        frappe.local.request_cache.clear()

    def _save_as(self, email, target, *, vouched=True, enabled=None, add_role=None):
        doc = frappe.get_doc("User", target)
        if enabled is not None:
            doc.enabled = int(enabled)
        if add_role:
            doc.append("roles", {"role": add_role})
        doc.flags.ignore_permissions = True
        if vouched:
            doc.flags[VOUCHED] = "tests.test_user_access_change"
        with as_role(email):
            doc.save()

    def test_without_the_flag_a_manager_who_is_no_suite_admin_stays_refused(self):
        for job, email in self.clerks.items():
            with self.subTest(job=job):
                self.assertRaises(
                    frappe.PermissionError, self._save_as, email, self.crew, vouched=False, enabled=True
                )
                self.assertEqual(frappe.db.get_value("User", self.crew, "enabled"), 0)

    def test_with_the_flag_a_manager_who_is_no_suite_admin_activates_then_suspends(self):
        root = {"user": self.crew, "kind": "Personal"}
        for job, email in self.clerks.items():
            with self.subTest(job=job):
                self._save_as(email, self.crew, enabled=True)
                self.assertEqual(frappe.db.get_value("User", self.crew, "enabled"), 1)
                self.assertEqual(frappe.db.get_value("Drive Root", root, "state"), "Active")
                self._save_as(email, self.crew, enabled=False)
                self.assertEqual(frappe.db.get_value("User", self.crew, "enabled"), 0)
                self.assertEqual(frappe.db.get_value("Drive Root", root, "state"), "Archived")

    def test_a_manager_who_is_no_suite_admin_still_creates_an_account_without_the_flag(self):
        for job, email in self.clerks.items():
            with self.subTest(job=job), as_role(email):
                new = frappe.get_doc(
                    {
                        "doctype": "User",
                        "email": f"vouch-new-{job.lower().replace(' ', '-')}@example.test",
                        "first_name": "New",
                        "send_welcome_email": 0,
                    }
                )
                new.flags.ignore_permissions = True
                new.insert()
                self.assertEqual(frappe.db.get_value("User", new.name, "enabled"), 1)

    def test_the_change_is_written_to_the_admin_log_with_the_app_that_vouched(self):
        email = self.clerks["HR Manager"]
        with patch("suite.suite_core.audit.record") as record:
            self._save_as(email, self.crew, enabled=True)
        record.assert_any_call("users.access_change_vouched", self.crew, "tests.test_user_access_change")

    def test_the_flag_never_lets_the_last_active_admin_be_suspended(self):
        frappe.db.delete("Has Role", {"role": "Suite Admin", "parent": ["!=", self.admin]})
        frappe.db.set_value("User", self.admin, "enabled", 1)
        self.assertRaisesRegex(
            frappe.ValidationError,
            "last active Admin",
            self._save_as,
            self.clerks["HR Manager"],
            self.admin,
            enabled=False,
        )

    def test_the_flag_never_lets_a_manager_suspend_their_own_account(self):
        email = self.clerks["Accounts Manager"]
        self.assertRaisesRegex(
            frappe.ValidationError, "your own account", self._save_as, email, email, enabled=False
        )
        self.assertEqual(frappe.db.get_value("User", email, "enabled"), 1)

    def test_the_flag_never_gives_the_suite_admin_role(self):
        self.assertRaises(
            frappe.PermissionError,
            self._save_as,
            self.clerks["HR Manager"],
            self.crew,
            add_role="Suite Admin",
        )
        self.assertFalse(frappe.db.exists("Has Role", {"parent": self.crew, "role": "Suite Admin"}))

    def test_the_flag_never_changes_a_recovery_account(self):
        for target in ("Administrator", "Guest"):
            with self.subTest(target=target), as_role(self.clerks["HR Manager"]):
                self.assertRaises(
                    frappe.PermissionError, guard_user_change, target, enabled=False, vouched_by="tests"
                )

    def test_a_document_that_comes_from_a_request_cannot_carry_the_flag(self):
        doc = frappe.get_doc(
            {"doctype": "User", "email": "vouch-web@example.test", "flags": {VOUCHED: "web"}}
        )
        self.assertIsNone(doc.flags.get(VOUCHED))
        existing = frappe.get_doc("User", self.crew)
        existing.update({"flags": {VOUCHED: "web"}})
        self.assertIsNone(existing.flags.get(VOUCHED))
