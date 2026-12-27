# //// Neoffice — added file (no upstream equivalent): what a visitor still opens where the company shows no website.
"""A closed website closes its pages, not the work: every address the suite serves is an application's mount or declared open."""

from frappe.tests import UnitTestCase

from suite import hooks

MOUNT = "/<path:app_path>"
# //// Neoffice — the online booking has a switch of its own (neoffice_theme/booking/widget.py), which decides for /book
DECIDED_ELSEWHERE = {"book"}


class TestOpenWhileTheWebsiteIsClosed(UnitTestCase):
    def setUp(self):
        self.addresses = [rule["from_route"] for rule in hooks.website_route_rules]
        self.mounts = {
            address[: -len(MOUNT)].strip("/") for address in self.addresses if address.endswith(MOUNT)
        }
        self.open = self.mounts | set(hooks.website_maintenance_open_routes)

    def test_every_address_is_an_applications_or_declared_open(self):
        first_words = {address.strip("/").split("/")[0] for address in self.addresses}
        self.assertEqual(set(), first_words - self.open - DECIDED_ELSEWHERE)

    def test_a_shared_link_and_the_office_editors_reach_their_page(self):
        for address in ("l", "wopi"):
            self.assertIn(address, self.open)
        # //// Neoffice — frappe asks again with the page the address leads to
        for page in ("drive_link", "wopi_handler"):
            self.assertIn(page, {rule["to_route"] for rule in hooks.website_route_rules})
            self.assertIn(page, self.open)
