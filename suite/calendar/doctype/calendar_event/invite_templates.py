# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""On-disk event invitation email templates.

The HTML bodies live under `suite/templates/emails/` so they can be edited or replaced on
disk. Each action maps to a fixed template file and a default subject.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

# //// Neoffice — for the subjects below.
from frappe import _

TEMPLATE_DIR = "templates/emails"

DEFAULT_TEMPLATES = {
    "invite": "event_invite",
    "update": "event_update",
    "cancel": "event_cancel",
    "response": "event_response",
}

# //// Neoffice — written through the catalog, in the language of the reader; upstream: four English templates.
DEFAULT_SUBJECTS = {
    "invite": lambda context: _("Invitation: {0}").format(context["title"]),
    "update": lambda context: _("Updated: {0}").format(context["title"]),
    "cancel": lambda context: _("Cancelled: {0}").format(context["title"]),
    "response": lambda context: _('{0} responded "{1}": {2}').format(
        context["responder_name"], context["response_label"], context["title"]
    ),
}


def template_path(name: str) -> str:
    """Returns the app-relative Jinja path for an event email template name."""

    return f"{TEMPLATE_DIR}/{name}.html"
