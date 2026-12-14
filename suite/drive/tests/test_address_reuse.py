# //// Neoffice — added file (no upstream equivalent): an address used again, neoffice-maintenance#4091.
"""The Drive gives its rights to an e-mail address: an account made with a deleted one's gets none of them."""

from __future__ import annotations

from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase

from suite.drive._core.access import effective_role, grant
from suite.drive._core.principals import Principals
from suite.drive._core.roles import EDIT, MANAGE, NONE, READ
from suite.drive._core.roots import personal_root_for
from suite.drive.framework import principals_for_principal


class TestAnAddressUsedAgain(IntegrationTestCase):
    def setUp(self) -> None:
        super().setUp()
        frappe.set_user("Administrator")
        self.addCleanup(frappe.db.rollback)
        tag = uuid4().hex[:8]
        self.email = f"drive-reuse-{tag}@example.com"
        self.colleague = f"drive-reuse-colleague-{tag}@example.com"

    def _account(self, email: str):
        return frappe.get_doc(
            {"doctype": "User", "email": email, "first_name": "Reuse", "send_welcome_email": 0}
        ).insert(ignore_permissions=True)

    def _folder(self, root: str, title: str):
        return frappe.get_doc(
            {
                "doctype": "Drive Node",
                "title": title,
                "parent_node": root,
                "root": root,
                "path": "",
                "kind": "folder",
                "state": "Active",
                "size": 0,
                "is_template": 0,
            }
        ).insert(ignore_permissions=True)

    def _a_former_holder(self):
        """An account with a folder of its own, and one of a colleague's shared with it."""
        self._account(self.colleague)
        self._account(self.email)
        own = self._folder(personal_root_for(self.email), "Theirs")
        shared = self._folder(personal_root_for(self.colleague), "Shared with them")
        frappe.get_doc(
            {"doctype": "Drive Grant", "node": shared.name, "principal": self.email, "role": EDIT}
        ).insert(ignore_permissions=True)
        self.assertEqual(self._role(own), MANAGE)
        self.assertEqual(self._role(shared), EDIT)
        return own, shared

    def _role(self, node) -> int:
        return effective_role(node, principals_for_principal(self.email))

    def _assert_the_new_account_starts_from_nothing(self, own, shared) -> None:
        self.assertEqual(self._role(own), NONE)
        self.assertEqual(self._role(shared), NONE)
        # their documents stay, and the new account has a home of its own
        self.assertTrue(frappe.db.exists("Drive Node", own.name))
        home = personal_root_for(self.email)
        self.assertNotEqual(home, own.root)
        self.assertEqual(self._role(frappe.get_doc("Drive Node", home)), MANAGE)

    def test_a_deleted_account_leaves_no_right_to_its_address(self):
        own, shared = self._a_former_holder()
        frappe.delete_doc("User", self.email, ignore_permissions=True)
        self.assertFalse(frappe.db.exists("Drive Grant", {"principal": self.email}))
        self._account(self.email)
        self._assert_the_new_account_starts_from_nothing(own, shared)
        # the colleague keeps their own folder
        self.assertEqual(effective_role(shared, principals_for_principal(self.colleague)), MANAGE)

    def _share_with_everyone(self, node) -> None:
        admin = Principals("Administrator", ("Administrator",), (), is_admin=True, is_system=True)
        grant(node.name, "$GENERAL", READ, admin)

    def test_sharing_what_they_left_writes_no_right_back_for_their_address(self):
        own, shared = self._a_former_holder()
        frappe.delete_doc("User", self.email, ignore_permissions=True)
        self._share_with_everyone(own)  # deleted and not made again: the share still works
        self.assertFalse(frappe.db.exists("Drive Grant", {"principal": self.email}))

        self._account(self.email)
        later = self._folder(own.root, "Theirs too")
        self._share_with_everyone(later)
        self.assertFalse(frappe.db.exists("Drive Grant", {"node": later.name, "principal": self.email}))
        self.assertEqual(self._role(later), READ)  # what everyone got, nothing more

    def test_a_new_account_drops_what_a_deletion_before_this_rule_left(self):
        own, shared = self._a_former_holder()
        with patch("suite.drive._core.roots.revoke_user_grants"):
            frappe.delete_doc("User", self.email, ignore_permissions=True)
        self.assertTrue(frappe.db.exists("Drive Grant", {"principal": self.email}))
        self._account(self.email)
        self._assert_the_new_account_starts_from_nothing(own, shared)
