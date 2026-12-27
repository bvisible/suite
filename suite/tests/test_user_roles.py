# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt
"""Suite's roles open Suite's apps, not Desk: Desk comes only from a role that grants it itself."""

# //// Neoffice — upstream (bf44ba605a, 17.12.2026) gives both Suite roles Desk access, and says the contrary of these
# //// tests. A shop's customers sign up on the site of the staff: see suite/utils/user.py::assign_role.

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase

from suite.utils.user import assign_role


def new_user(*roles: str) -> frappe.model.document.Document:
    user = frappe.new_doc("User")
    user.email = f"user-roles-{uuid4().hex[:8]}@example.com"
    user.first_name = "User Roles Test"
    for role in roles:
        user.append("roles", {"role": role})
    return user


class TestDeskAccess(IntegrationTestCase):
    # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
    def test_new_user_is_a_suite_user_without_desk_access(self):
        user = new_user().insert(ignore_permissions=True)

        self.assertIn("Suite User", frappe.get_roles(user.name))
        # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
        self.assertEqual(user.user_type, "Website User")

    def test_new_website_user_stays_one_without_the_suite_role(self):
        user = new_user()
        user.user_type = "Website User"
        user.insert(ignore_permissions=True)

        self.assertNotIn("Suite User", frappe.get_roles(user.name))
        self.assertEqual(user.user_type, "Website User")

    # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
    def test_suite_admin_has_no_desk_access(self):
        user = new_user("Suite Admin").insert(ignore_permissions=True)

        # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
        self.assertEqual(user.user_type, "Website User")

    def test_system_manager_has_desk_access(self):
        user = new_user("System Manager").insert(ignore_permissions=True)

        self.assertEqual(user.user_type, "System User")

    # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
    def test_role_created_on_the_fly_has_no_desk_access(self):
        role = f"Fresh Role {uuid4().hex[:8]}"

        assign_role(new_user(), role)

        # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
        self.assertEqual(frappe.db.get_value("Role", role, "desk_access"), 0)
