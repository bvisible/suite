# //// Neoffice — added file (no upstream equivalent).
"""Every `after_request` hook runs, also when the request ends before its handler.

The requests go through Frappe's whole request path. Frappe 15 calls the
`after_request` hooks of a request that failed before its `before_request` hooks
ran, and with no response when it ended on an HTTP exception. A hook that raises
makes Frappe skip all the ones left.
"""

from __future__ import annotations

from unittest import mock

import frappe
import frappe.app
from frappe.tests import IntegrationTestCase
from frappe.tests.test_api import make_request
from frappe.utils import get_test_client
from werkzeug.test import TestResponse


def open_url(path: str, method: str) -> TestResponse:
    return make_request(target=get_test_client().open, args=(path,), kwargs={"method": method})


class TestAfterRequestHooks(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        # Frappe logs what a hook raises and goes on, so the error is caught here on its way to that log.
        self.raised: list[Exception] = []
        run_hooks = frappe.app.run_after_request_hooks

        def run_hooks_and_note(request, response):
            try:
                run_hooks(request, response)
            except Exception as error:
                self.raised.append(error)
                raise

        self.enterContext(mock.patch("frappe.app.run_after_request_hooks", run_hooks_and_note))

    def test_a_request_refused_before_its_hooks_still_gets_the_drive_policy(self):
        refused = mock.patch("frappe.app.HTTPRequest", side_effect=frappe.SessionStopped("Session Stopped"))
        with refused:
            response = open_url("/api/method/ping", "GET")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.raised, [])
        self.assertIn("frame-ancestors", response.headers["Content-Security-Policy"])

    def test_a_request_that_ends_on_an_http_exception_runs_every_hook(self):
        response = open_url("/nothing-is-served-here", "DELETE")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.raised, [])
