# //// Neoffice — added file (no upstream equivalent): what the tasks between colleagues ask of the Drive (drive/neo_tasks.py).
from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from suite.drive import neo_tasks
from suite.drive._core.access import grant
from suite.drive._core.nodes import create_empty_file, create_folder
from suite.drive._core.roles import NONE, READ
from suite.drive._core.roots import create_root
from suite.drive.framework import principals_for
from suite.drive.tests.fixtures import drop_personal_root, drop_root
from suite.tests.utils import ensure_user

OWNER = "essais+drive-tasks-owner@neoemail.ch"
COLLEAGUE = "essais+drive-tasks-colleague@neoemail.ch"
OTHER = "essais+drive-tasks-other@neoemail.ch"


class TestAFileOnATaskBetweenColleagues(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(frappe.set_user, "Administrator")
        for user in (OWNER, COLLEAGUE, OTHER):
            ensure_user(user)
            drop_personal_root(user)
        self.root = create_root(kind="Personal", title="Tasks", user=OWNER).name
        self.addCleanup(drop_root, self.root)
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user(OWNER)
        owner = principals_for(OWNER)
        self.folder = create_folder(owner, self.root, "Fair")
        self.file = create_empty_file(owner, self.folder, "plan.txt")

    def test_a_file_and_a_folder_say_their_name_and_where_they_open(self):
        said = neo_tasks.places([self.folder, self.file])
        self.assertEqual(said[self.file]["title"], "plan.txt")
        self.assertEqual(said[self.file]["route"], f"/d/{self.file}")
        self.assertEqual(said[self.folder]["route"], f"/drive/f/{self.folder}")
        self.assertNotEqual(said[self.file]["kind"], said[self.folder]["kind"])

    def test_the_drive_says_who_reads_a_file(self):
        self.assertEqual(neo_tasks.open_to([self.file, "nothing-here"], OWNER), [self.file])
        self.assertEqual(neo_tasks.open_to([self.file], COLLEAGUE), [])

    def test_who_is_given_the_task_reads_the_file_and_nothing_beside_it(self):
        neo_tasks.share_with(self.file, COLLEAGUE)
        self.assertEqual(neo_tasks.open_to([self.file, self.folder], COLLEAGUE), [self.file])
        self.assertEqual(
            frappe.db.get_value("Drive Grant", {"node": self.file, "principal": COLLEAGUE}, "role"), READ
        )

    def test_a_reader_shares_nothing_further(self):
        neo_tasks.share_with(self.file, COLLEAGUE)
        frappe.set_user(COLLEAGUE)
        neo_tasks.share_with(self.file, OTHER)
        self.assertEqual(neo_tasks.open_to([self.file], OTHER), [])

    def test_a_root_is_not_shared_and_a_deny_stays(self):
        neo_tasks.share_with(self.root, COLLEAGUE)
        self.assertEqual(neo_tasks.open_to([self.root], COLLEAGUE), [])
        grant(self.folder, COLLEAGUE, NONE, principals_for(OWNER))
        neo_tasks.share_with(self.file, COLLEAGUE)
        self.assertEqual(neo_tasks.open_to([self.file], COLLEAGUE), [])

    def test_a_trashed_file_is_open_to_nobody(self):
        frappe.db.set_value("Drive Node", self.file, "state", "Trashed")
        self.assertEqual(neo_tasks.open_to([self.file], OWNER), [])
        neo_tasks.share_with(self.file, COLLEAGUE)
        self.assertFalse(frappe.db.exists("Drive Grant", {"node": self.file, "principal": COLLEAGUE}))
