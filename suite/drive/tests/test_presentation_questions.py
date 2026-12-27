# //// Neoffice — added file (no upstream equivalent): the questions asked on a shared presentation
# //// (suite/drive/presentation/questions.py, maintenance#2337): what Nora may read for a link, an answer she is sure
# //// of and one she is not, the person who answers, the answers kept for the next people, and who reads the questions.
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import frappe
from frappe.tests.roles import as_role
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_datetime

from suite.drive._core.access import grant
from suite.drive._core.roles import READ
from suite.drive.http.tests import local_attribute
from suite.drive.presentation import api
from suite.drive.presentation import questions as asking
from suite.drive.webdav.tests.utils import (
    drop_nodes,
    file_node,
    folder_node,
    node_principals,
    personal_dav_root,
)
from suite.tests.utils import ensure_user

PREFIX = "np-test-q"
OWNER = "np-test-q-owner@example.com"
STAFF = "np-test-q-staff@example.com"
PORTAL = "np-test-q-portal@example.com"
DECK = """<html><body>
<section class="slide" data-title="Couverture"><h1>Neoffice</h1><p>Le logiciel de votre fiduciaire.</p>
<script>window.secret = 1</script></section>
<section class="slide"><h2>La reprise</h2><p>467 comptes repris sur un seul dossier.</p>
<img src="a.png" alt="écran réel, société fictive"><aside class="notes">Ne pas dire le prix.</aside></section>
</body></html>"""


class TestSlides(TestCase):
    def test_each_slide_has_its_title_its_text_and_its_notes_apart(self):
        slides = asking.extract_slides(DECK)
        self.assertEqual([s["index"] for s in slides], [1, 2])
        self.assertEqual(slides[0]["title"], "Couverture")
        self.assertEqual(slides[1]["title"], "La reprise")
        self.assertIn("467 comptes repris", slides[1]["text"])
        self.assertIn("écran réel, société fictive", slides[1]["text"])
        self.assertNotIn("Ne pas dire le prix", slides[1]["text"])
        self.assertEqual(slides[1]["notes"], "Ne pas dire le prix.")
        self.assertNotIn("window.secret", slides[0]["text"])

    def test_the_parts_of_a_deck_are_named_by_their_first_slide(self):
        html = """<section class="slide" data-title="Couverture"></section>
<section class="slide" data-part="1" data-title="01 Neoservice"></section><section class="slide" data-part="1"></section>
<section class="slide" data-part="2" data-title="02 · WinBiz"></section>"""
        parts = asking.parts_of(asking.extract_slides(html))
        self.assertEqual(
            [(p["label"], p["start"], p["end"]) for p in parts], [("Neoservice", 2, 3), ("WinBiz", 4, 4)]
        )
        self.assertEqual(asking.parts_of(asking.extract_slides(DECK)), [])

    def test_a_reveal_deck_is_read_by_its_top_sections(self):
        html = '<div class="reveal"><div class="slides"><section><h2>Un</h2></section><section><h2>Deux</h2></section></div></div>'
        self.assertEqual([s["title"] for s in asking.extract_slides(html)], ["Un", "Deux"])


class TestSmallTalk(TestCase):
    def test_a_greeting_a_thanks_a_goodbye_and_who_nora_is_are_not_questions(self):
        for text, kind in (
            ("salut", "greeting"),
            ("Bonjour Nora !", "greeting"),
            ("Grüezi", "greeting"),
            ("Merci beaucoup !", "thanks"),
            ("Top merci Nora", "thanks"),
            ("Au revoir", "goodbye"),
            ("Bonne journée", "goodbye"),
            ("D\u2019accord", "ok"),
            ("test", "ok"),
            ("Qui es-tu ?", "who"),
            ("Tu es un robot ?", "who"),
        ):
            self.assertEqual(asking.small_talk(text), kind, text)

    def test_a_question_that_opens_with_a_greeting_is_a_question(self):
        for text in (
            "Salut, est-ce que Neoffice fait la TVA ?",
            "Bonjour, combien ça coûte ?",
            "merci, et pour les salaires ?",
            "Est-ce qu'on peut créer des factures ?",
        ):
            self.assertIsNone(asking.small_talk(text), text)


class TestNames(TestCase):
    TEXT = (
        "Neoffice pour votre fiduciaire. La reprise de WinBiz dans Neoffice, puis WinBiz archivé. "
        "Reprendre vos dossiers. Reprendre sans perte. Nora prépare. Au Nord du canton, le nord. "
        "Écrivez à info@neoffice.ch ou voyez neoffice.ch/fr."
    )

    def test_a_name_is_written_with_a_capital_inside_a_sentence_and_never_in_small_letters(self):
        names, known = asking.names_in(self.TEXT)
        self.assertEqual(
            names, ["WinBiz", "Neoffice"]
        )  # not a verb of a title, not a word also written small
        self.assertIn("nord", known)

    def test_a_brand_its_logo_writes_small_on_every_slide_stays_a_name(self):
        slide = (
            '<section class="slide"><img src="l.svg" alt="neoffice"><p>Le bureau dans Neoffice.</p></section>'
        )
        slides = asking.extract_slides(slide * 3)
        self.assertEqual(slides[0]["alts"], ["neoffice"])
        with patch.object(asking, "deck_slides", return_value=slides):
            names, known = asking.names_of(SimpleNamespace(title="Neoffice pour vous"))
        self.assertIn("Neoffice", names)
        self.assertEqual(
            asking.fix_names("NeoFix fait les salaires ?", names, known), "Neoffice fait les salaires ?"
        )

    def test_a_misheard_name_is_written_as_the_presentation_writes_it(self):
        names, known = asking.names_in(self.TEXT)
        fixed = lambda text: asking.fix_names(text, names, known)  # noqa: E731
        self.assertEqual(fixed("Des factures sur NeoFix ?"), "Des factures sur Neoffice ?")
        self.assertEqual(fixed("Des factures sur Neo office ?"), "Des factures sur Neoffice ?")
        self.assertEqual(fixed("sur Néo-office et NéoOffice"), "sur Neoffice et Neoffice")
        self.assertEqual(fixed("les données de Win Biz"), "les données de WinBiz")
        for kept in (
            "dans le office",
            "Au Nord du canton",
            "Peut-on répondre ?",
            "voir neoffice.ch",
            "écrire à info@neoffice.ch",
            "Neoffice fait les salaires ?",
        ):
            self.assertEqual(fixed(kept), kept)


class TestQuestions(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        cls.folder = _file(f"{PREFIX}-deck", folder=_home(), is_folder=1)
        cls.entry = _file("index.html", folder=cls.folder.name, content=DECK)
        # a member of the staff holds a desk role: with Suite User alone (no desk access) the account is a portal one,
        # and a Neoffice instance takes Suite User from it (neoffice_theme users.keep_desk_roles_off_portal_accounts)
        _user(STAFF, "System User", ("Desk User", "Suite User"))
        _user(PORTAL, "Website User")
        # //// Neoffice — upstream removed the legacy Drive layer, where a member of the staff read every presentation of
        # //// the site; a presentation link now needs the READ right of the one who makes it (`drive.check(…, READ)` in
        # //// Presentation Link). The deck belongs to OWNER, so the team member is given that right on it, as the owner
        # //// shares it in real life. The grant goes with the nodes (`drop_nodes`).
        grant(cls.folder.name, STAFF, READ, node_principals(OWNER), tell_target=False)
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.set_user("Administrator")
        for doctype in (
            "Presentation Question",
            "Presentation Visit",
            "Presentation Viewer",
            "Presentation Link",
        ):
            for name in frappe.get_all(doctype, filters=_ours(doctype), pluck="name"):
                frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
        drop_nodes([cls.entry.name, cls.folder.name])
        for email in (STAFF, PORTAL):
            frappe.delete_doc("User", email, force=True, ignore_permissions=True)
        frappe.db.commit()
        super().tearDownClass()

    def setUp(self):
        frappe.set_user("Administrator")
        self.link = self.new_link()
        self.sent, self.jobs, self.alerts = [], [], []
        patches = (
            # each mail keeps the language it was written in
            patch.object(
                frappe,
                "sendmail",
                side_effect=lambda **kw: self.sent.append({**kw, "lang": frappe.local.lang}),
            ),
            patch.object(frappe, "enqueue", side_effect=lambda *a, **kw: self.jobs.append(kw)),
            patch(
                "frappe.desk.doctype.notification_log.notification_log.enqueue_create_notification",
                side_effect=lambda user, doc: self.alerts.append(user),
            ),
        )
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.visit = self.enter()
        self.alerts.clear()  # the owner is told a new person entered (api._notify_owner): not a question

    def new_link(self, **values):
        return _insert_link(
            {
                "doctype": "Presentation Link",
                "title": f"{PREFIX} link",
                "presentation": self.folder.name,
                "allowed_domains": "firm-example.ch",
                "questions_to": STAFF,
                **values,
            }
        )

    def enter(self, link=None, email="anna@firm-example.ch") -> str:
        link = link or self.link
        with as_role("Guest"):
            api.request_code(link.token, email, "Anna")
            body = self.sent[-1]["message"]
            code = next(p for p in body.replace(">", "<").split("<") if p.isdigit() and len(p) == 6)
            result = api.verify_code(link.token, email, code, "browser-1")
        self.assertTrue(result["ok"])
        self.assertTrue(result["questions"]["enabled"])
        self.assertEqual(result["questions"]["slides"], ["Couverture", "La reprise"])
        return result["visit"]

    def ask(self, text="Combien de comptes ont été repris ?", slide=2, visit=None) -> str:
        with as_role("Guest"):
            result = api.ask(visit or self.visit, text, slide)
        self.assertTrue(result["ok"], result)
        return result["question"]

    def answered_by(self, fake, name):
        with patch.object(asking, "_answerer", return_value=fake):
            asking.answer_question(name)
        return frappe.get_doc("Presentation Question", name)

    def thread(self, visit=None):
        with as_role("Guest"):
            return api.questions(visit or self.visit)["questions"]

    def test_a_greeting_gets_nora_s_word_and_nothing_is_recorded_counted_or_sent(self):
        # 09.11: « salut » went to the presenter, by e-mail
        before = frappe.db.count("Presentation Question", {"link": self.link.name})
        sent, jobs = len(self.sent), len(self.jobs)
        with as_role("Guest"):
            result = api.ask(self.visit, "Salut !", 2)
        self.assertTrue(result["ok"])
        self.assertIn("Nora", result["reply"])
        self.assertNotIn("question", result)
        self.assertEqual(frappe.db.count("Presentation Question", {"link": self.link.name}), before)
        self.assertEqual((len(self.sent), len(self.jobs)), (sent, jobs))

    def test_a_thanks_in_the_preview_is_answered_without_the_model(self):
        called = []
        with patch.object(asking, "_answerer", return_value=lambda **kw: called.append(kw)), as_role("Guest"):
            result = api.preview_ask(self.link.token, self.link.preview_token, "Merci !", 41)
        self.assertEqual((result["ok"], result["sure"], result["small_talk"]), (True, True, "thanks"))
        self.assertTrue(result["answer"])
        self.assertEqual(called, [])

    def test_a_question_is_kept_with_its_slide_and_sent_to_be_answered(self):
        name = self.ask()
        doc = frappe.get_doc("Presentation Question", name)
        self.assertEqual((doc.status, doc.slide, doc.slide_title), ("Asked", 2, "La reprise"))
        self.assertEqual((doc.email, doc.first_name), ("anna@firm-example.ch", "Anna"))
        self.assertEqual(self.jobs[-1]["name"], name)
        self.assertEqual(frappe.db.get_value("Presentation Link", self.link.name, "question_count"), 1)

    def test_nora_reads_the_slides_and_never_the_notes_unless_the_link_lends_them(self):
        lent = {p["id"]: p for p in asking.passages(self.link)}
        self.assertEqual(set(lent), {"S1", "S2"})
        self.link.db_set("nora_reads_notes", 1)
        self.assertIn(
            "N2", {p["id"] for p in asking.passages(frappe.get_doc("Presentation Link", self.link.name))}
        )

    def test_an_answer_nora_is_sure_of_reaches_the_person_with_its_sources(self):
        seen = {}

        def fake(**kwargs):
            seen.update(kwargs)
            return {
                "sure": True,
                "answer": "467 comptes, sur un seul dossier.",
                "sources": ["S2"],
                "reason": "answered",
            }

        doc = self.answered_by(fake, self.ask())
        self.assertEqual(doc.status, "Answered by Nora")
        self.assertEqual(seen["slide"], 2)
        self.assertEqual({p["id"] for p in seen["passages"]}, {"S1", "S2"})
        self.assertEqual(self.thread()[-1]["sources"], ["Slide 2"])
        self.assertEqual(self.thread()[-1]["slides"], [2])  # its chip turns the deck to slide 2
        self.assertNotIn([STAFF], [mail["recipients"] for mail in self.sent])  # nobody has to answer it
        self.assertEqual(self.alerts, [])

    def test_an_answer_nora_is_not_sure_of_waits_for_the_person_who_answers(self):
        fake = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        doc = self.answered_by(fake, self.ask("Combien coûte la reprise ?"))
        self.assertEqual((doc.status, doc.nora_reason), ("Waiting", "price_or_commitment"))
        mail = self.sent[-1]
        self.assertEqual(mail["recipients"], [STAFF])
        self.assertIn("Combien coûte la reprise ?", mail["message"])
        self.assertEqual(self.alerts, [STAFF])
        self.assertEqual(frappe.db.get_value("Presentation Link", self.link.name, "waiting_count"), 1)
        self.assertEqual(self.thread()[-1]["status"], "Waiting")

    def test_a_forwarded_question_carries_the_conversation_before_it(self):
        # 09.11, Jérémy: « on reçoit vraiment la question et la transcription du chat ? » (only the question came)
        sure = lambda **kw: {  # noqa: E731
            "sure": True,
            "answer": "467 comptes, sur un seul dossier.",
            "sources": ["S2"],
            "reason": "answered",
        }
        price = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        first = self.answered_by(price, self.ask("Faites-vous un rabais ?", slide=1))
        self.assertNotIn("<hr", self.sent[-1]["message"])  # a first question has nothing before it
        other = self.enter(email="bruno@firm-example.ch")
        self.answered_by(sure, self.ask("Une question de Bruno ?", visit=other))
        self.answered_by(sure, self.ask("Combien de comptes ont été repris ?", slide=2))
        self.answered_by(price, self.ask("Et combien coûte la reprise ?", slide=2))
        mail = self.sent[-1]["message"]
        self.assertEqual(self.sent[-1]["recipients"], [STAFF])
        # the question first, then what the same person asked before it, oldest first, with what was answered
        self.assertLess(mail.index("Et combien coûte la reprise ?"), mail.index("<hr"))
        self.assertLess(mail.index(first.question), mail.index("Combien de comptes ont été repris ?"))
        self.assertIn("467 comptes, sur un seul dossier.", mail)
        self.assertEqual(mail.count("Faites-vous un rabais ?"), 1)
        self.assertNotIn("Une question de Bruno ?", mail)  # another person's questions stay out

    def test_a_source_that_does_not_exist_is_not_an_answer(self):
        fake = lambda **kw: {"sure": True, "answer": "Oui.", "sources": ["S9"], "reason": "answered"}  # noqa: E731
        self.assertEqual(self.answered_by(fake, self.ask()).status, "Waiting")

    def test_a_silent_or_failing_answerer_forwards_the_question(self):
        self.assertEqual(self.answered_by(lambda **kw: None, self.ask()).status, "Waiting")

        def broken(**kw):
            raise RuntimeError("the model is down")

        self.assertEqual(self.answered_by(broken, self.ask("Et la TVA ?")).status, "Waiting")

    def test_a_link_that_forwards_every_question_never_asks_nora(self):
        self.link.db_set("questions_mode", asking.MODE_FORWARD)
        called = []
        doc = self.answered_by(lambda **kw: called.append(1), self.ask())
        self.assertEqual((doc.status, doc.nora_reason, called), ("Waiting", "forward_every_question", []))

    def test_a_link_without_questions_takes_none(self):
        self.link.db_set("questions_mode", asking.MODE_NONE)
        with as_role("Guest"):
            self.assertEqual(api.ask(self.visit, "Une question ?", 1)["reason"], "closed")

    def test_a_question_too_short_too_long_or_too_many(self):
        with as_role("Guest"):
            self.assertEqual(api.ask(self.visit, " ? ", 1)["reason"], "empty")
            self.assertEqual(api.ask(self.visit, "x" * 501, 1)["reason"], "too_long")
            with patch.object(asking, "PER_PERSON_A_DAY", 0):
                self.assertEqual(api.ask(self.visit, "Une question ?", 1)["reason"], "too_many")
            self.assertFalse(api.ask("not-a-visit", "Une question ?", 1)["ok"])

    def test_the_answer_of_the_person_reaches_the_visitor_and_is_lent_to_this_link_only(self):
        fake = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        name = self.answered_by(fake, self.ask("Combien coûte la reprise ?")).name
        with as_role(STAFF):
            api.reply_question(name, "Au forfait par dossier.", retained=1, send=1)
        doc = frappe.get_doc("Presentation Question", name)
        self.assertEqual((doc.status, doc.answered_by, doc.sent_to_visitor), ("Answered", STAFF, 1))
        mail = self.sent[-1]
        self.assertEqual(mail["recipients"], ["anna@firm-example.ch"])
        self.assertEqual(mail["reply_to"], STAFF)
        self.assertIn("Au forfait par dossier.", mail["message"])
        self.assertEqual(mail["message"].count("Anna,"), 1)  # the mail greets her
        self.assertEqual(self.thread()[-1]["answer"], "Au forfait par dossier.")
        kept = [p for p in asking.passages(self.link) if p["kind"] == "answer"]
        self.assertEqual(len(kept), 1)
        self.assertIn("Au forfait par dossier.", kept[0]["text"])
        other = self.new_link(title=f"{PREFIX} other link")
        self.assertEqual([p for p in asking.passages(other) if p["kind"] == "answer"], [])

    def test_the_question_reaches_the_person_who_answers_in_her_language_and_a_reply_reaches_the_visitor(
        self,
    ):
        # Nora's job forwards the question; a job of frappe runs in English whatever its user reads
        frappe.db.set_value("User", STAFF, "language", "de")
        frappe.clear_document_cache("User", STAFF)
        self.addCleanup(frappe.clear_document_cache, "User", STAFF)
        self.addCleanup(frappe.db.set_value, "User", STAFF, "language", None)
        before = frappe.local.lang
        frappe.local.lang = "en"
        self.addCleanup(setattr, frappe.local, "lang", before)
        fake = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        self.answered_by(fake, self.ask("Combien coûte la reprise ?"))
        mail = self.sent[-1]
        self.assertEqual((mail["recipients"], mail["lang"]), ([STAFF], "de"))
        self.assertEqual(frappe.local.lang, "en")  # the job's language comes back
        self.assertEqual(mail["reply_to"], "anna@firm-example.ch")  # « Reply » writes to the person who asked
        self.assertIn(f"/app/presentation-link/{self.link.name}?tab=questions", mail["message"])

    def test_an_answer_that_greets_her_itself_is_not_greeted_twice_and_comes_first(self):
        fake = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        name = self.answered_by(fake, self.ask("Combien coûte la reprise ?")).name
        with as_role(STAFF):
            api.reply_question(name, "Bonjour Anna,\nau forfait par dossier.", retained=0, send=1)
        message = self.sent[-1]["message"]
        self.assertEqual(message.count("Anna,"), 1)
        self.assertLess(message.index("au forfait par dossier."), message.index("Combien coûte la reprise ?"))

    def test_a_reply_to_the_link_mail_writes_to_the_one_who_sent_it(self):
        with as_role(STAFF):
            api.send_link(self.link.name, "paul@firm-example.ch", "Paul")
        self.assertEqual(
            (self.sent[-1]["recipients"], self.sent[-1]["reply_to"]), (["paul@firm-example.ch"], STAFF)
        )
        self.link.db_set("allow_forward", 1)
        with as_role("Guest"):
            self.assertTrue(api.forward(self.visit, "lea@firm-example.ch", "Léa")["ok"])
        self.assertEqual(self.sent[-1]["reply_to"], "anna@firm-example.ch")

    def test_a_person_sees_her_questions_only(self):
        self.ask("La question d'Anna ?")
        other = self.enter(email="marc@firm-example.ch")
        self.assertEqual(self.thread(other), [])

    def test_a_portal_account_reads_no_question_and_answers_none(self):
        name = self.ask()
        with as_role(PORTAL):
            self.assertEqual(_listed("Presentation Question"), [])
            self.assertFalse(frappe.has_permission("Presentation Question", "read", name))
            self.assertRaises(frappe.PermissionError, api.reply_question, name, "Non.")
            self.assertRaises(frappe.PermissionError, api.get_questions, self.link.name)

    def test_the_staff_see_the_waiting_questions_first(self):
        fake = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "not_in_passages"}  # noqa: E731
        sure = lambda **kw: {"sure": True, "answer": "467.", "sources": ["S2"], "reason": "answered"}  # noqa: E731
        self.answered_by(sure, self.ask("Combien de comptes ?"))
        self.answered_by(fake, self.ask("Et la paie ?"))
        with as_role(STAFF):
            view = api.get_questions(self.link.name)
        self.assertEqual([q.status for q in view["questions"]], ["Waiting", "Answered by Nora"])
        self.assertEqual((view["count"], view["by_nora"], view["waiting"], view["slides"]), (2, 1, 1, 2))

    def test_a_reload_is_one_entry_and_another_device_is_told(self):
        first = frappe.get_all(
            "Presentation Visit", filters={"link": self.link.name}, fields=["name", "viewer", "started_on"]
        )[0]
        frappe.db.set_value("Presentation Visit", first.name, "device", "Computer")
        start = get_datetime(first.started_on)
        for minutes, device in ((5, "Computer"), (90, "Computer"), (120, "Phone")):
            _visit(self.link.name, first.viewer, start + timedelta(minutes=minutes), device)
        with as_role(STAFF):
            stats = api.get_stats(self.link.name)
        visits = [(e["again"], e["new_device"]) for e in stats["events"] if e["kind"] == "visit"]
        # the reload five minutes later is the same sitting; ninety minutes later she comes back; then on a phone
        self.assertEqual(visits, [(False, False), (True, False), (True, True)])
        self.assertEqual(stats["viewers"][0].device_kinds, ["Computer", "Phone"])
        self.assertEqual(stats["slide_titles"], ["Couverture", "La reprise"])

    def test_two_people_of_the_same_first_name_are_told_apart_by_their_address(self):
        self.enter(email="anna.b@firm-example.ch")  # an Anna again, another person
        with as_role(STAFF):
            stats = api.get_stats(self.link.name)
        self.assertEqual(
            sorted(v.who for v in stats["viewers"]),
            ["Anna (anna.b@firm-example.ch)", "Anna (anna@firm-example.ch)"],
        )

    def test_a_trial_answers_as_a_visitor_and_records_nothing(self):
        sure = lambda **kw: {"sure": True, "answer": "467.", "sources": ["S2", "S9"], "reason": "answered"}  # noqa: E731
        sent, jobs = len(self.sent), len(self.jobs)
        with patch.object(asking, "_answerer", return_value=sure), as_role(STAFF):
            result = api.try_question(self.link.name, "Combien de comptes ?", 2)
        # a source the link does not lend (S9) is dropped, the one it lends is told with its slide
        self.assertEqual((result["sure"], result["answer"], result["slides"]), (True, "467.", [2]))
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(frappe.db.count("Presentation Question", {"link": self.link.name}), 0)
        self.assertEqual((len(self.sent), len(self.jobs)), (sent, jobs))

    def test_a_trial_says_why_nora_would_forward_it(self):
        unsure = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        with patch.object(asking, "_answerer", return_value=unsure), as_role(STAFF):
            self.assertEqual(
                api.try_question(self.link.name, "Combien ça coûte ?"),
                {"sure": False, "reason": "price_or_commitment"},
            )
        every = self.new_link(questions_mode=asking.MODE_FORWARD)
        called = []
        with patch.object(asking, "_answerer", return_value=lambda **kw: called.append(kw)), as_role(STAFF):
            self.assertEqual(api.try_question(every.name, "Combien ?")["reason"], "forward_every_question")
        self.assertEqual(called, [])

    def test_a_portal_account_cannot_try_a_question(self):
        with as_role(PORTAL):
            self.assertRaises(frappe.PermissionError, api.try_question, self.link.name, "Combien ?")

    def test_a_question_in_the_preview_gets_what_nora_would_answer_and_records_nothing(self):
        sure = lambda **kw: {"sure": True, "answer": "467.", "sources": ["S2"], "reason": "answered"}  # noqa: E731
        before = frappe.db.count("Presentation Question", {"link": self.link.name})
        sent, jobs = len(self.sent), len(self.jobs)
        with patch.object(asking, "_answerer", return_value=sure), as_role("Guest"):
            result = api.preview_ask(self.link.token, self.link.preview_token, "Combien de comptes ?", 2)
            self.assertRaises(
                frappe.PermissionError, api.preview_ask, self.link.token, "x" * 24, "Combien de comptes ?", 2
            )
        self.assertEqual(
            (result["ok"], result["sure"], result["answer"], result["slides"]), (True, True, "467.", [2])
        )
        self.assertEqual(frappe.db.count("Presentation Question", {"link": self.link.name}), before)
        self.assertEqual((len(self.sent), len(self.jobs)), (sent, jobs))

    def test_nora_is_asked_about_the_name_the_presentation_uses_not_the_one_misheard(self):
        asked = []

        def answerer(**kw):
            asked.append(kw["question"])
            return {"sure": True, "answer": "Oui.", "sources": ["S1"], "reason": "answered"}

        with (
            patch.object(asking, "_answerer", return_value=answerer),
            patch.object(asking, "names_of", return_value=(["Neoffice"], set())),
            as_role("Guest"),
        ):
            api.preview_ask(self.link.token, self.link.preview_token, "Des factures sur NeoFix ?", 1)
        self.assertEqual(asked, ["Des factures sur Neoffice ?"])
        unsure = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        with patch.object(asking, "_answerer", return_value=unsure), as_role("Guest"):
            result = api.preview_ask(self.link.token, self.link.preview_token, "Combien ça coûte ?", 1)
        self.assertEqual((result["ok"], result["sure"]), (True, False))

    def test_the_head_says_what_waits_who_watched_and_to_whom(self):
        unsure = lambda **kw: {"sure": False, "answer": "", "sources": [], "reason": "price_or_commitment"}  # noqa: E731
        name = self.ask("Le prix de la reprise ?", 1)
        self.answered_by(unsure, name)
        frappe.db.set_value("Presentation Link", self.link.name, "recipients", "anna@firm-example.ch")
        link = frappe.get_doc("Presentation Link", self.link.name)
        link.run_method("onload")
        head = link.get_onload().np_header
        self.assertEqual((head["waiting"], head["questions"], head["people"]), (1, 1, 1))
        self.assertEqual(head["question"], {"who": "Anna", "text": "Le prix de la reprise ?"})
        self.assertEqual(head["sent_to"], ["anna@firm-example.ch"])

    def test_an_answer_from_the_website_keeps_its_page_and_opens_it(self):
        page = {
            "id": "W1",
            "kind": "site",
            "url": "https://example-firm.ch/fr/comptabilite",
            "site": "example-firm.ch",
            "page": "La comptabilité",
            "title": "page of the website example-firm.ch: La comptabilité",
            "text": "Les anciens exercices sont archivés.",
        }
        frappe.db.set_value("Presentation Link", self.link.name, "nora_sites", "https://example-firm.ch")
        name = self.ask("Les anciens exercices, ils vont où ?", 1)
        seen = []

        def nora(**kw):
            seen.append([p["id"] for p in kw["passages"]])
            return {"sure": True, "answer": "Ils sont archivés.", "sources": ["W1"], "reason": "answered"}

        with patch.object(asking.site_sources, "search", return_value=[page]):
            doc = self.answered_by(nora, name)
        self.assertIn("W1", seen[0])
        self.assertEqual(doc.status, "Answered by Nora")
        item = self.thread()[-1]
        self.assertEqual(item["sources"], ["example-firm.ch · La comptabilité"])
        self.assertEqual(item["links"], ["https://example-firm.ch/fr/comptabilite"])
        self.assertEqual(item["slides"], [None])
        staff = asking.staff_view(frappe.get_doc("Presentation Link", self.link.name))
        self.assertIn("example-firm.ch · La comptabilité", [r for q in staff["questions"] for r in q.sources])

    def test_a_question_is_dictated_on_a_running_visit_or_in_the_preview_only(self):
        heard = []

        def listen(upload, language):
            heard.append(language)
            return {"success": True, "text": "Combien de comptes ?"}

        request = SimpleNamespace(files={"file": object()}, content_length=20000)
        with (
            patch.object(asking, "transcriber", return_value=listen),
            patch.object(frappe.local, "request", request, create=True),
            local_attribute("request_ip", _fresh_ip()),
            as_role("Guest"),
        ):
            self.assertEqual(api.transcribe(visit=self.visit), {"ok": True, "text": "Combien de comptes ?"})
            self.assertTrue(api.transcribe(token=self.link.token, preview=self.link.preview_token)["ok"])
            self.assertRaises(frappe.PermissionError, api.transcribe, visit="x" * 32)
            self.assertRaises(frappe.PermissionError, api.transcribe, token=self.link.token, preview="x" * 24)
            request.content_length = asking.DICTATION_BYTES + 1
            self.assertFalse(api.transcribe(visit=self.visit)["ok"])
        self.assertEqual(len(heard), 2)

    def test_a_dictated_name_comes_back_as_the_presentation_writes_it(self):
        listen = lambda upload, language: {"success": True, "text": "Des factures sur Neo office ?"}  # noqa: E731
        request = SimpleNamespace(files={"file": object()}, content_length=20000)
        with (
            patch.object(asking, "transcriber", return_value=listen),
            patch.object(asking, "names_of", return_value=(["Neoffice"], set())),
            patch.object(frappe.local, "request", request, create=True),
            local_attribute("request_ip", _fresh_ip()),
            as_role("Guest"),
        ):
            self.assertEqual(
                api.transcribe(visit=self.visit), {"ok": True, "text": "Des factures sur Neoffice ?"}
            )


def _fresh_ip() -> str:
    """An address of its own for each run: the ceiling of the dictation (10 a ten minutes, per address) is counted in
    the site's cache, and a second run within ten minutes would hit it."""
    return f"test-{frappe.generate_hash(length=10)}"


def _listed(doctype: str) -> list:
    """What the acting account lists of `doctype`: a refusal lists nothing too."""
    try:
        return frappe.get_list(doctype, limit=5)
    except frappe.PermissionError:
        return []


def _visit(link: str, viewer: str, started_on, device: str):
    """A visit of `viewer`, as a browser that opens the link again leaves one."""
    return frappe.get_doc(
        {
            "doctype": "Presentation Visit",
            "link": link,
            "viewer": viewer,
            "started_on": started_on,
            "device": device,
            "slide_count": 2,
        }
    ).insert(ignore_permissions=True)


def _home() -> str:
    """The Personal Root of the person who owns the decks of these tests."""
    ensure_user(OWNER)
    return personal_dav_root(OWNER)


def _file(name: str, folder: str, is_folder: int = 0, content: str | None = None):
    """One Drive Node of the owner's, as a row that answers `.name` (the node) and `.file_name` (its title)."""
    if is_folder:
        return frappe._dict(name=folder_node(OWNER, folder, name), file_name=name)
    return frappe._dict(name=file_node(OWNER, folder, name, (content or "").encode()).name, file_name=name)


def _insert_link(values: dict):
    """Insert a Presentation Link as the deck's owner: a link is made by someone who reads the presentation."""
    frappe.set_user(OWNER)
    try:
        return frappe.get_doc(values).insert(ignore_permissions=True)
    finally:
        frappe.set_user("Administrator")


def _user(email: str, user_type: str, roles=()):
    if not frappe.db.exists("User", email):
        frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": "Questions",
                "user_type": user_type,
                "send_welcome_email": 0,
            }
        ).insert(ignore_permissions=True)
    if roles:
        frappe.get_doc("User", email).add_roles(*roles)
    frappe.db.set_value("User", email, "user_type", user_type)


def _ours(doctype: str) -> dict:
    if doctype == "Presentation Link":
        return {"title": ["like", f"{PREFIX}%"]}
    links = frappe.get_all("Presentation Link", filters={"title": ["like", f"{PREFIX}%"]}, pluck="name")
    return {"link": ["in", links or [""]]}
