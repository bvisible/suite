# //// Neoffice — added file (no upstream equivalent): the Frappe v16 APIs that Suite calls exist on Frappe 15
# //// through suite/frappe_compat.py, and the one that changes behaviour (transaction control) behaves.
from __future__ import annotations

import os
import warnings
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from werkzeug.test import EnvironBuilder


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

    def test_two_endpoints_reached_by_their_path_count_a_persons_calls_apart(self):
        # Such a request names no `cmd`. With the counter of Frappe 15.132, named after it, the second endpoint was
        # refused for the calls of the first (neoffice-maintenance#4232).
        from unittest.mock import patch

        from frappe.rate_limiter import rate_limit
        from frappe.utils import set_request

        def endpoint(name):
            def work():
                return name

            work.__qualname__ = f"compat_{name}_{frappe.generate_hash(length=6)}"
            return rate_limit(limit=2, seconds=60, ip_based=False, user_based=True)(work)

        first, second = endpoint("first"), endpoint("second")
        self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
        set_request(method="GET", path="/api/suite/files")
        with patch.object(frappe.local, "form_dict", frappe._dict()):
            self.assertEqual([first(), first(), second(), second()], ["first", "first", "second", "second"])
            for spent in (first, second):
                self.assertRaises(frappe.RateLimitExceededError, spent)

    def test_a_list_starts_where_it_is_asked_to(self):
        every = frappe.get_all("DocType", order_by="name asc", limit=5, pluck="name")

        self.assertEqual(
            frappe.get_all("DocType", order_by="name asc", offset=2, limit=3, pluck="name"), every[2:]
        )

    def test_each_window_of_an_endpoint_counts_apart(self):
        from frappe.rate_limiter import rate_limit

        hour = {"limit": 2, "seconds": 3600, "endpoint": "suite.compat.windows"}
        day = {"limit": 9, "seconds": 86400, "endpoint": "suite.compat.windows"}
        called = rate_limit(**hour)(rate_limit(**day)(lambda: "answered"))
        request = patch.object(
            frappe.local, "request", EnvironBuilder(method="POST").get_request(), create=True
        )
        request.start()
        self.addCleanup(request.stop)
        address = patch.object(frappe.local, "request_ip", "203.0.113.9", create=True)
        address.start()
        self.addCleanup(address.stop)
        for seconds in (3600, 86400):
            key = frappe.cache.make_key("rl:suite.compat.windows:203.0.113.9") + f":{seconds}".encode()
            frappe.cache.delete(key)
            self.addCleanup(frappe.cache.delete, key)

        self.assertEqual([called(), called()], ["answered", "answered"])
        self.assertRaises(frappe.RateLimitExceededError, called)

    def test_a_private_file_is_sent_under_the_name_it_is_given(self):
        from frappe.utils.response import send_private_file

        kept = frappe.get_site_path("private", "suite-compat.zip")
        with open(kept, "wb") as file:
            file.write(b"zip")
        self.addCleanup(os.remove, kept)
        request = patch.object(frappe.local, "request", EnvironBuilder().get_request(), create=True)
        request.start()
        self.addCleanup(request.stop)

        sent = send_private_file("suite-compat.zip", "someone@example.test 2026-12-29.zip")

        self.assertIn("someone@example.test 2026-12-29.zip", sent.headers["Content-Disposition"])

    def test_a_counter_named_by_its_endpoint_is_shared_by_every_way_in(self):
        # `dynamic_rate_limit` names the counter itself (`endpoint=`), so a method asked by its path and by its name
        # spends one allowance. Frappe 15's own decorator has no such argument, and died on it.
        from unittest.mock import patch

        from frappe.rate_limiter import rate_limit
        from frappe.utils import set_request

        endpoint = f"compat.endpoint.{frappe.generate_hash(length=6)}"

        def by_path():
            return "path"

        def by_name():
            return "name"

        limits = {"limit": 2, "seconds": 60, "ip_based": False, "user_based": True, "endpoint": endpoint}
        by_path, by_name = rate_limit(**limits)(by_path), rate_limit(**limits)(by_name)
        self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
        set_request(method="POST", path="/api/suite/files")
        with patch.object(frappe.local, "form_dict", frappe._dict()):
            self.assertEqual([by_path(), by_name()], ["path", "name"])
            self.assertRaises(frappe.RateLimitExceededError, by_path)
            self.assertRaises(frappe.RateLimitExceededError, by_name)

    def test_a_key_written_through_the_cache_wrapper_gets_a_time_to_live(self):
        key = "suite-compat-expire-key"
        frappe.cache.set_value(key, "x")
        try:
            frappe.cache.expire_key(key, 100)
            ttl = frappe.cache.ttl(frappe.cache.make_key(key))
            self.assertTrue(0 < ttl <= 100)
        finally:
            frappe.cache.delete_value(key)

    def test_a_session_is_ended_by_its_stored_id(self):
        # Frappe 15 stores the id itself, Frappe 16 a hash of it: the callers of Suite name the stored one on both.
        from frappe import sessions

        raw = f"compat-{frappe.generate_hash(length=20)}"
        stored = sessions.hash_sid(raw)
        frappe.db.sql(
            "insert into `tabSessions` (`user`, `sid`, `sessiondata`, `lastupdate`, `status`)"
            " values ('Guest', %s, '{}', now(), 'Active')",
            stored,
        )
        self.assertEqual(frappe.db.count("Sessions", {"sid": stored}), 1)
        sessions.delete_session(sid_hash=stored, user="Guest", reason="compat")
        self.assertEqual(frappe.db.count("Sessions", {"sid": stored}), 0)

    def test_what_a_page_reads_of_a_session_does_not_open_it(self):
        from frappe.sessions import hash_sid

        from suite.frappe_compat import shown_session_id

        raw = "compat-raw-session-id"
        self.assertNotEqual(shown_session_id(hash_sid(raw)), raw)

    def test_a_value_is_read_past_the_copy_of_this_request(self):
        import pickle

        key = "suite-compat-local-cache"
        self.addCleanup(frappe.cache.delete_value, key)
        frappe.cache.set_value(key, "mine")
        # another process writes: Redis changes, the copy of this request does not
        frappe.cache.set(frappe.cache.make_key(key), pickle.dumps("theirs"))
        self.assertEqual(frappe.cache.get_value(key), "mine")
        self.assertEqual(frappe.cache.get_value(key, use_local_cache=False), "theirs")

    def test_a_single_value_can_be_read_under_a_lock(self):
        locked = frappe.db.get_single_value("System Settings", "country", for_update=True)
        self.assertEqual(locked, frappe.db.get_single_value("System Settings", "country"))

    def test_a_refusal_by_name_is_a_permission_error(self):
        with self.assertRaises(frappe.PermissionError):
            frappe.throw_permission_error()

    def test_a_password_already_in_use_is_told_apart(self):
        from frappe.utils.password import is_password_reused, update_password

        user = "suite-compat-reuse@example.test"
        update_password(user, "the-first-password")
        self.addCleanup(
            frappe.db.delete, "__Auth", {"doctype": "User", "name": user, "fieldname": "password"}
        )
        self.assertTrue(is_password_reused(user, "the-first-password"))
        self.assertFalse(is_password_reused(user, "another-password"))

    def test_the_bytes_of_a_file_are_given_as_they_are(self):
        for written in ("\ufeffPrix : 12.50 CHF — été\r\n".encode(), b"\xff\xfe\x00binary"):
            file = frappe.get_doc(
                {"doctype": "File", "file_name": "suite-compat.txt", "content": written, "is_private": 1}
            ).insert(ignore_permissions=True)
            self.addCleanup(frappe.delete_doc, "File", file.name, force=True, ignore_missing=True)
            self.assertEqual(frappe.get_doc("File", file.name).get_content(encodings=()), written)

    def test_the_tables_of_the_logs_are_those_of_the_site(self):
        from frappe.utils.logging import log_table

        qb, log = log_table("Error Log")
        self.assertIsNotNone(qb.from_(log).select(log.name).limit(1).run())
