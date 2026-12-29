"""The emails a booking sends (specs/calendar/003-booking-pages.md, "A booking",
"Reschedule and cancel" and "Abuse").

Suite, not the mail server, sends them, from the host's own address. What goes to the booker
carries only the page, the host and the time, never anything the booker typed, so the form
cannot be used to send someone else mail from the host's address. The host's own copy carries
the booker's name, email and answers.

Every email is sent from a background job after the request commits, as the host, so a mail
hiccup never undoes a booking.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from datetime import UTC
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr, formatdate, make_msgid
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import frappe
from frappe import _

# //// Neoffice — these e-mails speak the language of their reader (see reader_language.py).
from frappe.translate import get_user_lang
from frappe.utils import escape_html, get_datetime

# //// Neoffice — see above.
from suite.calendar.reader_language import moment_of, speaking
from suite.utils import log_error

Kind = Literal["booked", "moved", "cancelled", "host_cancelled"]

TEMPLATES = "templates/emails"


def enqueue(booking: str, kind: Kind, previous_start: str | None = None) -> None:
    frappe.enqueue(
        "suite.calendar.booking.mails.send",
        queue="short",
        enqueue_after_commit=True,
        booking=booking,
        kind=kind,
        previous_start=previous_start,
        # //// Neoffice — the language of the page the booker used goes with the job, which has none of its own (see
        # //// reader_language.py); a booking cancelled by its host is told in the host's.
        lang=None if kind == "host_cancelled" else frappe.local.lang,
    )


def enqueue_code(page: str, email: str, code: str) -> None:
    frappe.enqueue(
        "suite.calendar.booking.mails.send_code",
        queue="short",
        enqueue_after_commit=True,
        page=page,
        email=email,
        code=code,
        # //// Neoffice — see `enqueue`.
        lang=frappe.local.lang,
    )


# //// Neoffice — `lang`, the booker's language (see `enqueue`): each copy is written for the person who reads it.
def send(booking: str, kind: Kind, previous_start: str | None = None, lang: str | None = None) -> None:
    from suite.calendar.booking.busy import acting_as

    # //// Neoffice — « Booking » is the record of our own bookings (neoffice_theme): see calendar_booking.py.
    doc = frappe.get_doc("Calendar Booking", booking)
    with acting_as(doc.host):
        sender = _sender(doc)
        if not sender:
            return
        for mail in (_to_booker,) if kind == "host_cancelled" else (_to_booker, _to_host):
            try:
                # //// Neoffice — upstream: `mail(…)` alone, in the language of no one.
                with speaking((mail is _to_booker and lang) or get_user_lang(doc.host)):
                    mail(doc, sender, kind, previous_start)
            except Exception:
                log_error(
                    "Calendar", title=_("Failed to send booking {0} email for {1}").format(kind, booking)
                )


# //// Neoffice — `lang`: see `send`.
def send_code(page: str, email: str, code: str, lang: str | None = None) -> None:
    from suite.calendar.booking.busy import acting_as
    from suite.calendar.booking.pages import load_named

    loaded = load_named(page)
    if not loaded:
        return
    host = loaded.hosts[0]
    with acting_as(host.user):
        sender = _account_sender(host.user, host.calendar)
        if not sender:
            return
        # //// Neoffice — in the booker's language: see `send`.
        with speaking(lang or get_user_lang(host.user)):
            html = _render("booking_code", sender, title=escape_html(loaded.title), code=code)
            subject = _("Your code for {0}").format(loaded.title)
        _queue(sender, email, _message(sender, email, subject, html))


class _Sender(frappe._dict):
    """The host as their emails come from: user, account, address and name."""


def _sender(doc) -> _Sender | None:
    return _account_sender(doc.host, doc.calendar)


def _account_sender(user: str, calendar: str | None) -> _Sender | None:
    from suite.calendar.booking import host_calendar
    from suite.calendar.booking.slots import Host

    account = (calendar or "").partition("|")[0]
    address = host_calendar.organizer(Host(user, calendar)) if account else None
    if not address:
        return None
    name = frappe.db.get_value("User", user, "full_name") or None
    return _Sender(user=user, account=account, address=address, name=name)


def _to_booker(doc, sender: _Sender, kind: Kind, previous_start: str | None) -> None:
    from suite.calendar.booking import links
    from suite.calendar.doctype.calendar_event.ics import build_event_ics
    from suite.calendar.doctype.calendar_event.invitations import _build_mime

    event = _event(doc)
    cancelled = kind in ("cancelled", "host_cancelled")
    if event is None and not cancelled:
        return

    title = _title(doc, sender)
    method = "CANCEL" if cancelled else "REQUEST"
    meet = _meet(event or {})
    slug = frappe.db.get_value("Booking Page", doc.booking_page, "slug")
    manage = links.manage_url(slug, doc.name) if slug else None
    html = _render(
        "booking_booker",
        sender,
        eyebrow={"booked": _("You booked"), "moved": _("Your booking moved to a new time")}.get(kind, ""),
        title=escape_html(title),
        when=_when(doc.start, doc.time_zone),
        timezone=doc.time_zone or "UTC",
        organizer_name=escape_html(sender.name or sender.address),
        organizer_email=sender.address,
        meet=meet,
        cancelled=cancelled,
        by_host=kind == "host_cancelled",
        reason=escape_html(doc.cancel_reason or "") if kind == "host_cancelled" else "",
        reschedule_url=f"{manage}?do=reschedule" if manage else None,
        cancel_url=f"{manage}?do=cancel" if manage else None,
    )
    subject = {
        "booked": _("Booked: {0}"),
        "moved": _("Moved: {0}"),
        "cancelled": _("Cancelled: {0}"),
        "host_cancelled": _("Cancelled: {0}"),
    }[kind].format(title)
    ics = build_event_ics(_invitation(doc, sender, title, event, cancelled), method=method)
    message = _build_mime(sender.name, sender.address, doc.booker_email, subject, html, ics, method)
    _queue(sender, doc.booker_email, message)


def _to_host(doc, sender: _Sender, kind: Kind, previous_start: str | None) -> None:
    host_zone = frappe.db.get_value("User", doc.host, "time_zone") or doc.time_zone
    moved = kind == "moved" and bool(previous_start)
    rows = [(_("New time") if moved else _("When"), f"{_when(doc.start, host_zone)}\n{host_zone}")]
    if moved:
        old = _when(previous_start, host_zone)
        rows.append((_("Old time"), f'<s style="color: #7c7c7c;">{old}</s>'))
    rows += [(_("Name"), escape_html(doc.booker_name)), (_("Email"), escape_html(doc.booker_email))]
    answers = []
    if kind == "booked":
        answers = [
            (escape_html(row["question"]), escape_html(row["answer"]))
            for row in frappe.parse_json(doc.answers or "[]")
        ]
    if kind == "cancelled" and doc.cancel_reason:
        answers.append((_("Reason"), escape_html(doc.cancel_reason)))

    page_title = frappe.db.get_value("Booking Page", doc.booking_page, "title") or _("Booking")
    # //// Neoffice — a context of its own: see bookings.py.
    title = _("{0} with {1}", context="A booking and a person").format(page_title, doc.booker_name)
    html = _render(
        "booking_host",
        sender,
        eyebrow={
            "booked": _("New booking"),
            "moved": _("A booking moved"),
            "cancelled": _("A booking was cancelled"),
        }[kind],
        title=escape_html(title),
        cancelled=kind == "cancelled",
        rows=rows,
        answers=answers,
    )
    subject = {
        "booked": _("New booking: {0}"),
        "moved": _("Moved: {0}"),
        "cancelled": _("Cancelled: {0}"),
    }[kind].format(title)
    _queue(sender, sender.address, _message(sender, sender.address, subject, html))


def _invitation(doc, sender: _Sender, title: str, event: dict | None, cancelled: bool) -> dict:
    """The event as the booker's invitation states it: the page, the host and the time, without
    the booker's name, the answers or anything else they typed."""

    start = get_datetime(doc.start).replace(tzinfo=UTC)
    end = get_datetime(doc.end).replace(tzinfo=UTC)
    event = event or {}
    links = {key: link for key, link in (event.get("links") or {}).items() if link.get("href")}
    return {
        "uid": event.get("uid") or doc.name,
        "title": title,
        "start": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "timeZone": "Etc/UTC",
        "duration": f"PT{int((end - start).total_seconds() // 60)}M",
        "status": "cancelled" if cancelled else "confirmed",
        "sequence": event.get("sequence") or 0,
        "links": links,
        "organizerCalendarAddress": f"mailto:{sender.address}",
        "participants": {
            "host": {
                "@type": "Participant",
                "name": sender.name or sender.address,
                "calendarAddress": f"mailto:{sender.address}",
                "roles": {"owner": True, "attendee": True},
                "participationStatus": "accepted",
            },
            "booker": {
                "@type": "Participant",
                "calendarAddress": f"mailto:{doc.booker_email}",
                "roles": {"attendee": True},
                "participationStatus": "accepted",
            },
        },
    }


def _event(doc) -> dict | None:
    from suite.calendar.booking import host_calendar
    from suite.calendar.booking.slots import Host

    return host_calendar.read_event(Host(doc.host, doc.calendar), doc.event_id)


def _meet(event: dict) -> dict | None:
    from suite.calendar.doctype.calendar_event.invitations import _meet_link

    return _meet_link(event)


def _title(doc, sender: _Sender) -> str:
    page_title = frappe.db.get_value("Booking Page", doc.booking_page, "title") or _("Booking")
    # //// Neoffice — a context of its own: see bookings.py.
    return _("{0} with {1}", context="A booking and a person").format(
        page_title, sender.name or sender.address
    )


def _when(stored, zone_name: str | None) -> str:
    instant = get_datetime(stored)
    instant = instant.replace(tzinfo=UTC) if instant.tzinfo is None else instant
    try:
        zone = ZoneInfo(zone_name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("UTC")
    # //// Neoffice — as the reader writes a date; upstream: strftime, English names for everyone.
    return moment_of(instant.astimezone(zone))


def _render(template: str, sender: _Sender, **context) -> str:
    from suite.calendar.doctype.calendar_event.invitations import EMAIL_FONT

    return frappe.render_template(
        f"{TEMPLATES}/{template}.html",
        # //// Neoffice — : what the page of the e-mail declares (_event_base.html).
        {"font": EMAIL_FONT, "logo_src_attr": 'src="cid:eventlogo"', "lang": frappe.local.lang, **context},
        is_path=True,
    )


def _message(sender: _Sender, to: str, subject: str, html: str) -> str:
    """A plain HTML email with the Calendar logo inline, for mail that carries no invitation."""

    from email.mime.image import MIMEImage

    from suite import mail
    from suite.calendar.doctype.calendar_event.invitations import _image_bytes, _text_part

    root = MIMEMultipart("mixed")
    root["Subject"] = subject
    root["From"] = formataddr((sender.name, sender.address)) if sender.name else sender.address
    root["To"] = to
    root["Date"] = formatdate(usegmt=True)
    root["Message-ID"] = make_msgid(domain=sender.address.rpartition("@")[2])

    alternative = MIMEMultipart("alternative")
    alternative.attach(_text_part(mail.render_plain_text(html), "plain"))
    alternative.attach(_text_part(html, "html"))
    related = MIMEMultipart("related")
    related.attach(alternative)
    if logo := _image_bytes("public", "calendar", "images", "logo.png"):
        image = MIMEImage(logo, _subtype="png")
        image.add_header("Content-ID", "<eventlogo>")
        image.add_header("Content-Disposition", "inline", filename="eventlogo.png")
        related.attach(image)
    root.attach(related)
    return root.as_string(policy=root.policy.clone(linesep="\r\n"))


def _queue(sender: _Sender, to: str, message: str) -> None:
    from suite import mail

    mail.queue_raw_message(
        user=sender.user,
        account=sender.account,
        from_name=sender.name,
        from_email=sender.address,
        to=to,
        raw_message=message,
    )
