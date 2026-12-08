# //// Neoffice — added file (no upstream equivalent)
import frappe
from frappe.tests import IntegrationTestCase

from suite.drive.api.files import search


class TestSearchReadsOperatorsAsText(IntegrationTestCase):
    """What is typed in the search bar is text, never the full-text query syntax (maintenance#3079)."""

    def test_an_address_and_punctuation_are_searched_without_an_error(self):
        for typed in ("someone@example.com", "a-b (c)", '"quoted" +word -other ~near <low >high *', "@"):
            with self.subTest(typed=typed):
                # an error is swallowed and returned as {"error": ...}, so the shape is the proof
                self.assertIsInstance(search(typed), list)
