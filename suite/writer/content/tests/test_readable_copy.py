# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe.utils.html_utils as html_utils
import nh3
import pycrdt

# //// Neoffice — what `sanitized_by_frappe` below builds the Frappe 16 sanitizer from
from bleach_allowlist import bleach_allowlist
from frappe.tests import UnitTestCase
from frappe.utils.html_utils import (
    acceptable_attributes,
    acceptable_elements,
    mathml_elements,
    sanitize_html,
    svg_attributes,
    svg_elements,
)

from suite.content import copies
from suite.writer import content as writer_content


def linked_state() -> bytes:
    doc = pycrdt.Doc()
    body = doc.get("default", type=pycrdt.XmlFragment)
    paragraph = body.children.append(pycrdt.XmlElement("paragraph"))
    text = paragraph.children.append(pycrdt.XmlText())
    text.insert(0, "See ")
    text.insert(4, "the plan", {"link": {"href": "https://example.com/plan"}})
    body.children.append(pycrdt.XmlElement("image", {"src": "/private/files/chart.png"}))
    return doc.get_update()


HTML = '<p>See <a href="https://example.com/plan">the plan</a></p><img src="/private/files/chart.png">'


# //// Neoffice — Frappe 16 cleans with nh3 (`_HTML_SANITIZER`); Frappe 15's `sanitize_html` is bleach, which escapes what
# //// it refuses, keeps no `gap` and rewrites `style`, so it cannot be the reference for a copy cleaned the way v16 does.
# //// On Frappe 15 the reference is v16's own nh3 configuration, built from the same allow-lists. Drop the second branch
# //// at Frappe 16.
def sanitized_by_frappe(html: str) -> str:
    """What Frappe's own `sanitize_html` makes of `html`."""
    if hasattr(html_utils, "_HTML_SANITIZER"):
        return sanitize_html(html)
    return nh3.Cleaner(
        tags=set(acceptable_elements)
        | set(svg_elements)
        | set(mathml_elements)
        | {"html", "head", "meta", "link", "body", "o:p"},
        attributes={"*": set(acceptable_attributes) - {"rel"}, "svg": set(svg_attributes) - {"rel"}},
        generic_attribute_prefixes={"data-"},
        strip_comments=False,
        filter_style_properties=set(bleach_allowlist.all_styles) | {"gap", "row-gap"},
        url_schemes=nh3.ALLOWED_URL_SCHEMES | {"cid"},
    ).clean(html)


class TestReadableCopy(UnitTestCase):
    def test_a_copy_with_every_character_link_and_image_of_the_state_matches_it(self):
        self.assertTrue(
            writer_content.EDITOR.readable_copy.is_html_complete(linked_state(), HTML, "See the plan")
        )

    def test_a_copy_missing_a_character_does_not_match(self):
        self.assertFalse(
            writer_content.EDITOR.readable_copy.is_html_complete(linked_state(), HTML, "See the pan")
        )

    def test_a_copy_missing_a_link_or_an_image_does_not_match(self):
        no_link = '<p>See the plan</p><img src="/private/files/chart.png">'
        no_image = '<p>See <a href="https://example.com/plan">the plan</a></p>'
        for html in (no_link, no_image):
            with self.subTest(html=html):
                self.assertFalse(
                    writer_content.EDITOR.readable_copy.is_html_complete(linked_state(), html, "See the plan")
                )

    def test_cleans_a_copy_without_embeds_as_frappe_does(self):
        html = (
            '<h1 style="color: red; position: fixed; gap: 4px">Plan</h1>'
            '<p class="lead" data-id="1" onclick="steal()">See <a href="https://example.com" target="_blank">it</a>'
            ' <a href="javascript:steal()">this</a> <a href="mailto:ann@example.com">mail</a>'
            ' <img src="/files/chart.png" alt="Chart" width="10" onerror="steal()"> <img src="cid:part1"></p>'
            "<script>steal()</script><style>p { color: red }</style>"
            '<table><tr><td colspan="2" style="background-image: url(x)">Cell</td></tr></table>'
            '<svg><circle r="1"></circle></svg><object data="/x"></object><!-- note -->'
        )

        clean, _ = copies.cleaned(html)

        # //// Neoffice — Frappe 16's sanitizer, whichever Frappe runs (see `sanitized_by_frappe`)
        self.assertEqual(clean, sanitized_by_frappe(html))
