# //// Neoffice — added file (no upstream equivalent): see restore_md5_content_hash.py (neoffice-maintenance#3870).
from __future__ import annotations

import hashlib
import os
from unittest import mock

import frappe
from frappe.core.doctype.file.utils import get_content_hash
from frappe.tests import IntegrationTestCase

from suite.suite_core.patches import restore_md5_content_hash as patch

MARK = "zz3870-"


class TestRestoreMd5ContentHash(IntegrationTestCase):
    def setUp(self):
        self.addCleanup(self.drop)
        self.drop()

    def drop(self):
        frappe.db.delete("File", {"name": ("like", f"{MARK}%")})
        for folder in ("private", "public"):
            files = frappe.get_site_path(folder, "files")
            for name in os.listdir(files):
                if name.startswith(MARK):
                    os.remove(os.path.join(files, name))
        frappe.db.commit()

    def a_file(
        self, name: str, content: bytes | None, is_private: int = 1, sums: dict[str, str] | None = None
    ):
        """A file on the disk (none when `content` is None) and the rows that name it, each with its sum: `row: sum`."""
        if content is not None:
            with open(
                frappe.get_site_path("private" if is_private else "public", "files", MARK + name), "wb"
            ) as f:
                f.write(content)
        for row, value in (sums or {"a": hashlib.sha256(content or b"").hexdigest()}).items():
            frappe.get_doc(
                {
                    "doctype": "File",
                    "name": f"{MARK}{name}-{row}",
                    "file_name": MARK + name,
                    "file_url": f"{'/private' if is_private else ''}/files/{MARK}{name}",
                    "is_private": is_private,
                    "content_hash": value,
                    "creation": "2026-01-01 00:00:00",
                    "modified": "2026-01-01 00:00:00",
                }
            ).db_insert()

    def sum_of(self, row: str) -> str | None:
        return frappe.db.get_value("File", MARK + row, "content_hash")

    def repair(self, **kwargs) -> dict:
        """Only the test's files: what else the site holds is not this test's to change."""
        every = patch._rows_by_address
        with mock.patch.object(
            patch,
            "_rows_by_address",
            side_effect=lambda after: [row for row in every(after) if MARK in row[0]],
        ):
            return patch.repair(**kwargs)

    def test_every_row_of_a_file_gets_the_md5_frappe_compares(self):
        document, other = b"one document", b"the same name with a capital"
        self.a_file(
            "shared.pdf",
            document,
            sums={"a": hashlib.sha256(document).hexdigest(), "b": get_content_hash(document)},
        )
        self.a_file("Shared.pdf", other, sums={"c": hashlib.sha256(other).hexdigest()})
        self.a_file("public.png", b"a picture", is_private=0)
        self.a_file("marked.txt", b"back on the disk", sums={"a": patch.LEGACY_MARK})
        self.assertEqual(self.repair(), {"repaired": 4, "missing": 0, "left": False})
        for row, content in (
            ("shared.pdf-a", document),
            ("shared.pdf-b", document),
            ("Shared.pdf-c", other),
            ("public.png-a", b"a picture"),
            ("marked.txt-a", b"back on the disk"),
        ):
            with self.subTest(row):
                self.assertEqual(self.sum_of(row), get_content_hash(content))
        self.assertEqual(
            str(frappe.db.get_value("File", f"{MARK}shared.pdf-a", "modified")),
            "2026-01-01 00:00:00",
            "nobody edited it",
        )
        self.assertEqual(self.repair()["repaired"], 0, "a second run finds nothing to do")

    def test_a_file_that_is_not_on_the_disk_keeps_what_it_has(self):
        self.a_file("gone.pdf", None, sums={"a": "a" * 64})
        self.assertEqual(self.repair(), {"repaired": 0, "missing": 1, "left": False})
        self.assertEqual(self.sum_of("gone.pdf-a"), "a" * 64)

    def test_an_address_never_leaves_the_files_folder(self):
        self.assertIsNone(patch._md5_of("/private/files/../../site_config.json"))
        self.assertIsNone(patch._md5_of("https://example.com/private/files/a.pdf"))

    def test_a_site_with_more_than_the_time_given_ends_in_the_background(self):
        self.a_file("1.txt", b"one")
        self.a_file("2.txt", b"two")
        with mock.patch.object(patch.frappe, "enqueue") as enqueue:
            self.assertEqual(self.repair(budget=-1), {"repaired": 1, "missing": 0, "left": True})
        after = enqueue.call_args.kwargs["after"]
        self.assertEqual(after, f"/private/files/{MARK}1.txt")
        self.assertEqual(self.repair(after=after), {"repaired": 1, "missing": 0, "left": False})
        self.assertEqual(self.sum_of("1.txt-a"), get_content_hash(b"one"))
        self.assertEqual(self.sum_of("2.txt-a"), get_content_hash(b"two"))
