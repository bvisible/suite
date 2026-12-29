# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Guest RSVP landing page.

The invitation email's Yes / Maybe / No links point here with a signed token. This page
verifies the token, records the response on the organizer's copy of the event via JMAP,
and shows a branded confirmation that auto-closes.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _

from suite.calendar.api.rsvp import resolve_rsvp

no_cache = 1

AUTO_CLOSE_SECONDS = 10


def get_context(context):
    token = frappe.form_dict.get("token")
    if token:
        result = resolve_rsvp(token)
    else:
        result = {
            "success": False,
            "title": _("Invalid Link"),
            "message": _("This response link is invalid or has expired."),
        }

    context.no_cache = 1
    # //// Neoffice — the page declares the language it is written in (event_rsvp.html); upstream: always "en".
    context.lang = frappe.local.lang
    context.update(result)
    context.auto_close_seconds = AUTO_CLOSE_SECONDS
    return context
