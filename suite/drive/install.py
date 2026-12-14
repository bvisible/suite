# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def after_user_insert(doc, method: str | None = None) -> None:
    """Give a new ordinary user a Personal Drive root."""
    # //// Neoffice — `revoke_user_grants`: maintenance#4091, see its call below.
    from suite.drive._core.roots import provision_personal_root, revoke_user_grants

    # //// Neoffice — a grant can only name an account that exists, so one older than this account names a former
    # //// holder of its address, deleted before `on_user_trash` revoked them (maintenance#4091).
    if doc.name not in ("Guest", "Administrator"):
        revoke_user_grants(doc.name, before=doc.creation)
    provision_personal_root(doc.name)


def on_user_trash(doc, method: str | None = None) -> None:
    """Offboard a Drive user: archive the root, discard their private records.

    The node tree, its byte charges, and every attributed record stay exactly as
    they are. The rows keyed by the departing email that carry no shared meaning
    go, and so do the grants that name it, so recreating the address cannot hand
    the next person the previous one's documents, recents, favourites or inbox.
    """
    from suite.drive._core.activity import discard_personal_records

    # //// Neoffice — `revoke_user_grants`: maintenance#4091, see its call below.
    from suite.drive._core.roots import archive_personal_root, revoke_user_grants

    archive_personal_root(doc.name)
    discard_personal_records(doc.name)
    # //// Neoffice — upstream keeps the grants: the Drive gives its rights to an e-mail address, so the next
    # //// account made with it read and changed the former holder's documents (maintenance#4091).
    revoke_user_grants(doc.name)
    # //// Neoffice — the row of the user's own Drive settings goes with the user. It is named by the e-mail
    # //// (`field:user`), so the row a deleted user leaves behind is picked up by the NEXT account made with the same
    # //// address, from anywhere (the desk, a sign-up, a portal re-inviting someone removed), and carries the previous
    # //// person's WebDAV opt-in with it: a door the new account never opened. Mail already cleans up after itself
    # //// here; the Drive's settings did not. The node tree is left alone: those are the user's documents.
    if frappe.db.exists("Drive Settings", doc.name):
        frappe.delete_doc("Drive Settings", doc.name, force=1, ignore_permissions=True)


def index_group_membership() -> None:
    """Index `User Group Member.user`, which Drive reads on every request.

    A bare `add_index` is not enough: Frappe's schema sync drops any index whose field lacks
    `search_index`, so the next `bench migrate` would remove it. A Property Setter keeps it, and
    `add_index` only creates one outside install and migrate, so this sets both explicitly.
    Safe to repeat: the setter is upserted and the index is created only when missing.
    """
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    make_property_setter(
        "User Group Member",
        "user",
        "search_index",
        "1",
        "Check",
        for_doctype=False,
        validate_fields_for_doctype=False,
    )
    frappe.db.add_index("User Group Member", ["user"])
