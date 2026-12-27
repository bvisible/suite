# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import frappe
from frappe import _
from frappe.core.api.file import get_max_file_size

# //// Neoffice — the reader's catalog (see reader_translations below).
from frappe.translate import get_all_translations
from frappe.utils import get_url

from suite import __version__, drive
from suite.api.account import get_onboarding_state, get_week_start, get_workspace
from suite.suite_core.utils import public_links_allowed

# //// Neoffice — the reader's catalog, carried by the page's boot (see get_boot).

no_cache = 1

DOCUMENT_PATH = re.compile(r"^/d/([^/]+)")
# //// Neoffice — the page a link shows in a message carries Neoffice's name and icon, not Suite's (#1316).
SUITE_TITLE = "Neoffice"
SUITE_ICON = "/assets/neoffice_theme/images/neoffice_icon.png"


# //// Neoffice — the reader's catalog for the page's boot (window.translatedMessages). The old Drive product API held this
# //// function; the rewritten Drive layer has none, and Mail's `get_translations` has no fallback for an account that names
# //// no language. A guest, and an account with no language of its own, read the site's.
def reader_translations() -> dict:
    language = None
    if frappe.session.user != "Guest":
        language = frappe.db.get_value("User", frappe.session.user, "language")
    if not language:
        language = frappe.db.get_single_value("System Settings", "language")
    return get_all_translations(language)


@dataclass(frozen=True)
class LinkPreview:
    title: str
    description: str | None
    image: str
    site_name: str = SUITE_TITLE


@frappe.whitelist(allow_guest=True, methods=["GET"], rate_limit=None)
def get_boot_data() -> dict:
    """Return the page's boot context for Vite, which does not render Jinja."""
    context = frappe._dict()
    get_context(context)
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return {**context.boot, "desk_theme": context.desk_theme}


def get_context(context):
    """Boot context for the unified Suite SPA.

    Serves every former-app prefix (/suite, /drive, /slides, /sheets, /writer,
    /mail, /meet, /calendar) via website_route_rules -> this page. The Vite-built
    bundle is loaded by www/suite.html (regenerated on `bench build`); Vue Router
    dispatches to the right module client-side.
    """
    csrf_token = frappe.sessions.get_csrf_token()
    frappe.db.commit()

    if frappe.session.user == "Guest":
        frappe.local.response_headers["X-Suite-Guest"] = "1"

    context.boot = get_boot()
    context.boot.csrf_token = csrf_token
    context.csrf_token = csrf_token
    context.desk_theme = get_desk_theme()
    # //// Neoffice — the page declares the user's language (index.html: <html lang>), not a hard-coded "en": a
    # //// French account read lang="en" on every suite page (#1316).
    context.lang = frappe.local.lang or "en"
    context.link_preview = link_preview(_request_path())
    context.title = context.link_preview.title
    return context


def link_preview(path: str) -> LinkPreview:
    """Answer the title, description and icon a link unfurler shows for one page address.

    A Writer, Sheets, Slides or Draw document at `/d/<node>` shows its own title and
    app icon only when the caller may read it. Unfurlers fetch as Guest, so in
    practice that means a published document. Every other address, including a
    document the caller cannot read or one that does not exist, answers the
    same generic Suite preview, so a preview never tells a private document
    apart from a missing one.
    """
    generic = LinkPreview(title=SUITE_TITLE, description=None, image=get_url(SUITE_ICON))
    address = DOCUMENT_PATH.match(path)
    if address is None:
        return generic

    try:
        node = drive.get_node(address[1])
    except drive.DriveError:
        return generic

    if node["state"] != "Active":
        return generic

    # //// Neoffice — what the document is, without the name of upstream's editor: ours open it (NeoDoc and the others).
    match node["content_doctype"]:
        case "Writer Document":
            icon, description = "/assets/suite/writer/images/writer.png", _("Document")
        case "Sheet":
            # //// Neoffice — our app icons and Meet's own media route: see above.
            icon, description = "/assets/suite/sheets/images/sheets.png", _("Spreadsheet")
        case "Presentation":
            icon, description = "/assets/suite/slides/images/slides.png", _("Presentation")
        case "Drawing":
            # //// Neoffice — our app icons and Meet's own media route: see above.
            icon, description = "/assets/suite/draw/images/draw.png", _("Drawing")
        case _:
            return generic

    return LinkPreview(title=node["title"], description=description, image=get_url(icon))


def _request_path() -> str:
    request = getattr(frappe.local, "request", None)
    return request.path if request else ""


def get_desk_theme():
    if frappe.session.user == "Guest":
        return "Automatic"
    return frappe.get_cached_value("User", frappe.session.user, "desk_theme") or "Light"


def get_boot():
    sentry_dsn = None
    if frappe.get_system_settings("enable_telemetry"):
        sentry_dsn = os.getenv("SUITE_FRONTEND_SENTRY_DSN")

    # //// Neoffice — our app icons and Meet's own media route: see above.
    from suite.meet import media_route
    from suite.suite_core import inference

    if frappe.session.user == "Guest":
        onboarding_state = {"is_onboarded": False, "can_onboard": False}
        workspace = {"workspace_name": "", "workspace_logo": ""}
        allow_public_links = False
        drive_roots = None
        meet_summary_available = False
    else:
        onboarding_state = get_onboarding_state()
        workspace = get_workspace()
        allow_public_links = public_links_allowed()
        drive_roots = drive.root_locations()
        meet_summary_available = inference.is_configured(allow_fetch=False)

    return frappe._dict(
        {
            "site_name": frappe.local.site,
            # //// Neoffice — our app icons and Meet's own media route: see above.
            "meet_media_routing": media_route.enabled(),
            "meet_summary_available": meet_summary_available,
            "socketio_port": frappe.conf.get("socketio_port") or 9000,
            "sentry_dsn": sentry_dsn,
            "sentry_environment": "development" if frappe.conf.developer_mode else "production",
            "sentry_release": f"suite@{__version__}",
            "push_relay_server_url": frappe.conf.get("push_relay_server_url") or "",
            "suite_is_onboarded": onboarding_state["is_onboarded"],
            "suite_can_onboard": onboarding_state["can_onboard"],
            "suite_workspace_name": workspace["workspace_name"],
            "suite_workspace_logo": workspace["workspace_logo"],
            "suite_allow_public_links": allow_public_links,
            "disable_slides_service_worker": bool(frappe.conf.get("disable_slides_service_worker")),
            # //// Neoffice — the reader's catalog, on window.translatedMessages before any script runs.
            # //// Upstream left it to the route modules of Drive, Calendar, Mail and Writer, fetched after the
            # //// first paint: a tab opened on Meet, Slides, Sheets or the launcher had none, and Drive or
            # //// Calendar read English until the answer came back (over 8 s on a new profile,
            # //// maintenance#1194). The Neoffice cockpit translates through the same window.__, so its menu
            # //// was English there too. This is the catalog those modules fetch; they skip their fetch once
            # //// it is here. About 1.4 MB gzipped in French, as Raven's boot already carries.
            "translatedMessages": reader_translations(),
            "max_file_size": get_max_file_size(),
            "drive_roots": drive_roots,
            "first_day_of_the_week": get_week_start(),
        }
    )
