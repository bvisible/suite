# //// Neoffice — added file (no upstream equivalent): the blank Office documents of the Drive, opened by the Craft editors ////
"""API endpoint creating a blank Office document (native File backend)."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import os

import frappe
from frappe import _

from suite import drive

OFFICE_MIME_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


@frappe.whitelist()
def create_office_file(file_type: str, title: str, parent: str = None) -> dict:  # noqa: RUF013 (see the note below)
    """Create a new blank Office file in the Drive.

    Args:
        file_type: 'docx', 'xlsx' or 'pptx'
        title: file name (extension optional)
        parent: parent folder node id (defaults to the root of the caller's own Drive)

    Note: simple annotations on purpose — v15's whitelist arg coercion
    breaks on union types (`str | None`) for HTTP-sent values.
    """
    file_type = (file_type or "").lower()
    if file_type not in OFFICE_MIME_TYPES:
        frappe.throw(_("Unsupported file type. Use 'docx', 'xlsx', or 'pptx'."))

    extension = f".{file_type}"
    if not title.endswith(extension):
        title = f"{title}{extension}"

    template_path = os.path.join(frappe.get_app_path("suite"), "templates", "files", f"blank.{file_type}")
    if not os.path.exists(template_path):
        frappe.throw(_("Template file not found"))

    # //// Neoffice — rewritten for the Drive layer of upstream v0.1.0 (Drive Node, Drive Root, Grant): the blank
    # //// document is a file node stored through the Drive's own call, which asks UPLOAD on the folder, refuses a
    # //// folder in the trash, gives the title the first free `name (n).ext`, and charges the root's quota. What the
    # //// old code checked by hand here (the parent exists, is a folder, the caller may upload to it) is that call's
    # //// own check: any signed-in user could once drop a file into anybody else's folder by passing its id.
    if not parent:
        parent = drive.ensure_personal_root(frappe.session.user)
        if not parent:
            frappe.throw(_("Sign in to create a document"), frappe.PermissionError)
    with open(template_path, "rb") as template:
        node = drive.store_file(parent, title, template)  # a DriveError aborts with its own status

    frappe.db.commit()

    return {
        "file_id": node,
        "file_name": drive.node_title(node),
    }
