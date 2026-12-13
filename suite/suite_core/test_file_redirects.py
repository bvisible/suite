"""A public file's redirect must reach the browser as `private`.

The requests go through Frappe's whole request path; only the file lookup is
replaced, with the answer Frappe gives for a file in object storage.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from unittest import mock

# //// Neoffice — the setUp below reads the site config through `frappe`
import frappe
from frappe.tests import IntegrationTestCase
from frappe.tests.test_api import make_request
from frappe.utils import get_test_client
from werkzeug.test import TestResponse
from werkzeug.utils import redirect
from werkzeug.wrappers import Response

SIGNED_LINK = "https://bucket.example.test/blob?X-Amz-Expires=3600"


def signed_redirect(path: str) -> Response:
    response = redirect(SIGNED_LINK, 302)
    response.headers["Cache-Control"] = "public, max-age=1800"
    return response


def file_bytes(path: str) -> Response:
    return Response(b"bytes", headers={"Cache-Control": "public, max-age=1800"})


def get(path: str) -> TestResponse:
    return make_request(target=get_test_client().open, args=(path,), kwargs={"method": "GET"})


class TestFileRedirectCaching(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        # //// Neoffice — Frappe 15 mounts `/files/…` and `/private/files/…` on `frappe.storage` only when the site
        # //// key `storage_v2` is set (Frappe 16 always does); without it the routes below answer 404 or 403 from the
        # //// stock handlers. The request runs on its own thread and rebuilds `frappe.conf` from the site config, so
        # //// the key is added to what that read returns, for the length of each test. Drop at Frappe 16.
        real_site_config = frappe.get_site_config

        def with_storage_v2(*args, **kwargs):
            return frappe._dict({**real_site_config(*args, **kwargs), "storage_v2": 1})

        self.enterContext(mock.patch("frappe.get_site_config", with_storage_v2))

    def test_public_file_redirect_leaves_as_private_with_its_max_age(self):
        with mock.patch("frappe.storage.serve.serve_public_file", signed_redirect):
            response = get("/files/blob/logo.png")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], SIGNED_LINK)
        self.assertEqual(response.headers["Cache-Control"], "private, max-age=1800")

    def test_public_file_served_directly_stays_public(self):
        with mock.patch("frappe.storage.serve.serve_public_file", file_bytes):
            response = get("/files/blob/logo.png")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "public, max-age=1800")

    def test_redirect_outside_public_files_keeps_its_header(self):
        with mock.patch("frappe.storage.serve.serve_private_file", signed_redirect):
            response = get("/private/files/blob/report.pdf")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Cache-Control"], "public, max-age=1800")
