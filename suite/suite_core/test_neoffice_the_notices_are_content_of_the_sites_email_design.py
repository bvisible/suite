# //// Neoffice — added file (no upstream equivalent): every e-mail the suite hands to frappe.sendmail is the CONTENT of
# //// the site's one e-mail design, never a second design inside it (neoffice-maintenance#3879, #3877).
"""The suite's notices are content of the site's e-mail design.

Upstream writes each of them as a whole card: its own grey page, a table fixed at 600 px, its own logo and footer. Inside
the site's design that made two frames one in the other, and on a phone the inner 600 px cut the text and the button off.
The Drive's two e-mails were redone on 06.12.2026; their tests left with the tests of the Drive layer v0.1.0 replaced, so
they are here with the others. The calendar's invitations are not concerned: it builds and sends those messages itself.

At a merge: a new template sent through `suite_email` joins `BODIES`.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14): drop it at 3.14.
from __future__ import annotations

import re
from unittest.mock import patch

import frappe
from frappe.email.email_body import get_formatted_html
from frappe.tests import IntegrationTestCase
from frappe.utils.jinja import get_email_from_template
from lxml import html as lxml_html

from suite.calendar.doctype.calendar_event import invitations

LINK = "https://example.com/here"
BODIES = {
    "a file shared": (
        "drive_share",
        {"message": 'Ana shared "report.pdf" with you', "type": "file", "link": LINK, "button": "Open"},
    ),
    "a Drive invitation": ("drive_invitation", {"invite_link": LINK, "user": "ana@example.com"}),
    "an export finished": (
        "generic",
        {
            "title": "Mail Data Export Completed",
            "description": "View details",
            "button": "View",
            "link": LINK,
        },
    ),
    "a code to type": ("generic", {"title": "Your verification code is 123456.", "description": "Enter it"}),
    "a new password": ("reset_password", {"link": LINK}),
    "an account invitation": (
        "account_invitation",
        {
            "heading": "Ana invited you to join Acme on Suite",
            "description": "Accept the invitation",
            "button": "Accept invitation",
            "link": LINK,
            "note": "If you did not expect this invitation, you can ignore this email.",
            "footer": "Sent by Suite on behalf of Acme.",
        },
    ),
}
WITHOUT_BUTTON = {"a code to type", "an answer to an invitation"}
# A phone is 320 px wide at the least, and the site's envelope keeps about 90 px of margin on each side of its content.
PHONE_SAFE_WIDTH = 200
TAP_TARGET = 44  # px: the smallest height a finger hits reliably (Apple, Material)
WIDTH_ATTRIBUTE = re.compile(r"^\s*(\d+)\s*(?:px)?\s*$")
WIDTH_IN_STYLE = re.compile(r"(?:^|;)\s*(?:min-|max-)?width\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)
DOCUMENT_TAG = re.compile(r"<\s*(?:html|head|body)\b|<!doctype", re.IGNORECASE)


def wide_elements(markup: str, limit: int = PHONE_SAFE_WIDTH) -> int:
    """How many elements of `markup` fix a width, in pixels, wider than `limit`."""

    count = 0
    for element in lxml_html.document_fromstring(markup).iter():
        if not isinstance(element.tag, str):  # a comment, the mail clients' conditional blocks included
            continue
        widths = [float(m) for m in WIDTH_IN_STYLE.findall(element.get("style") or "")]
        attribute = WIDTH_ATTRIBUTE.match(element.get("width") or "")
        if attribute:
            widths.append(float(attribute.group(1)))
        if widths and max(widths) > limit:
            count += 1
    return count


def answer_to_an_invitation(**kwargs) -> str:
    """The e-mail the organizer gets when a guest answers, as `_render_response` makes it."""

    event = {
        "title": "Site visit",
        "start": "2026-12-28T10:00:00",
        "timeZone": "Europe/Zurich",
        "duration": "PT1H",
    }
    people = ("organizer@example.com", "Olga Organizer", "guest@example.com", "Gil Guest", ("Yes", "yes"))
    return invitations._render_response(event, *people, **kwargs)[1]


class TestTheNoticesAreContentOfTheSitesEmailDesign(IntegrationTestCase):
    def bodies(self):
        rendered = {name: get_email_from_template(*notice)[0] for name, notice in BODIES.items()}
        return {**rendered, "an answer to an invitation": answer_to_an_invitation()}

    def test_a_notice_is_a_fragment_with_no_page_header_nor_footer_of_its_own(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                self.assertIsNone(DOCUMENT_TAG.search(body), "the design of the site is the only document")
                self.assertNotIn("<img", body, "a second logo: the design shows the company's")
                self.assertNotIn("#f3f3f3", body, "a second grey page inside the design's white card")
                self.assertNotIn("This email was sent by", body, "a second footer")

    def test_a_notice_fixes_no_width_a_phone_cannot_hold(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                self.assertEqual(wide_elements(body), 0, "a fixed width wider than a phone's content area")

    def test_inside_the_design_a_notice_adds_no_fixed_width_nor_document(self):
        design_alone = wide_elements(get_formatted_html("Subject", "<p>Hello</p>"))
        for name, body in self.bodies().items():
            with self.subTest(name):
                email = get_formatted_html("Subject", body)
                self.assertEqual(wide_elements(email), design_alone)
                self.assertEqual(len(re.findall(r"<html\b", email, re.IGNORECASE)), 1)

    def test_the_button_is_a_tap_target_and_leads_where_the_notice_says(self):
        for name, body in self.bodies().items():
            with self.subTest(name):
                buttons = lxml_html.document_fromstring(body).xpath("//a[contains(@style, 'inline-block')]")
                if name in WITHOUT_BUTTON:
                    self.assertEqual(buttons, [], "a button that leads nowhere")
                    continue
                (button,) = buttons
                self.assertEqual(button.get("href"), LINK)
                self.assertTrue(button.text_content().strip())
                parts = (part.partition(":") for part in button.get("style").split(";") if part)
                style = {
                    key.strip().lower(): float(re.match(r"\s*([\d.]+)|", value).group(1) or 0)
                    for key, _, value in parts
                }
                self.assertGreaterEqual(2 * style["padding"] + style["line-height"], TAP_TARGET)
                self.assertGreaterEqual(style["font-size"], 15)

    def test_each_notice_says_what_it_is_about(self):
        bodies = self.bodies()
        for name, said in {
            "an export finished": "Mail Data Export Completed",
            "a code to type": "Your verification code is 123456.",
            "an account invitation": "Ana invited you to join Acme on Suite",
            "an answer to an invitation": "Site visit",
        }.items():
            with self.subTest(name):
                self.assertIn(said, bodies[name])

    def test_the_answer_the_calendar_sends_itself_keeps_its_own_page(self):
        """The iTIP REPLY is a message the calendar builds: nothing wraps it, so it needs its page and its logo."""
        html = answer_to_an_invitation(logo_src_attr='src="cid:eventlogo"')
        self.assertTrue(html.lstrip().startswith("<!DOCTYPE html>"))
        self.assertIn('src="cid:eventlogo"', html)
        self.assertEqual(html.count("Gil Guest"), answer_to_an_invitation().count("Gil Guest"))

    def test_the_new_password_notice_is_in_the_readers_words(self):
        """Upstream wrote its body in English, under a subject that was translated."""
        real = frappe.translate.get_all_translations
        words = {
            "Reset Password": "Ein Knopf",
            "Click the button below to choose a new password.": "Ein Satz",
        }
        with patch("frappe.translate.get_all_translations", lambda lang: {**real(lang), **words}):
            body = get_email_from_template("reset_password", {"link": LINK})[0]
        self.assertIn("Ein Knopf", body)
        self.assertIn("Ein Satz", body)
