# //// Neoffice — added file (no upstream equivalent): what a save from the Drive's editors does to the bytes ////
"""A save from the Drive's online editor writes the document's name, never into bytes another name shares.

A file of the Drive's tree may be a second name (a hard link) of a file the site keeps elsewhere. Saving the
document in the editor must leave that other file as it was.
"""

import os
import stat
import unittest
from pathlib import Path
from shutil import rmtree

import frappe

from suite.drive.utils.files import FileManager
from suite.drive.wopi.endpoints import write_file_content


class TestWopiSaveKeepsTheOtherName(unittest.TestCase):
    def setUp(self):
        if FileManager().s3_enabled:
            self.skipTest("two names of the same bytes exist on a local disk only")
        name = f"wopi-save-{frappe.generate_hash(length=10)}"
        self.folder = Path(frappe.get_site_path("private", "files", name))
        self.folder.mkdir(parents=True)
        self.addCleanup(rmtree, self.folder, ignore_errors=True)
        self.entry = self.folder / "entry.docx"
        self.document = frappe._dict(file_url=f"/private/files/{name}/entry.docx")

    def names(self):
        return sorted(os.listdir(self.folder))

    def test_a_save_leaves_the_other_name_of_the_bytes(self):
        self.entry.write_bytes(b"before")
        os.chmod(self.entry, 0o640)
        other = self.folder / "original.docx"
        os.link(self.entry, other)

        write_file_content(self.document, b"after")

        self.assertEqual(other.read_bytes(), b"before")
        self.assertEqual(self.entry.read_bytes(), b"after")
        self.assertEqual(stat.S_IMODE(os.stat(self.entry).st_mode), 0o640)
        self.assertEqual(self.names(), ["entry.docx", "original.docx"])

    def test_a_save_that_fails_leaves_the_document_whole_and_nothing_beside(self):
        self.entry.write_bytes(b"before")

        with self.assertRaises(TypeError):
            write_file_content(self.document, "text where bytes are written")

        self.assertEqual(self.entry.read_bytes(), b"before")
        self.assertEqual(self.names(), ["entry.docx"])

    def test_a_save_at_an_empty_place_gives_the_mode_of_a_plain_write(self):
        plain = self.folder / "plain.docx"
        plain.write_bytes(b"x")

        write_file_content(self.document, b"new")

        self.assertEqual(self.entry.read_bytes(), b"new")
        self.assertEqual(os.stat(self.entry).st_mode, os.stat(plain).st_mode)
        self.assertEqual(self.names(), ["entry.docx", "plain.docx"])
