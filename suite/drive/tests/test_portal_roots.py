# //// Neoffice — added file (no upstream equivalent): what Drive answers to an account that keeps its own files
# //// and may not read the common folder (a portal account).
from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from suite.drive._core.errors import DriveNotFound
from suite.drive._core.principals import Principals
from suite.drive._core.roots import discover

OWN = "own-folder"
COMMON = "common-folder"


def refusing(closed: str):
    def require(node, need, principals):
        if node.name == closed:
            raise DriveNotFound(f"Drive node {closed} was not found")

    return require


@patch("suite.drive._core.access.require")
@patch("suite.drive._core.roots.validate_root_pair")
@patch("suite.drive._core.roots.frappe.db.sql")
class TestPortalRootDiscovery(UnitTestCase):
    principals = Principals("client@example.com", ("client@example.com",), ("$PUBLIC",))

    def rows(self, sql, pair):
        sql.return_value = [
            frappe._dict(node=OWN, kind="Personal", title="My files"),
            frappe._dict(node=COMMON, kind="Shared", title="Organization files"),
        ]
        pair.side_effect = lambda node: frappe._dict(node=frappe._dict(name=node))

    def test_a_closed_common_folder_leaves_the_own_files(self, sql, pair, require):
        self.rows(sql, pair)
        require.side_effect = refusing(COMMON)

        self.assertEqual(
            discover(self.principals),
            {"personal": {"node": OWN, "title": "My files"}, "organization": None},
        )

    def test_a_refused_own_folder_still_ends_the_answer(self, sql, pair, require):
        self.rows(sql, pair)
        require.side_effect = refusing(OWN)

        with self.assertRaises(DriveNotFound):
            discover(self.principals)
