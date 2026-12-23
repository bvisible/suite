# //// Neoffice — added file (no upstream equivalent). The Craft editors open the Drive's Office documents:
# //// which editor takes which file, what the page is told to open it, and what a copy may be.
from __future__ import annotations

import hashlib
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from suite import drive
from suite.drive._core import nodes as node_core
from suite.drive._core.access import grant
from suite.drive._core.roles import EDIT, READ, UPLOAD
from suite.drive.webdav.tests.utils import (
    drop_nodes,
    file_node,
    folder_node,
    node_principals,
    personal_dav_root,
)
from suite.drive.wopi import craft
from suite.drive.wopi.token import validate_wopi_token

CONFIG = getattr(craft.get_craft_editor_config, "__wrapped__", craft.get_craft_editor_config)
SAVE_COPY = getattr(craft.save_copy, "__wrapped__", craft.save_copy)

# Accounts of these tests only: a desk one and a portal one, made here and removed after.
STAFF = "drive-nora-staff@example.com"
PORTAL = "drive-nora-portal@example.com"
# What a caller with no link in the request carries into a token (craft.link_proofs), and its principals.
NO_PROOFS = {"links": (), "tickets": ()}
OPEN_PRINCIPALS = SimpleNamespace(open=("$PUBLIC",), link_tickets=())


def site_apps(nora: bool) -> list[str]:
    """The apps this site really has, with Nora or without: Frappe 16 reads the list again on every filtered read, and
    refuses a hook whose app (ERPNext's `filters_config`) is not in it."""
    return [app for app in frappe.get_installed_apps() if app != "nora"] + (["nora"] if nora else [])


def _user(email: str, user_type: str) -> str:
    if not frappe.db.exists("User", email):
        with patch("suite.mail.events._should_provision_mail", return_value=False):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": "Drive Nora",
                    "send_welcome_email": 0,
                    "user_type": user_type,
                    "roles": [{"role": "Blogger"}] if user_type == "System User" else [],
                }
            ).insert(ignore_permissions=True)
    frappe.db.set_value("User", email, {"user_type": user_type, "enabled": 1})
    return email


def _remove_user(email: str) -> None:
    frappe.set_user("Administrator")
    if frappe.db.exists("User", email):
        frappe.delete_doc("User", email, force=True, ignore_permissions=True, delete_permanently=True)


def _node(title: str = "quote.docx", **fields) -> frappe._dict:
    """A file node as the editor endpoints read it, for the tests that stand the Drive's answers in."""
    row = {"name": "a-file-id", "kind": "file", "state": "Active", "parent_node": "a-folder", "read_only": 0}
    return frappe._dict({**row, "title": title, **fields})


class TestWhichEditorTakesWhichFile(IntegrationTestCase):
    def test_the_office_types_open_in_their_own_editor(self):
        self.assertEqual(craft.editor_for("quote.docx"), "word")
        self.assertEqual(craft.editor_for("budget.xlsx"), "sheet")
        self.assertEqual(craft.editor_for("deck.pptx"), "deck")

    def test_the_extension_is_read_in_lower_case_and_after_the_last_dot(self):
        self.assertEqual(craft.editor_for("QUOTE.DOCX"), "word")
        self.assertEqual(craft.editor_for("report.final.docx"), "word")

    def test_a_type_no_editor_writes_back_has_no_editor_to_edit_it_in_place(self):
        for name in ("old.doc", "old.xls", "old.ppt", "text.odt", "notes", "notes."):
            self.assertIsNone(craft.editor_for(name), name)

    def test_the_types_the_editors_import_are_imported_by_the_editor_of_their_kind(self):
        """What the bridges of the builds take (EDITORS): GridCraft the workbooks and the data files, WordCraft the
        documents; DeckCraft and PdfCraft nothing but their own types."""
        for name in ("old.xls", "BOOK.XLSB", "tableau.ods", "export.csv", "export.tsv"):
            self.assertEqual(craft.importer_for(name), "sheet", name)
        for name in ("old.doc", "texte.odt", "letter.RTF"):
            self.assertEqual(craft.importer_for(name), "word", name)
        for name in ("old.ppt", "slides.odp", "quote.docx", "scan.pdf", "notes.txt", "notes", "notes."):
            self.assertIsNone(craft.importer_for(name), name)
        # asking for another editor does not make it import a type it does not take
        self.assertIsNone(craft.importer_for("old.xls", "word"))

    def test_an_import_is_saved_under_its_own_name_in_the_editor_s_type(self):
        self.assertEqual(craft.native_name("Budget 2026.xls", "sheet"), "Budget 2026.xlsx")
        self.assertEqual(craft.native_name("export.v2.csv", "sheet"), "export.v2.xlsx")
        self.assertEqual(craft.native_name("Lettre.odt", "word"), "Lettre.docx")
        # room left for the ` (n)` a taken name gets, in a File name of 140 characters
        long = craft.native_name("a" * 300 + ".csv", "sheet")
        self.assertEqual(len(long), 130)
        self.assertTrue(long.endswith(".xlsx"))
        self.assertEqual(craft.fit_name("b" * 200 + ".docx"), "b" * 125 + ".docx")
        self.assertEqual(craft.fit_name("short.docx"), "short.docx")

    def test_a_pdf_opens_in_the_pdf_editor_by_default_as_the_other_types_do(self):
        self.assertEqual(craft.editor_for("scan.pdf"), "pdf")
        self.assertEqual(craft.editor_for("SCAN.PDF"), "pdf")
        # Asking for it names the same editor (an older page asked).
        self.assertEqual(craft.editor_for("scan.pdf", "pdf"), "pdf")
        # Asking for an editor does not make it take a type it cannot write.
        self.assertIsNone(craft.editor_for("quote.docx", "pdf"))
        self.assertIsNone(craft.editor_for("quote.docx", "nonexistent"))


class TestWhatThePageIsToldToOpen(IntegrationTestCase):
    def ask(
        self,
        *,
        exists=True,
        readable=True,
        writable=True,
        file_name="quote.docx",
        version="0.6.1",
        requested=None,
        imports=0,
        uploadable=True,
        state="Active",
        read_only=0,
        principals=OPEN_PRINCIPALS,
    ):
        # `readable_file` is the Drive's answer to « may this caller read this file node » (None when not), `check` its
        # answer to the right to edit it, `may_upload_to` the right to add a file to its folder.
        row = _node(file_name, state=state, read_only=read_only) if exists and readable else None
        with (
            patch.object(craft, "readable_file", return_value=row),
            patch.object(craft, "check", return_value=writable),
            patch.object(craft, "may_upload_to", return_value=uploadable),
            patch.object(craft, "principals_for_request", return_value=principals),
            patch.object(craft, "installed_version", return_value=version),
            patch.object(
                craft, "generate_wopi_token", return_value={"access_token": "token", "access_token_ttl": 42}
            ) as mint,
        ):
            return CONFIG("a-file-id", requested, imports), mint

    def test_a_readable_document_gets_its_editor_and_a_token(self):
        answer, mint = self.ask()
        self.assertTrue(answer["available"], answer)
        self.assertEqual(answer["editor"], "word")
        self.assertEqual(answer["base_url"], "/assets/suite/craft/wordcraft/")
        self.assertEqual(answer["version"], "0.6.1")
        self.assertEqual(answer["wopi_src"], "/wopi/files/a-file-id")
        self.assertEqual((answer["access_token"], answer["access_token_ttl"]), ("token", 42))
        self.assertTrue(answer["can_write"])
        mint.assert_called_once_with("a-file-id", can_write=True, **NO_PROOFS)

    def test_the_editor_is_told_the_locale_of_the_person_and_the_country(self):
        """`fr-CH`: the editor shows `CHF 5'478.45` (GridCraft's number_locale), as Excel does with Swiss settings."""

        def locale(lang, country, code):
            with (
                patch.object(craft.frappe.local, "lang", lang, create=True),
                patch.object(craft.frappe.db, "get_single_value", return_value=country),
                patch.object(craft.frappe.db, "get_value", return_value=code),
            ):
                return craft.editor_locale()

        self.assertEqual(locale("fr", "Switzerland", "ch"), "fr-CH")
        self.assertEqual(locale("de", "Switzerland", "ch"), "de-CH")
        self.assertEqual(
            locale("pt-BR", "Switzerland", "ch"), "pt-CH", "the country's numbers, the person's language"
        )
        self.assertEqual(locale("fr", None, None), "", "no country: the editor takes the browser's")
        self.assertEqual(locale("fr", "Nowhere", ""), "")
        answer, _mint = self.ask()
        self.assertIn("locale", answer)

    def test_a_reader_gets_a_token_that_cannot_write(self):
        answer, mint = self.ask(writable=False)
        self.assertTrue(answer["available"], answer)
        self.assertFalse(answer["can_write"])
        mint.assert_called_once_with("a-file-id", can_write=False, **NO_PROOFS)

    def test_a_missing_file_and_an_unreadable_one_answer_the_same_and_mint_nothing(self):
        for kwargs in ({"exists": False}, {"readable": False}):
            answer, mint = self.ask(**kwargs)
            self.assertEqual(answer, {"available": False, "reason": "File not found"}, kwargs)
            mint.assert_not_called()

    def test_a_site_without_the_build_names_the_editor_it_lacks(self):
        # The page tells the person the editor is unavailable and offers the file: it never sends it elsewhere.
        answer, mint = self.ask(version=None)
        self.assertFalse(answer["available"])
        self.assertEqual(answer["editor"], "word")
        self.assertIn("not installed", answer["reason"])
        mint.assert_not_called()

    def test_a_type_without_an_editor_names_none(self):
        # The page goes on to upstream's viewer, which asks the person before anything leaves the site.
        for kwargs in ({"file_name": "old.ppt"}, {"file_name": "old.ppt", "imports": 1}):
            answer, mint = self.ask(**kwargs)
            self.assertFalse(answer["available"], kwargs)
            self.assertNotIn("editor", answer)
            self.assertEqual(answer["reason"], "File type not supported")
            mint.assert_not_called()

    def test_an_import_opens_in_the_editor_of_its_kind_with_a_token_that_never_writes(self):
        answer, mint = self.ask(file_name="Budget.xls", imports=1)
        self.assertTrue(answer["available"], answer)
        self.assertEqual(answer["editor"], "sheet")
        self.assertEqual(answer["base_url"], "/assets/suite/craft/gridcraft/")
        self.assertIs(answer["imported"], True)
        self.assertEqual(answer["save_as"], "Budget.xlsx")
        # the person may add the new file to the folder; the original is never written, whatever their rights on it
        self.assertTrue(answer["can_write"])
        mint.assert_called_once_with("a-file-id", can_write=False, **NO_PROOFS)
        answer, _mint = self.ask(file_name="lettre.odt", imports=1)
        self.assertEqual((answer["editor"], answer["save_as"]), ("word", "lettre.docx"))

    def test_can_write_of_an_import_is_the_right_to_add_a_file_to_its_folder(self):
        answer, mint = self.ask(file_name="export.csv", imports=1, writable=True, uploadable=False)
        self.assertTrue(answer["available"], answer)
        self.assertFalse(answer["can_write"])
        answer, _mint = self.ask(file_name="export.csv", imports=1, writable=False, uploadable=True)
        self.assertTrue(answer["can_write"])

    def test_a_caller_that_does_not_ask_for_imports_is_told_the_type_is_not_supported(self):
        # Neodesk's window writes a document in place: it is never handed an import it would save over the original.
        answer, mint = self.ask(file_name="Budget.xls")
        self.assertEqual(answer, {"available": False, "reason": "File type not supported"})
        mint.assert_not_called()

    def test_an_import_whose_editor_this_site_lacks_is_not_supported_rather_than_not_installed(self):
        # The page then shows the type as it did before the editors imported it (a .csv as text, a .doc in the viewer).
        answer, mint = self.ask(file_name="Budget.xls", imports=1, version=None)
        self.assertEqual(answer, {"available": False, "reason": "File type not supported"})
        mint.assert_not_called()

    def test_an_unreadable_import_answers_as_a_missing_file(self):
        answer, mint = self.ask(file_name="Budget.xls", imports=1, readable=False)
        self.assertEqual(answer, {"available": False, "reason": "File not found"})
        mint.assert_not_called()

    def test_a_document_an_editor_writes_back_is_not_an_import_when_imports_are_asked_for(self):
        answer, mint = self.ask(file_name="quote.docx", imports=1, writable=True)
        self.assertNotIn("imported", answer)
        self.assertNotIn("save_as", answer)
        mint.assert_called_once_with("a-file-id", can_write=True, **NO_PROOFS)

    def test_a_file_in_the_trash_is_not_opened(self):
        answer, mint = self.ask(state="Trashed")
        self.assertEqual(answer, {"available": False, "reason": "File not found"})
        mint.assert_not_called()

    def test_a_read_only_file_is_opened_with_a_token_that_cannot_write(self):
        answer, mint = self.ask(read_only=1, writable=True)
        self.assertTrue(answer["available"], answer)
        self.assertFalse(answer["can_write"])
        mint.assert_called_once_with("a-file-id", can_write=False, **NO_PROOFS)

    def test_a_visitor_of_a_share_link_carries_the_proof_of_the_link_into_the_token(self):
        visitor = SimpleNamespace(open=("$PUBLIC", "a-link"), link_tickets=(("a-link", "a-ticket"),))
        _answer, mint = self.ask(principals=visitor)
        mint.assert_called_once_with(
            "a-file-id", can_write=True, links=("a-link",), tickets=(("a-link", "a-ticket"),)
        )


class TestWhoMayReadWhat(IntegrationTestCase):
    """`readable_file` answers one thing for a missing id, a folder and a file the caller cannot reach."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for email in (STAFF, PORTAL):
            _user(email, "System User")
        cls.addClassCleanup(_remove_user, PORTAL)
        cls.addClassCleanup(_remove_user, STAFF)
        cls.home = personal_dav_root(STAFF)

    def setUp(self):
        self.folder = folder_node(STAFF, self.home, f"nora-{frappe.generate_hash(length=6)}")
        self.file = file_node(STAFF, self.folder, "quote.docx", b"DOCX").name
        self.addCleanup(drop_nodes, [self.file, self.folder])

    def readable(self, node, user):
        from suite.drive.framework import principals_for

        return craft.readable_file(node, principals_for(user))

    def test_the_owner_reads_their_file(self):
        self.assertEqual(self.readable(self.file, STAFF).name, self.file)

    def test_a_folder_a_missing_id_and_a_stranger_s_file_answer_the_same(self):
        self.assertIsNone(self.readable(self.folder, STAFF))
        self.assertIsNone(self.readable("no-such-node", STAFF))
        self.assertIsNone(self.readable("", STAFF))
        self.assertIsNone(self.readable(self.file, PORTAL))

    def test_the_right_to_add_a_file_follows_the_folder(self):
        from suite.drive.framework import principals_for

        self.assertTrue(craft.may_upload_to(self.folder, principals_for(STAFF)))
        self.assertFalse(craft.may_upload_to(self.folder, principals_for(PORTAL)))
        self.assertFalse(craft.may_upload_to(self.file, principals_for(STAFF)), "a file is no folder")
        self.assertFalse(craft.may_upload_to(None, principals_for(STAFF)))


class TestNoraIsForStaff(IntegrationTestCase):
    """The editor's Nora pane is offered on the rule Nora's own endpoints apply: staff (a System User), on a site
    that has Nora. A portal account (Website User) is refused by every nora method, so it is never offered the pane."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _user(STAFF, "System User")
        _user(PORTAL, "Website User")
        cls.addClassCleanup(_remove_user, PORTAL)
        cls.addClassCleanup(_remove_user, STAFF)

    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")

    def offered(self, user, nora=True):
        frappe.set_user(user)
        with patch.object(craft.frappe, "get_installed_apps", return_value=site_apps(nora)):
            return craft.nora_for_the_person()

    def test_staff_get_the_pane_where_the_site_has_nora(self):
        self.assertTrue(self.offered(STAFF))
        self.assertTrue(self.offered("Administrator"))

    def test_a_portal_account_never_gets_it(self):
        self.assertEqual(frappe.db.get_value("User", PORTAL, "user_type"), "Website User")
        self.assertFalse(self.offered(PORTAL))

    def test_a_visitor_never_gets_it(self):
        self.assertFalse(self.offered("Guest"))

    def test_nobody_gets_it_on_a_site_without_nora(self):
        for user in (STAFF, "Administrator", PORTAL, "Guest"):
            self.assertFalse(self.offered(user, nora=False), user)

    def test_staff_who_become_portal_accounts_lose_it(self):
        frappe.db.set_value("User", STAFF, "user_type", "Website User")
        try:
            self.assertFalse(self.offered(STAFF))
        finally:
            frappe.db.set_value("User", STAFF, "user_type", "System User")

    def config(self, user):
        """What the page of `user` is told, through the endpoint (the file and the build stood in)."""
        frappe.set_user(user)
        with (
            patch.object(craft, "readable_file", return_value=_node()),
            patch.object(craft, "check", return_value=True),
            patch.object(craft, "principals_for_request", return_value=OPEN_PRINCIPALS),
            patch.object(craft, "installed_version", return_value="0.7.0"),
            patch.object(
                craft, "generate_wopi_token", return_value={"access_token": "t", "access_token_ttl": 1}
            ),
            patch.object(craft.frappe, "get_installed_apps", return_value=site_apps(nora=True)),
        ):
            return CONFIG("a-file-id")

    def test_the_page_of_staff_is_told_to_offer_nora_and_a_portal_account_s_is_not(self):
        staff, portal = self.config(STAFF), self.config(PORTAL)
        self.assertTrue(staff["available"] and portal["available"], (staff, portal))
        self.assertIs(staff["nora"], True)
        self.assertIs(portal["nora"], False)


class TestWhatTheSiteHas(IntegrationTestCase):
    def test_only_the_installed_editors_are_listed_with_their_version(self):
        versions = {"word": "0.6.1+abc", "pdf": "0.7.1+def"}
        with patch.object(craft, "installed_version", side_effect=lambda editor: versions.get(editor)):
            self.assertEqual(craft.get_installed_editors(), versions)

    def test_a_site_with_none_lists_none(self):
        with patch.object(craft, "installed_version", return_value=None):
            self.assertEqual(craft.get_installed_editors(), {})
            self.assertEqual(craft.opened_extensions(), {})

    def test_what_opens_where_lists_the_installed_editors_types_and_imports(self):
        """What NeoMail offers to open in the Drive: every extension of an installed editor, imports included."""
        versions = {"sheet": "0.19.1", "pdf": "0.21.1"}
        with patch.object(craft, "installed_version", side_effect=lambda editor: versions.get(editor)):
            opened = craft.opened_extensions()
        self.assertEqual(
            opened,
            {
                "xlsx": "sheet",
                "xls": "sheet",
                "xlsb": "sheet",
                "ods": "sheet",
                "csv": "sheet",
                "tsv": "sheet",
                "pdf": "pdf",
            },
        )
        # the editors this site has no build of open nothing
        self.assertNotIn("docx", opened)
        self.assertNotIn("doc", opened)


class TestACopy(IntegrationTestCase):
    def test_a_name_is_cleaned_before_it_is_stored(self):
        self.assertEqual(craft.clean_file_name("../../etc/quote.docx"), "quote.docx")
        self.assertEqual(craft.clean_file_name("a\\b\\quote.docx"), "quote.docx")
        self.assertEqual(craft.clean_file_name("quote\x00\x1f.docx"), "quote.docx")
        self.assertEqual(craft.clean_file_name("  quote.docx  "), "quote.docx")
        self.assertEqual(craft.clean_file_name(""), "")

    def test_a_long_name_keeps_its_extension(self):
        cleaned = craft.clean_file_name("a" * 300 + ".docx")
        self.assertEqual(len(cleaned), 140)
        self.assertTrue(cleaned.endswith(".docx"))

    def copy(self, source_name, new_name, body=b"x", uploadable=True, readable=True):
        source = _node(source_name) if readable else None
        request = SimpleNamespace(get_data=lambda: body)
        with (
            patch.object(craft, "readable_file", return_value=source),
            patch.object(craft, "may_upload_to", return_value=uploadable),
            patch.object(craft, "principals_for_request", return_value=OPEN_PRINCIPALS),
            patch.object(craft.frappe, "request", request, create=True),
        ):
            return SAVE_COPY("a-file-id", new_name)

    def test_a_copy_keeps_the_type_of_the_document(self):
        for new_name in ("copy.xlsx", "copy.exe", "copy", ""):
            with self.assertRaises(frappe.ValidationError, msg=new_name):
                self.copy("quote.docx", new_name)

    def test_an_empty_copy_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            self.copy("quote.docx", "copy.docx", body=b"")

    def test_a_copy_needs_the_right_to_upload_in_the_folder(self):
        with self.assertRaises(frappe.PermissionError):
            self.copy("quote.docx", "copy.docx", uploadable=False)

    def test_a_copy_of_a_file_the_caller_cannot_read_is_told_as_a_missing_file(self):
        with self.assertRaises(frappe.DoesNotExistError):
            self.copy("quote.docx", "copy.docx", readable=False)


# The accounts of the import tests: the owner of a folder and a desk colleague. Made here, kept from one run to the next
# with their own Personal Root; every node a test makes is removed after it.
OWNER = "drive-import-owner@example.com"
COLLEAGUE = "drive-import-colleague@example.com"
# How an .xlsx begins (a ZIP archive), then anything: the server checks the package, the editor wrote it.
XLSX_BODY = b"PK\x03\x04 the workbook the editor saved"
ORIGINAL_BYTES = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 an Excel 97-2003 workbook"
SAVE_IMPORT = getattr(craft.save_import, "__wrapped__", craft.save_import)


def _drive_user(email: str) -> str:
    """A desk account with the role every account of the site holds (Suite User) and its own Drive."""
    _user(email, "System User")
    user = frappe.get_doc("User", email)
    if "Suite User" not in {row.role for row in user.roles}:
        user.append("roles", {"role": "Suite User"})
        with patch("suite.mail.events._should_provision_mail", return_value=False):
            user.save(ignore_permissions=True)
    personal_dav_root(email)
    return email


def _share(node: str, user: str, role: int) -> None:
    """The owner shares `node` with `user` at `role` (scenery), telling nobody."""
    grant(node, user, role, node_principals(OWNER), tell_target=False)


class TestAnImportIsSavedAsANewFile(IntegrationTestCase):
    """An imported document (.xls, .csv, .doc…) is saved as a new file of the editor's type next to it: the original is
    never written, the name is the original's own in the new type and free in the folder, and only someone who reads
    the original and may add a file to its folder makes one."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for email in (OWNER, COLLEAGUE):
            _drive_user(email)
        # a copy of a site that predates the doctype gets it (a site that installs the app has it)
        if not frappe.db.table_exists(craft.SAVED_IMPORT):
            frappe.reload_doc("drive", "doctype", "drive_saved_import")
        frappe.db.commit()

    def setUp(self):
        self.suffix = frappe.generate_hash(length=8)
        # every node a test makes, for the clean-up: a save commits, so what it made is removed by hand
        self.made = []
        self.addCleanup(self.remove_made)
        self.home = personal_dav_root(OWNER)
        self.folder = folder_node(OWNER, self.home, f"drive-import-{self.suffix}")
        self.original = file_node(OWNER, self.folder, f"Budget {self.suffix}.xls", ORIGINAL_BYTES).name
        # //// Neoffice — upstream's fixtures (webdav/tests/utils.py, since the merge of 0.1.0) no longer commit what they
        # //// build, and a test below rolls back after a refused save to see that the save left nothing: without this
        # //// commit the rollback took the original with it. `remove_made` removes the committed rows by hand.
        frappe.db.commit()
        self.before = self.state_of(self.original)

    def remove_made(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        nodes = [*self.made, self.original, self.folder]
        for field in ("original", "saved_file"):
            frappe.db.delete(craft.SAVED_IMPORT, {field: ["in", nodes]})
        drop_nodes(nodes)
        frappe.db.commit()

    def store(self, name, content, parent=None):
        """A file of the owner's in the test folder."""
        node = file_node(OWNER, parent or self.folder, name, content).name
        self.made.append(node)
        return node

    def save(self, user, body=XLSX_BODY, file_id=None):
        """`user` saves `body` as the editor hands it over, for the original or `file_id`."""
        request = SimpleNamespace(get_data=lambda: body)
        with (
            self.set_user(user),
            patch.object(craft.frappe, "request", request, create=True),
            patch("suite.drive._core.previews.enqueue_render"),
        ):
            answer = SAVE_IMPORT(file_id or self.original)
        self.made.append(answer["file_id"])
        return answer

    def state_of(self, node):
        return frappe.db.get_value(
            "Drive Node", node, ["blob", "size", "content_modified", "modified"], as_dict=True
        )

    def bytes_of(self, node):
        with self.set_user(OWNER):
            stream, _mime = drive.read_file(node)
            return stream.read()

    def names_in_folder(self):
        return set(frappe.get_all("Drive Node", filters={"parent_node": self.folder}, pluck="title"))

    def assert_the_original_is_untouched(self):
        self.assertEqual(self.bytes_of(self.original), ORIGINAL_BYTES)
        self.assertEqual(self.state_of(self.original), self.before)

    def test_the_owner_s_save_is_a_new_private_xlsx_of_theirs_next_to_the_original(self):
        answer = self.save(OWNER)
        self.assertEqual(answer["file_name"], f"Budget {self.suffix}.xlsx")
        row = frappe.db.get_value(
            "Drive Node",
            answer["file_id"],
            ["parent_node", "owner", "kind", "state", "size", "blob"],
            as_dict=True,
        )
        self.assertEqual(
            (row.parent_node, row.owner, row.kind, row.state), (self.folder, OWNER, "file", "Active")
        )
        self.assertEqual(row.size, len(XLSX_BODY))
        blob = frappe.db.get_value("File Blob", row.blob, ["checksum", "is_private"], as_dict=True)
        self.assertEqual(blob.checksum, hashlib.sha256(XLSX_BODY).hexdigest())
        self.assertEqual(blob.is_private, 1)
        self.assertEqual(self.bytes_of(answer["file_id"]), XLSX_BODY)
        self.assert_the_original_is_untouched()

    def test_a_taken_name_gets_the_first_free_one_and_the_first_file_stays(self):
        first = self.save(OWNER)
        second = self.save(OWNER, body=XLSX_BODY + b" and later")
        self.assertEqual(first["file_name"], f"Budget {self.suffix}.xlsx")
        self.assertEqual(second["file_name"], f"Budget {self.suffix} (2).xlsx")
        self.assertEqual(self.bytes_of(first["file_id"]), XLSX_BODY)
        self.assertEqual(self.bytes_of(second["file_id"]), XLSX_BODY + b" and later")
        self.assert_the_original_is_untouched()

    def test_a_folder_in_the_trash_takes_no_new_file(self):
        node_core.update(node_principals(OWNER), self.folder, state="Trashed")
        frappe.db.commit()
        with self.assertRaises(frappe.PermissionError):
            self.save(OWNER)
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})

    def test_a_copy_of_a_native_document_is_stored_by_the_same_rules(self):
        """Save As of an .xlsx (save_copy): a new file of its type next to it, named as asked or the first free name."""
        sheet = self.store(f"Sheet {self.suffix}.xlsx", XLSX_BODY)
        request = SimpleNamespace(get_data=lambda: XLSX_BODY + b" saved as")
        with (
            self.set_user(OWNER),
            patch.object(craft.frappe, "request", request, create=True),
            patch("suite.drive._core.previews.enqueue_render"),
        ):
            answer = SAVE_COPY(sheet, f"Sheet {self.suffix}.xlsx")
        self.made.append(answer["file_id"])
        self.assertEqual(answer["file_name"], f"Sheet {self.suffix} (2).xlsx")
        self.assertEqual(self.bytes_of(answer["file_id"]), XLSX_BODY + b" saved as")
        self.assertEqual(self.bytes_of(sheet), XLSX_BODY)
        self.assertEqual(frappe.db.get_value("Drive Node", answer["file_id"], "owner"), OWNER)

    def test_a_colleague_who_may_read_the_original_but_not_add_to_its_folder_is_refused(self):
        _share(self.original, COLLEAGUE, READ)
        with self.assertRaises(frappe.PermissionError):
            self.save(COLLEAGUE)
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})
        self.assert_the_original_is_untouched()

    def test_a_colleague_who_may_add_to_the_folder_saves_a_file_of_their_own(self):
        _share(self.folder, COLLEAGUE, UPLOAD)
        answer = self.save(COLLEAGUE)
        self.assertEqual(frappe.db.get_value("Drive Node", answer["file_id"], "owner"), COLLEAGUE)
        self.assert_the_original_is_untouched()

    def test_someone_who_cannot_read_the_original_is_told_it_does_not_exist(self):
        with self.assertRaises(frappe.DoesNotExistError):
            self.save(COLLEAGUE)
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})

    def test_what_is_not_an_office_package_is_refused_and_nothing_is_stored(self):
        for body in (b"col1;col2\n1;2\n", b"{\\rtf1 a letter}", b""):
            with self.subTest(body=body), self.assertRaises(frappe.ValidationError):
                self.save(OWNER, body=body)
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})
        self.assert_the_original_is_untouched()

    def test_a_type_no_editor_imports_is_refused(self):
        native = self.store(f"Quote {self.suffix}.docx", XLSX_BODY)
        text = self.store(f"Notes {self.suffix}.txt", b"notes")
        for name in (native, text):
            with self.subTest(name=name), self.assertRaises(frappe.ValidationError):
                self.save(OWNER, file_id=name)
        self.assertEqual(
            self.names_in_folder(),
            {f"Budget {self.suffix}.xls", f"Quote {self.suffix}.docx", f"Notes {self.suffix}.txt"},
        )

    def test_the_save_counts_against_the_roots_quota(self):
        """The Drive's own call charges the bytes to the root of the folder, whose quota refuses what does not fit."""
        used = int(frappe.db.get_value("Drive Root", self.home, "used_bytes") or 0)
        frappe.db.set_value("Drive Root", self.home, "quota_bytes", used + len(XLSX_BODY) - 1)
        with self.assertRaises(drive.DriveOverQuota):
            self.save(OWNER)
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})

    def test_what_was_saved_from_an_import_is_found_newest_first_by_whoever_may_write_it(self):
        first = self.save(OWNER)["file_id"]
        second = self.save(OWNER, body=XLSX_BODY + b" again")["file_id"]
        self.assertEqual(
            frappe.db.get_value(craft.SAVED_IMPORT, {"saved_file": first}, ["original", "editor"]),
            (self.original, "sheet"),
        )
        with self.set_user(OWNER):
            self.assertEqual(craft.saved_from(self.original), [second, first])
            # nothing was saved from the saved files themselves, nor from a name that is no file
            self.assertEqual(craft.saved_from(first), [])
            self.assertEqual(craft.saved_from("no-such-file"), [])
        # a colleague who may read them but not write them gets none; one who may write them gets both
        _share(self.folder, COLLEAGUE, READ)
        with self.set_user(COLLEAGUE):
            self.assertEqual(craft.saved_from(self.original), [])
        _share(self.folder, COLLEAGUE, EDIT)
        with self.set_user(COLLEAGUE):
            self.assertEqual(craft.saved_from(self.original), [second, first])
        # a file in the bin is not one, nor is any file under a folder in the bin
        node_core.update(node_principals(OWNER), second, state="Trashed")
        with self.set_user(OWNER):
            self.assertEqual(craft.saved_from(self.original), [first])
        node_core.update(node_principals(OWNER), self.folder, state="Trashed")
        with self.set_user(OWNER):
            self.assertEqual(craft.saved_from(self.original), [])

    def test_a_node_a_record_names_is_deleted_for_good_and_takes_its_record_with_it(self):
        """The purge of the trash (nodes.purge) removes the record of a save with the original or the saved file."""
        saved = self.save(OWNER)["file_id"]
        again = self.save(OWNER)["file_id"]
        principals = node_principals(OWNER)

        def purge(node):
            node_core.update(principals, node, state="Trashed")
            node_core.purge(principals, node)
            self.assertFalse(frappe.db.exists("Drive Node", node))

        purge(saved)
        self.assertFalse(frappe.db.exists(craft.SAVED_IMPORT, {"saved_file": saved}))
        self.assertTrue(
            frappe.db.exists(craft.SAVED_IMPORT, {"saved_file": again}), "the other save is still recorded"
        )
        # the original gone, the record of the other save goes with it
        purge(self.original)
        self.assertFalse(frappe.db.exists(craft.SAVED_IMPORT, {"saved_file": again}))

    def test_a_record_that_cannot_be_written_stores_nothing(self):
        real_get_doc = craft.frappe.get_doc

        def refuse_the_record(*args, **kwargs):
            if args and isinstance(args[0], dict) and args[0].get("doctype") == craft.SAVED_IMPORT:
                raise frappe.ValidationError("the record could not be written")
            return real_get_doc(*args, **kwargs)

        with (
            patch.object(craft.frappe, "get_doc", side_effect=refuse_the_record),
            self.assertRaises(frappe.ValidationError),
        ):
            self.save(OWNER)
        frappe.db.rollback()
        self.assertEqual(self.names_in_folder(), {f"Budget {self.suffix}.xls"})

    def test_a_site_without_the_record_s_table_still_saves_and_finds_nothing(self):
        # A site whose migrate has not made the table yet: as if the record had another name.
        with patch.object(craft, "SAVED_IMPORT", "Drive Saved Import Not Migrated"):
            answer = self.save(OWNER)
            with self.set_user(OWNER):
                self.assertEqual(craft.saved_from(self.original), [])
        self.assertTrue(frappe.db.exists("Drive Node", answer["file_id"]))
        self.assertFalse(frappe.db.exists(craft.SAVED_IMPORT, {"saved_file": answer["file_id"]}))

    def test_the_editor_s_token_for_an_import_reads_and_never_writes(self):
        with (
            self.set_user(OWNER),
            patch.object(craft, "installed_version", return_value="0.19.1"),
        ):
            answer = CONFIG(self.original, "", 1)
        self.assertTrue(answer["available"], answer)
        self.assertEqual((answer["imported"], answer["save_as"]), (True, f"Budget {self.suffix}.xlsx"))
        self.assertTrue(answer["can_write"])
        self.assertFalse(validate_wopi_token(answer["access_token"])["can_write"])
