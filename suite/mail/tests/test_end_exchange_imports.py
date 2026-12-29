# //// Neoffice — added file (no upstream equivalent): the two lines we add to `end_exchange_imports`. Played on a copy of a
# //// real site, upstream's patch stopped the migrate there. It goes with the patch.

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from suite.mail.patches import end_exchange_imports


class TestEndExchangeImports(IntegrationTestCase):
    def setUp(self) -> None:
        self.addCleanup(frappe.db.rollback)

    def test_a_site_that_never_had_the_exchanges_goes_on(self) -> None:
        with (
            patch.object(frappe.db, "table_exists", return_value=False),
            patch.object(frappe.db, "set_value") as written,
        ):
            end_exchange_imports.execute()

        written.assert_not_called()

    def test_an_upload_is_let_go_of_its_import_before_it_is_deleted(self) -> None:
        upload = frappe.new_doc("File")
        upload.update({"file_name": "import.eml", "file_url": "https://example.com/import.eml"})
        upload.insert(ignore_permissions=True)
        held = {"attached_to_doctype": "Mail Exchange", "attached_to_name": "ended-import"}
        frappe.db.set_value("File", upload.name, held)
        get_all, delete_doc, set_value, seen = frappe.get_all, frappe.delete_doc, frappe.db.set_value, []

        def exchanges_or_rows(doctype, *args, **kwargs):
            return ["ended-import"] if doctype == "Mail Exchange" else get_all(doctype, *args, **kwargs)

        def set_on_a_file(doctype, *args, **kwargs):
            return set_value(doctype, *args, **kwargs) if doctype == "File" else None

        def deleted(doctype, name, **kwargs):
            seen.append(frappe.db.get_value("File", name, ["attached_to_doctype", "attached_to_name"]))
            return delete_doc(doctype, name, **kwargs)

        with (
            patch.object(frappe.db, "table_exists", side_effect=lambda doctype: doctype == "Mail Exchange"),
            patch.object(frappe.db, "set_value", side_effect=set_on_a_file),
            patch.object(frappe, "get_all", side_effect=exchanges_or_rows),
            patch.object(frappe, "delete_doc", side_effect=deleted),
            patch.object(end_exchange_imports.shutil, "rmtree"),
        ):
            end_exchange_imports.execute()

        self.assertEqual(seen, [(None, None)])
        self.assertFalse(frappe.db.exists("File", upload.name))
