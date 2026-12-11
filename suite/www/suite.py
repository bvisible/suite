# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import os

import frappe
from frappe.core.api.file import get_max_file_size

# //// Neoffice — the reader's catalog (see reader_translations below).
from frappe.translate import get_all_translations

from suite import __version__, drive
from suite.api.account import get_onboarding_state, get_workspace

# //// Neoffice — the reader's catalog, carried by the page's boot (see get_boot).

no_cache = 1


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


@frappe.whitelist(allow_guest=True, methods=["GET"])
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
    context.title = "Frappe Suite"
    # //// Neoffice — the page declares the user's language (index.html: <html lang>), not a hard-coded "en": a
    # //// French account read lang="en" on every suite page (#1316).
    context.lang = frappe.local.lang or "en"
    return context


def get_desk_theme():
    if frappe.session.user == "Guest":
        return "Automatic"
    return frappe.get_cached_value("User", frappe.session.user, "desk_theme") or "Light"


def get_boot():
    sentry_dsn = None
    if frappe.get_system_settings("enable_telemetry"):
        sentry_dsn = os.getenv("SUITE_FRONTEND_SENTRY_DSN")

    if frappe.session.user == "Guest":
        onboarding_state = {"is_onboarded": False, "can_onboard": False}
        workspace = {"workspace_name": "", "workspace_logo": ""}
        drive_roots = None
    else:
        onboarding_state = get_onboarding_state()
        workspace = get_workspace()
        drive_roots = drive.root_locations()

    return frappe._dict(
        {
            "site_name": frappe.local.site,
            "socketio_port": frappe.conf.get("socketio_port") or 9000,
            "sentry_dsn": sentry_dsn,
            "sentry_environment": "development" if frappe.conf.developer_mode else "production",
            "sentry_release": f"suite@{__version__}",
            "push_relay_server_url": frappe.conf.get("push_relay_server_url") or "",
            "suite_is_onboarded": onboarding_state["is_onboarded"],
            "suite_can_onboard": onboarding_state["can_onboard"],
            "suite_workspace_name": workspace["workspace_name"],
            "suite_workspace_logo": workspace["workspace_logo"],
            "disable_slides_service_worker": bool(frappe.conf.get("disable_slides_service_worker")),
            # //// Neoffice — the reader's catalog, on window.translatedMessages before any script runs.
            # //// Upstream left it to the route modules of Drive, Calendar, Mail and Writer, fetched after the
            # //// first paint: a tab opened on Meet, Slides, Sheets or the launcher had none, and Drive or
            # //// Calendar read English until the answer came back (over 8 s on a new profile,
            # //// maintenance#1194). The Neoffice cockpit translates through the same window.__, so its menu
            # //// was English there too. This is the catalog those modules fetch; they skip their fetch once
            # //// it is here. About 1.4 MB gzipped in French, as Raven's boot already carries.
            "translatedMessages": reader_translations(),
            # //// Neoffice — the site's first day of the week (System Settings, Monday in Switzerland), on
            # //// window.first_day_of_the_week: the Calendar's grid starts its weeks on it, as the desk's calendars
            # //// do (frontend/neoffice-calendar-i18n.ts, maintenance#1346). frappe-ui's grid assumed Sunday,
            # //// which stays the answer for a site that names none.
            "first_day_of_the_week": frappe.get_system_settings("first_day_of_the_week") or "Sunday",
            "max_file_size": get_max_file_size(),
            "drive_roots": drive_roots,
        }
    )
