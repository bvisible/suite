# //// Neoffice — added file (no upstream equivalent): the language of the e-mails the calendar sends, and of the dates in
# //// them. Upstream writes its invitations and the e-mails of a booking in English words, from a background job where `_()`
# //// has no reader, and strftime knows English names only: the customer of a French-speaking company read « Wednesday, 30
# //// Dec 2026, 10:30 AM ». To drop when upstream writes these e-mails in the language of the person who reads them.
"""The language of the person an e-mail of the calendar goes to, and the dates as that person writes them."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

import frappe
from babel.dates import format_date, format_time
from frappe.gettext.translate import get_locales
from frappe.translate import get_user_lang

from suite.calendar.notices import _locale


def spoken(lang: str) -> str:
    """`lang`, or English when Suite has no catalogue for it: the site would give the few words its other apps know
    (« Wann », « Abbrechen »), and the e-mail would be half in one language, half in the other."""

    return lang if lang.partition("-")[0] in ("en", *get_locales("suite")) else "en"


@contextmanager
def speaking(lang: str | None) -> Iterator[None]:
    """Everything written inside is in `lang`; without one, the language already set stays."""

    before = frappe.local.lang
    frappe.local.lang = spoken(lang or before)
    try:
        yield
    finally:
        frappe.local.lang = before


def language_of(address: str, sender: str) -> str:
    """The language of the person at `address`: their own when they have an account here, else their sender's."""

    return frappe.db.get_value("User", {"email": address}, "language") or get_user_lang(sender)


def day_of(moment: datetime) -> str:
    """The day in full: "mercredi 30 décembre 2026"; in English, as upstream writes it."""

    locale = _locale()
    if locale.language == "en":
        return moment.strftime("%A, %d %b %Y")
    return format_date(moment, "full", locale=locale)


def clock_of(moment: datetime) -> str:
    """The time on the reader's clock: "14:30"; in English, as upstream writes it."""

    locale = _locale()
    if locale.language == "en":
        return moment.strftime("%I:%M %p")
    return format_time(moment, "short", locale=locale)


def moment_of(moment: datetime) -> str:
    """The day and the time: "mercredi 30 décembre 2026, 14:30"."""

    return f"{day_of(moment)}, {clock_of(moment)}"
