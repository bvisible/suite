# //// Neoffice — added file (no upstream equivalent): the Frappe v16 APIs that Suite calls exist on Frappe 15
# //// through suite/frappe_compat.py, and the one that changes behaviour (transaction control) behaves.
from __future__ import annotations

import warnings

import frappe
from frappe.tests import IntegrationTestCase


class TestFrappeCompat(IntegrationTestCase):
    def test_the_names_upstream_imports_resolve(self):
        from frappe.core.doctype.permission_type.permission_type import get_doctype_ptype_map
        from frappe.core.doctype.system_settings.system_settings import clear_system_settings_cache
        from frappe.query_builder.functions import Interval
        from frappe.translate import get_boot_translations
        from frappe.utils import get_attr
        from frappe.utils.logging import connection_for
        from frappe.utils.response import respond_as_web_page

        # Frappe 15 has no permission types of a site's own, and the stand-in says none; Frappe 16 has them, in a map
        self.assertIsInstance(get_doctype_ptype_map(), dict)
        if int(str(frappe.__version__).split(".")[0]) < 16:
            self.assertEqual(get_doctype_ptype_map(), {})
        self.assertIs(connection_for("Error Log"), frappe.db)
        self.assertTrue(callable(clear_system_settings_cache))
        self.assertTrue(callable(Interval))
        self.assertTrue(callable(get_boot_translations))
        self.assertIs(get_attr, frappe.get_attr)
        self.assertIs(respond_as_web_page, frappe.respond_as_web_page)

    def test_the_standard_logging_module_is_still_the_one_frappe_utils_uses(self):
        import logging

        import frappe.utils

        # //// Neoffice — Frappe 15's `frappe.utils` does not import `logging` at all, so the attribute may be absent; what
        # //// the graft must never do is leave its stand-in module there. Absent or the standard module, nothing else.
        self.assertIs(getattr(frappe.utils, "logging", logging), logging)

    def test_the_catalogue_of_the_session_language_is_a_dict(self):
        from frappe.translate import get_boot_translations

        self.assertIsInstance(get_boot_translations(), dict)

    def test_the_catalogue_is_a_web_method_that_a_guest_may_read(self):
        # The shell loads it over /api/v2/method/frappe.translate.get_boot_translations: a function that is not
        # whitelisted answers every page with a 403.
        from frappe.translate import get_boot_translations

        self.assertIn(get_boot_translations, frappe.whitelisted)
        self.assertIn(get_boot_translations, frappe.guest_methods)
        methods = set(frappe.allowed_http_methods_for_whitelisted_func[get_boot_translations])
        self.assertEqual(methods - {"QUERY"}, {"GET"})  # Frappe 16 adds QUERY, a read too

    def test_a_commit_and_a_full_rollback_wait_while_transaction_control_is_disabled(self):
        todo = frappe.get_doc({"doctype": "ToDo", "description": "compat: kept"}).insert(
            ignore_permissions=True
        )
        frappe.db._disable_transaction_control += 1
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                frappe.db.commit()
                frappe.db.rollback()
            self.assertEqual(len(caught), 2)
            self.assertTrue(frappe.db.exists("ToDo", todo.name))
        finally:
            frappe.db._disable_transaction_control -= 1
        self.assertEqual(frappe.db._disable_transaction_control, 0)
        frappe.db.rollback()

    def test_a_rollback_to_a_savepoint_still_works_while_transaction_control_is_disabled(self):
        kept = frappe.get_doc({"doctype": "ToDo", "description": "compat: kept"}).insert(
            ignore_permissions=True
        )
        frappe.db.savepoint("compat")
        undone = frappe.get_doc({"doctype": "ToDo", "description": "compat: undone"}).insert(
            ignore_permissions=True
        )
        frappe.db._disable_transaction_control += 1
        try:
            frappe.db.rollback(save_point="compat")
        finally:
            frappe.db._disable_transaction_control -= 1
        self.assertTrue(frappe.db.exists("ToDo", kept.name))
        self.assertFalse(frappe.db.exists("ToDo", undone.name))
        frappe.db.rollback()

    def test_a_key_written_through_the_cache_wrapper_gets_a_time_to_live(self):
        key = "suite-compat-expire-key"
        frappe.cache.set_value(key, "x")
        try:
            frappe.cache.expire_key(key, 100)
            ttl = frappe.cache.ttl(frappe.cache.make_key(key))
            self.assertTrue(0 < ttl <= 100)
        finally:
            frappe.cache.delete_value(key)
