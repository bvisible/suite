# //// Neoffice — added file (no upstream equivalent)
"""A change anywhere below a folder moves the date WebDAV publishes for it.

A client that mirrors a folder asks it one question, a PROPFIND of depth 0, and
starts a pass when the date moved. Upstream leaves a folder's content date
empty, so nothing that happens inside it ever shows there.
"""

# //// Neoffice — Python 3.12 graft, as in the neighbouring suites
from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from lxml import etree

from suite.drive.webdav import propfind, put, structure
from suite.drive.webdav.tests.utils import (
    drop_dav_root,
    ensure_user_with_password,
    file_node,
    folder_node,
    make_ctx,
    personal_dav_root,
)
from suite.drive.webdav.xmlutil import dav

OWNER = "webdav-folder-dates-owner@example.com"
PASSWORD = "webdav-folder-dates-pw"
# mid-year: WebDAV publishes GMT, and midnight of 1 January would read as the year before
LONG_AGO = "2020-06-15 12:00:00"
# what a change in "Deep" must move, and the sibling it must leave alone
ABOVE_DEEP = {"root": True, "top": True, "deep": True, "aside": False}


class TestWebDAVFolderDates(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_user_with_password(OWNER, PASSWORD)
        drop_dav_root(OWNER)
        cls.root = personal_dav_root(OWNER)

    def setUp(self):
        super().setUp()
        suffix = frappe.generate_hash(length=8)
        self.top_name, self.aside_name = f"Top-{suffix}", f"Aside-{suffix}"
        self.top = folder_node(OWNER, self.root, self.top_name)
        self.deep = folder_node(OWNER, self.top, "Deep")
        self.aside = folder_node(OWNER, self.root, self.aside_name)
        file_node(OWNER, self.deep, "report.txt", b"one")

    def tearDown(self):
        frappe.set_user("Administrator")
        super().tearDown()

    def age(self) -> None:
        """Date every folder long ago, so a moved date cannot be the second the test runs in."""
        for name in (self.root, self.top, self.deep, self.aside):
            frappe.db.set_value("Drive Node", name, "content_modified", LONG_AGO, update_modified=False)

    def moved(self) -> dict[str, bool]:
        """What a mirroring client reads, folder by folder: did its date move?"""
        answers = {}
        for label, path in (
            ("root", "/dav/"),
            ("top", f"/dav/{self.top_name}/"),
            ("deep", f"/dav/{self.top_name}/Deep/"),
            ("aside", f"/dav/{self.aside_name}/"),
        ):
            response = propfind.handle(make_ctx("PROPFIND", path, OWNER, headers={"Depth": "0"}))
            date = etree.fromstring(response.get_data()).find(f".//{dav('getlastmodified')}").text
            answers[label] = " 2020 " not in date
        return answers

    def in_deep(self, name: str) -> str:
        return f"/dav/{self.top_name}/Deep/{name}"

    def put(self, path: str, data: bytes) -> None:
        put.handle(make_ctx("PUT", path, OWNER, data=data, content_type="application/octet-stream"))

    def test_nothing_moves_while_nothing_changes(self):
        self.age()
        self.assertEqual(self.moved(), {"root": False, "top": False, "deep": False, "aside": False})

    def test_a_new_file_dates_every_folder_above_it(self):
        self.age()
        self.put(self.in_deep("new.txt"), b"new")
        self.assertEqual(self.moved(), ABOVE_DEEP)

    def test_new_bytes_in_a_file_date_the_folders_above_it(self):
        self.age()
        self.put(self.in_deep("report.txt"), b"two")
        self.assertEqual(self.moved(), ABOVE_DEEP)

    def test_a_deleted_file_dates_the_folders_it_left(self):
        self.age()
        structure.handle_delete(make_ctx("DELETE", self.in_deep("report.txt"), OWNER))
        self.assertEqual(self.moved(), ABOVE_DEEP)

    def test_a_renamed_file_dates_the_folders_above_it(self):
        self.age()
        headers = {"Destination": self.in_deep("renamed.txt")}
        structure.handle_move(make_ctx("MOVE", self.in_deep("report.txt"), OWNER, headers=headers))
        self.assertEqual(self.moved(), ABOVE_DEEP)

    def test_a_moved_file_dates_where_it_left_and_where_it_went(self):
        self.age()
        headers = {"Destination": f"/dav/{self.aside_name}/report.txt"}
        structure.handle_move(make_ctx("MOVE", self.in_deep("report.txt"), OWNER, headers=headers))
        self.assertEqual(self.moved(), {"root": True, "top": True, "deep": True, "aside": True})

    def test_a_new_folder_dates_the_folders_above_it(self):
        self.age()
        structure.handle_mkcol(make_ctx("MKCOL", self.in_deep("Sub"), OWNER))
        self.assertEqual(self.moved(), ABOVE_DEEP)
