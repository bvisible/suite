# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import patch

import frappe
import sentry_sdk
from frappe.tests import UnitTestCase

from suite.suite_core import build

TAG_HOOK = "suite.suite_core.build.tag_error_reports"


# //// Neoffice — `isolation_scope()` and `Scope.set_client()` are Sentry SDK 2; Frappe 15 pins SDK 1.45, where a
# //// `Hub` built on the client is the scope of its own. Same isolation, the SDK the site runs. Drop at Frappe 16.
@contextmanager
def isolated_scope_with(client):
    if hasattr(sentry_sdk, "isolation_scope"):
        with sentry_sdk.isolation_scope() as scope:
            scope.set_client(client)
            yield
    else:
        with sentry_sdk.Hub(client):
            yield


class BackendErrorReports(UnitTestCase):
    """A backend Sentry event names the Suite version that raised it."""

    def test_an_error_in_a_job_reports_the_suite_version(self) -> None:
        events: list[dict] = []
        client = sentry_sdk.Client(
            dsn="https://key@sentry.invalid/1",
            before_send=lambda event, hint: events.append(event),
        )

        # //// Neoffice — a scope that holds the client on the SDK Frappe 15 pins too (see `isolated_scope_with`)
        with patch.object(build, "__version__", "9.8.7"), isolated_scope_with(client):
            frappe.call(TAG_HOOK, method="a.job", kwargs={}, transaction_type="job")
            sentry_sdk.capture_message("the job failed")

        self.assertEqual(events[0].get("tags", {}).get("suite_version"), "9.8.7")
