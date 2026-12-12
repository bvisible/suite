# //// Neoffice — added file (no upstream equivalent): tests of `unlink_content_files_outside_the_tree`.
from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from suite.drive.patches.build.tests import legacy_schema
from suite.drive.patches.unlink_content_files_outside_the_tree import execute

PREFIX = "unlinktest_"
DOCTYPE = "Writer Document"


def file_row(name: str, **columns) -> str:
    return legacy_schema.insert_row("File", PREFIX + name, file_name=PREFIX + name, **columns)


class UnlinkContentFilesOutsideTheTree(IntegrationTestCase):
    """A document whose File sits outside Drive's tree stops Build; cutting its link lets Build adopt it."""

    def setUp(self) -> None:
        schema = legacy_schema.install()
        self.addCleanup(schema.remove)
        self.addCleanup(self._delete_rows)
        self.created_roots = [name for name in ("Drive", "Users") if self._make_root(name)]
        self.addCleanup(self._delete_roots)

    def _make_root(self, name: str) -> bool:
        if frappe.db.exists("File", name):
            return False
        legacy_schema.insert_row("File", name, file_name=name, is_folder=1)
        return True

    def _delete_roots(self) -> None:
        for name in self.created_roots:
            frappe.db.delete("File", {"name": name})

    def _delete_rows(self) -> None:
        frappe.db.sql("DELETE FROM `tabFile` WHERE `name` LIKE %s", (PREFIX + "%",))

    def _linked(self, name: str) -> bool:
        return bool(frappe.db.get_value("File", PREFIX + name, "content_docname"))

    def test_a_document_under_a_top_level_folder_that_is_not_drives_loses_its_link(self) -> None:
        file_row("projects", is_folder=1)
        file_row("project", is_folder=1, folder=PREFIX + "projects")
        file_row("doc", folder=PREFIX + "project", content_doctype=DOCTYPE, content_docname="doc-a")

        unlinked = execute()

        self.assertEqual(unlinked, [(DOCTYPE, "doc-a", PREFIX + "doc")])
        self.assertFalse(self._linked("doc"))

    def test_a_document_under_a_drive_root_keeps_its_link(self) -> None:
        file_row("inside", folder="Drive", content_doctype=DOCTYPE, content_docname="doc-b")
        file_row("users-folder", is_folder=1, folder="Users")
        file_row(
            "inside-users", folder=PREFIX + "users-folder", content_doctype=DOCTYPE, content_docname="doc-c"
        )

        self.assertEqual(execute(), [])
        self.assertTrue(self._linked("inside"))
        self.assertTrue(self._linked("inside-users"))

    def test_a_dangling_chain_is_left_to_builds_own_report(self) -> None:
        file_row("lost", folder=PREFIX + "no-such-folder", content_doctype=DOCTYPE, content_docname="doc-d")

        self.assertEqual(execute(), [])
        self.assertTrue(self._linked("lost"))

    def test_a_removed_row_is_left_alone(self) -> None:
        file_row("top", is_folder=1)
        file_row(
            "gone", folder=PREFIX + "top", content_doctype=DOCTYPE, content_docname="doc-e", status="Removed"
        )

        self.assertEqual(execute(), [])
        self.assertTrue(self._linked("gone"))

    def test_a_second_run_changes_nothing(self) -> None:
        file_row("top2", is_folder=1)
        file_row("doc2", folder=PREFIX + "top2", content_doctype=DOCTYPE, content_docname="doc-f")
        execute()

        self.assertEqual(execute(), [])
