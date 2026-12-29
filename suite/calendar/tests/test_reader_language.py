# //// Neoffice — added file (no upstream equivalent): the tests of the language of the calendar's e-mails, see
# //// ../reader_language.py. The catalogue of the site is not relied on (the CI's site speaks English): the French words
# //// asserted here are given by the test.
"""An e-mail of the calendar is written in the language of the person who reads it, and so are its dates."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from suite.calendar.api.rsvp import _format_event_when
from suite.calendar.booking import mails
from suite.calendar.doctype.calendar_event import invitations

FRENCH = {
    "Cancelled": "Annulé",
    "When": "Quand",
    "Was": "Était prévu",
    "Need to change it?": "Besoin de modifier ?",
    "Reschedule": "Reprogrammer",
    "Your code for {0}": "Votre code pour {0}",
    "Your code to book": "Votre code de réservation",
    "Invitation: {0}": "Invitation : {0}",
    "Updated: {0}": "Modifié : {0}",
    "Cancelled: {0}": "Annulé : {0}",
    '{0} responded "{1}": {2}': "{0} a répondu « {1} » : {2}",
    "{0} invited you to": "{0} vous invite à",
    "{0} to {1}": "{0} à {1}",
    "Will you attend?": "Serez-vous présent ?",
    "Yes": "Oui",
    "Maybe": "Peut-être",
    "No": "Non",
}
EVENT = {"title": "Visite", "start": "2026-12-30T14:30:00", "duration": "PT45M", "timeZone": "Europe/Zurich"}


def _catalogue(lang: str) -> dict:
    return FRENCH if lang == "fr" else {}


class TestReaderLanguage(IntegrationTestCase):
    def setUp(self):
        before = frappe.local.lang
        self.addCleanup(setattr, frappe.local, "lang", before)
        frappe.local.lang = "en"
        catalogue = patch("frappe.translate.get_all_translations", side_effect=_catalogue)
        catalogue.start()
        self.addCleanup(catalogue.stop)

    def test_the_booker_reads_the_language_of_the_page_and_the_host_their_own(self):
        read = self._booking_mails("booked", lang="fr", host="en")

        self.assertEqual(read, {"booker": "fr", "host": "en"})
        self.assertEqual(self._booking_mails("booked", lang="en", host="fr"), {"booker": "en", "host": "fr"})
        self.assertEqual(self._booking_mails("host_cancelled", lang=None, host="fr"), {"booker": "fr"})
        self.assertEqual(frappe.local.lang, "en")

    def test_the_language_of_the_page_goes_with_the_job(self):
        frappe.local.lang = "fr"
        with patch.object(frappe, "enqueue") as enqueue:
            mails.enqueue("BOOK-1", "booked")
            mails.enqueue_code("PAGE-1", "colette.favre@example.com", "123456")
            mails.enqueue("BOOK-1", "host_cancelled")

        self.assertEqual([call.kwargs["lang"] for call in enqueue.call_args_list], ["fr", "fr", None])

    def test_the_time_of_a_booking_is_written_as_its_reader_writes_it(self):
        self.assertEqual(
            mails._when("2026-12-30 13:30:00", "Europe/Zurich"), "Wednesday, 30 Dec 2026, 02:30 PM"
        )
        frappe.local.lang = "fr"
        self.assertEqual(
            mails._when("2026-12-30 13:30:00", "Europe/Zurich"), "mercredi 30 décembre 2026, 14:30"
        )

    def test_the_booking_email_has_no_word_of_another_language(self):
        frappe.local.lang = "fr"
        sender = mails._Sender(address="agenda@example.com", name="Colette Favre")
        booked = self._booker_page(sender, cancelled=False)
        cancelled = self._booker_page(sender, cancelled=True)

        for word in ("Quand", "Besoin de modifier ?", "Reprogrammer"):
            self.assertIn(word, booked)
        self.assertIn("Annulé", cancelled)
        self.assertIn("Était prévu", cancelled)
        self.assertIn('<html lang="fr">', booked)
        code = mails._render("booking_code", sender, title="Visite", code="123456")
        self.assertIn("Votre code de réservation", code)

    def test_an_invitation_is_written_in_the_language_of_the_person_invited(self):
        frappe.local.lang = "fr"
        subject, html = invitations._render("invite", EVENT, "agenda@example.com", "Colette Favre", None, {})

        self.assertEqual(subject, "Invitation : Visite")
        self.assertIn("Colette Favre vous invite à", html)
        self.assertIn("mercredi 30 décembre 2026, 14:30 à 15:15", html)
        self.assertIn("Quand", html)
        self.assertIn('<html lang="fr">', html)

        frappe.local.lang = "en"
        subject, html = invitations._render("invite", EVENT, "agenda@example.com", "Colette Favre", None, {})
        self.assertEqual(subject, "Invitation: Visite")
        self.assertIn("Colette Favre invited you to", html)
        self.assertIn("Wednesday, 30 Dec 2026, 02:30 PM to 03:15 PM", html)

    def test_an_answer_is_named_in_the_language_of_the_organizer(self):
        frappe.local.lang = "fr"
        subject, _html = invitations._render_response(
            EVENT,
            "agenda@example.com",
            "Colette Favre",
            "luc.rochat@example.com",
            "Luc Rochat",
            ("Maybe", "maybe"),
        )

        self.assertEqual(subject, "Luc Rochat a répondu « Peut-être » : Visite")

    def test_a_booking_is_with_a_person_and_not_at_a_house(self):
        frappe.local.lang = "fr"
        catalogue = {
            "{0} with {1}": "{0} chez {1}",
            "{0} with {1}:A booking and a person": "{0} avec {1}",
        }
        doc = SimpleNamespace(booking_page="no-such-page")
        sender = mails._Sender(address="agenda@example.com", name="Colette Favre")
        with patch.dict(FRENCH, catalogue):
            self.assertTrue(mails._title(doc, sender).endswith(" avec Colette Favre"))

    def test_a_title_with_a_brace_is_written_as_it_is(self):
        subject, _html = invitations._render(
            "cancel", {**EVENT, "title": "{{ 7 * 7 }} {x}"}, "agenda@example.com", "Colette Favre", None, {}
        )

        self.assertEqual(subject, "Cancelled: {{ 7 * 7 }} {x}")

    def test_the_language_of_an_address_is_its_accounts_else_its_senders(self):
        from suite.calendar.reader_language import language_of

        with patch("suite.calendar.reader_language.get_user_lang", return_value="de"):
            self.assertEqual(language_of("nobody.here@example.com", "Administrator"), "de")
            before = frappe.db.get_value("User", "Guest", "language")
            self.addCleanup(frappe.db.set_value, "User", "Guest", "language", before, update_modified=False)
            frappe.db.set_value("User", "Guest", "language", "fr", update_modified=False)
            self.assertEqual(
                language_of(frappe.db.get_value("User", "Guest", "email"), "Administrator"), "fr"
            )

    def test_a_language_suite_has_no_words_in_is_answered_in_english(self):
        from suite.calendar import reader_language

        with patch.object(reader_language, "get_locales", return_value=["fr"]):
            for lang, expected in (("de", "en"), ("fr", "fr"), ("fr-CH", "fr-CH"), ("en", "en")):
                with reader_language.speaking(lang):
                    self.assertEqual(frappe.local.lang, expected, lang)
        self.assertEqual(frappe.local.lang, "en")

    def test_the_answer_page_says_the_language_it_is_written_in(self):
        from suite.www import event_rsvp

        frappe.local.lang = "fr"
        with patch.object(frappe, "form_dict", frappe._dict()):
            self.assertEqual(event_rsvp.get_context(frappe._dict()).lang, "fr")

    def test_an_all_day_event_has_its_day_alone(self):
        frappe.local.lang = "fr"
        self.assertEqual(
            invitations._format_when({**EVENT, "start": "2026-12-30T00:00:00", "showWithoutTime": True}),
            "mercredi 30 décembre 2026",
        )

    def test_the_answer_page_writes_the_date_as_its_reader(self):
        self.assertEqual(_format_event_when(EVENT), "Wed, 30 Dec · 2:30 PM (Europe/Zurich)")
        frappe.local.lang = "fr"
        self.assertEqual(_format_event_when(EVENT), "mer. 30 déc. · 14:30 (Europe/Zurich)")

    def _booking_mails(self, kind: str, lang: str | None, host: str) -> dict[str, str]:
        """The language each copy of a booking's e-mail is written in."""

        read = {}
        doc = SimpleNamespace(host="host@example.com", calendar="account|calendar")

        def _to_booker(*args):
            read["booker"] = frappe.local.lang

        def _to_host(*args):
            read["host"] = frappe.local.lang

        with (
            patch.object(frappe, "get_doc", return_value=doc),
            patch.object(mails, "_account_sender", return_value=SimpleNamespace(email="a@example.com")),
            patch.object(mails, "_to_booker", _to_booker),
            patch.object(mails, "_to_host", _to_host),
            patch.object(mails, "get_user_lang", return_value=host),
            patch("suite.calendar.booking.busy.acting_as"),
        ):
            mails.send("BOOK-1", kind, lang=lang)
        return read

    def _booker_page(self, sender, cancelled: bool) -> str:
        return mails._render(
            "booking_booker",
            sender,
            eyebrow="",
            title="Visite",
            when=mails._when("2026-12-30 13:30:00", "Europe/Zurich"),
            timezone="Europe/Zurich",
            organizer_name=sender.name,
            organizer_email=sender.address,
            meet=None,
            cancelled=cancelled,
            by_host=False,
            reason="",
            reschedule_url="https://example.com/reschedule",
            cancel_url="https://example.com/cancel",
        )
