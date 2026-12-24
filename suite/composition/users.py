"""Cross-product User lifecycle dispatch."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations


def after_insert(doc, method: str | None = None) -> None:
    from suite.drive.install import after_user_insert
    from suite.mail.events import create_user_settings

    after_user_insert(doc, method)
    create_user_settings(doc, method)
    if doc.name not in ("Guest", "Administrator"):
        from suite.composition.welcome import mark_new_person
        from suite.suite_core.storage import initialize_user_limit

        initialize_user_limit(doc.name)
        mark_new_person(doc.name)


def before_insert(doc, method: str | None = None) -> None:
    if doc.desk_theme in (None, "", "Light"):
        doc.desk_theme = "Automatic"


def on_trash(doc, method: str | None = None) -> None:
    from suite.calendar.shares import forget_person  # //// Neoffice — see below.
    from suite.drive.install import on_user_trash
    from suite.mail.events import delete_account, delete_user_accounts, delete_user_settings

    # //// Neoffice — the calendars colleagues shared with them (suite/calendar/shares.py): that link would refuse it.
    forget_person(doc.name)
    on_user_trash(doc, method)
    delete_account(doc, method)
    delete_user_accounts(doc, method)
    delete_user_settings(doc, method)


def before_save(doc, method: str | None = None) -> None:
    """Readiness comes before enabling User or unlocking external Mail access."""
    if doc.flags.in_insert or doc.name in ("Guest", "Administrator"):
        return
    from suite import drive, mail
    from suite.suite_core.administration import guard_user_change
    from suite.suite_core.utils import is_suite_cloud_configured

    previous = doc.get_doc_before_save()
    was_admin = previous and any(row.role == "Suite Admin" for row in previous.roles)
    is_admin = any(row.role == "Suite Admin" for row in doc.roles)
    if previous and was_admin != is_admin:
        guard_user_change(doc.name, is_admin=is_admin)
    if not doc.has_value_changed("enabled"):
        return
    # //// Neoffice — `flags.account_change_vouched_by`: the app that checked its caller's right names itself (see
    # //// `guard_user_change`). Set by server code only; a web request cannot set a flag of a document.
    vouched_by = doc.flags.get("account_change_vouched_by")
    guard_user_change(doc.name, enabled=bool(doc.enabled), vouched_by=vouched_by)
    if not doc.enabled:
        doc.api_key = None
        doc.api_secret = None
        import frappe

        frappe.db.delete("OAuth Bearer Token", {"user": doc.name})
    if doc.enabled and is_suite_cloud_configured():
        from suite.suite_core.account_state import read

        if read(doc.name).get("status") in ("Setup failed", "Deleted", "Deletion failed"):
            import frappe
            from frappe import _

            frappe.throw(_("Complete Mail account setup or deletion recovery before reactivation"))
        mail.require_account_ready(doc.name)
    # //// Neoffice — the Drive root follows the save the app vouched for (see `drive.set_user_active`).
    drive.set_user_active(doc.name, active=bool(doc.enabled), vouched_by=vouched_by)
