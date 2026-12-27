from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from suite.composition.http import SKILLS
from suite.composition.tests.http_conformance import HttpConformanceMixin
from suite.sheets.http import routes
from suite.sheets.http.framework import HTTP


def setUpModule():
    if not getattr(frappe.local, "initialised", False):
        frappe.init(site="")


class TestHttpConformance(HttpConformanceMixin, UnitTestCase):
    HTTP = HTTP


class TestAgentGuide(IntegrationTestCase):
    def test_a_guest_reads_the_guide_as_markdown_with_this_sites_address(self):
        frappe.set_user("Guest")
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.is_whitelisted(routes.agent_guide)

        # //// Neoffice — Frappe 15's `get_url` appends `:<webserver_port>` to a host that has no port unless the site
        # //// is a production one (`restart_supervisor_on_update` / `restart_systemd_on_update`); the CI site is
        # //// a dev site with a port. Declare the site as a production one, as a customer's is. Drop at Frappe 16.
        with patch.dict(
            frappe.local.conf,
            {"host_name": "https://agents.example.test", "restart_supervisor_on_update": 1},
        ):
            answer = routes.agent_guide()

        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.mimetype, "text/markdown")
        self.assertIn("frappectl auth login https://agents.example.test`", answer.get_data(as_text=True))

    def test_the_guide_and_the_skill_name_the_api_version_the_site_answers(self):
        answer = routes.agent_guide()
        skill = (SKILLS / "suite-sheets" / "SKILL.md").read_text(encoding="utf-8")

        self.assertEqual(answer.headers["X-Sheets-Api-Version"], str(routes.API_VERSION))
        self.assertTrue(
            answer.get_data(as_text=True).startswith(f"Sheets API version {routes.API_VERSION}\n")
        )
        self.assertIn(f"This skill is for Sheets API version {routes.API_VERSION}.", skill)
