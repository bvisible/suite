# //// Neoffice — added file (no upstream equivalent): the content endpoints of the Drive's Office editors ////
"""WOPI-style content endpoints of the Craft editors, backed by the Drive Nodes of the Drive layer.

Ported from the Neoffice `drive_wopi` app, which served Collabora Online. Collabora is gone (maintenance#1570)
and what is left is what the Craft editors call: read the document, write it back, each with the signed token
that ``craft.get_craft_editor_config`` hands out and a live check of the Drive's grants. The bytes go through the
Drive's own storage (a File Blob, a node update that charges the root's quota and keeps the old head as a
version), the way a WebDAV PUT puts them, so both local disk and S3 drivers work.
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import io
from dataclasses import replace

import frappe
from frappe import _
from frappe.storage.blob import put_blob

from suite.drive._core import nodes as node_core
from suite.drive._core.access import check
from suite.drive._core.errors import DriveError
from suite.drive._core.principals import Principals
from suite.drive._core.roles import EDIT, READ
from suite.drive.framework import principals_for

from .token import validate_wopi_token

# Largest document an editor saves back (the editors themselves cap what they open and write).
MAX_SAVE_BYTES = 256 * 1024 * 1024

CONTENT_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".doc": "application/msword",
    ".xls": "application/vnd.ms-excel",
    ".ppt": "application/vnd.ms-powerpoint",
}


def set_response_header(key: str, value: str):
    """Set a response header, initializing headers dict if needed."""
    if frappe.response.headers is None:
        frappe.response.headers = {}
    frappe.response.headers[key] = value


def get_wopi_file(file_id: str):
    """The Drive Node behind a WOPI file id: a file, with bytes, that exists."""
    try:
        row = node_core._node(file_id)
    except DriveError:
        frappe.throw(_("File not found"), frappe.DoesNotExistError)
    # //// Neoffice — only a node whose bytes the Drive stores opens in an editor (GHSA-73gm-29h2-x4jf of frappe/drive):
    # //// a folder, a link, or a document an app keeps in its own doctype has none to read or write.
    if row.kind != "file":
        frappe.throw(_("File not found"), frappe.DoesNotExistError)
    return row


def principals_of(token_data: dict) -> Principals:
    """Who the token names, as the Drive's grants see them.

    WOPI requests carry no session: `frappe.session.user` is Guest here, so the person is taken from the token. A
    visitor who opened the editor through a Share Link carries what that link proved (its principal, and the
    password proof when it has one) in the token, so the link is judged again on every request: rotated, expired or
    revoked, it stops working at once.
    """
    base = principals_for(token_data.get("user_id") or "Guest")
    links = tuple(str(principal) for principal in token_data.get("links") or ())
    tickets = tuple(
        (str(principal), str(exp), str(mac)) for principal, exp, mac in (token_data.get("tickets") or ())
    )
    if not links and not tickets:
        return base
    return replace(base, open=(*base.open, *links), link_tickets=tickets)


# //// Neoffice — added: the token is not the permission.
# ////
# //// generate_wopi_token() freezes `file_id` and `can_write` at the instant the
# //// editor opened and signs them for jwt_expiry_hours. Nothing here re-read the
# //// Drive permissions afterwards, so unsharing a document — or revoking a
# //// collaborator's write access, or moving the file — changed nothing for anyone
# //// who already had the editor open, or who kept the token: they went on reading
# //// and SAVING for the whole life of the token. Revocation has to be immediate to
# //// mean anything, so every read and every write re-checks the live grants of
# //// the user the token names. The token remains what authenticates the caller
# //// (the request carries no session); it is no longer what authorises the operation.
def check_token_permission(row, token_data: dict, role: int) -> bool:
    """True if the token's user still holds `role` on the node right now."""
    user = token_data.get("user_id") or "Guest"
    # A disabled account holds nothing (neoffice-maintenance#2296): disabling a user closed their sessions but not
    # the editor tokens they held, which kept reading and saving their files until they expired.
    if user != "Guest" and not frappe.db.get_value("User", user, "enabled"):
        return False
    try:
        return bool(check(row, role, principals_of(token_data)))
    except DriveError:
        return False


def require_token_permission(row, token_data: dict, role: int) -> None:
    """Refuse the WOPI operation if the token's user lost `role` on the node."""
    if not check_token_permission(row, token_data, role):
        frappe.throw(_("You don't have permission to access this file"), frappe.PermissionError)


def read_file_content(row, principals: Principals) -> bytes:
    """Read the file bytes through the Drive (handles every storage driver)."""
    stream, _mime = node_core.read_file(principals, row.name)
    with stream:
        return stream.read()


# //// Neoffice — what the content of a node is at this moment, for the editors' optimistic concurrency (craft.py).
# //// The node's blob names its bytes (one blob per content) and `modified` moves for any change of the row, a
# //// rename or a share included: a document somebody else only renamed would read as "changed since you opened
# //// it". The blob moves only when the bytes do (an editor save, an upload, a WebDAV PUT, a restored version).
def content_version(row) -> str:
    return f"{row.blob or ''}|{row.size or 0}"


# //// Neoffice — an HTTP header the page can read. `set_response_header` above writes `frappe.response.headers`,
# //// a key of the response dict that nothing turns into a header; the real ones are `frappe.local.response_headers`
# //// (v16 natively, v15 through suite_core/v15_response_headers.py). Measured on osiris, 14.10.2026: the page read
# //// `null` for the header set the first way.
def send_content_version(row) -> None:
    headers = getattr(frappe.local, "response_headers", None)
    if headers is not None:
        headers["X-Neoffice-Content-Version"] = content_version(row)


def validate_access_token(file_id: str) -> dict:
    """Validate access token from request and return token data."""
    # Token comes via X-WOPI-Access-Token header or query param
    access_token = frappe.request.headers.get("X-WOPI-Access-Token")
    if not access_token:
        access_token = frappe.request.args.get("access_token")
    if not access_token:
        frappe.throw(_("Access token missing"), frappe.AuthenticationError)

    token_data = validate_wopi_token(access_token)

    if token_data.get("file_id") != file_id:
        frappe.throw(_("Invalid token for this file"), frappe.AuthenticationError)

    return token_data


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_file(file_id: str):
    """WOPI GetFile endpoint — GET /wopi/files/{file_id}/contents."""
    # //// Neoffice — the token data is kept: the read is re-authorised below.
    token_data = validate_access_token(file_id)

    row = get_wopi_file(file_id)
    # //// Neoffice — see check_token_permission above: a token outlives the share it
    # //// was minted under, so the read is re-authorised against the live grants.
    require_token_permission(row, token_data, READ)

    content = read_file_content(row, principals_of(token_data))

    file_name = row.title or ""
    extension = ("." + file_name.rsplit(".", 1)[-1].lower()) if "." in file_name else ""

    frappe.response.filename = file_name
    frappe.response.filecontent = content
    frappe.response.type = "binary"
    set_response_header("Content-Type", CONTENT_TYPES.get(extension, "application/octet-stream"))
    set_response_header("X-WOPI-ItemVersion", str(row.modified))
    # //// Neoffice — the version the editor says it opened when it saves (see put_file).
    send_content_version(row)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def put_file(file_id: str):
    """WOPI PutFile endpoint — POST /wopi/files/{file_id}/contents."""
    token_data = validate_access_token(file_id)

    if not token_data.get("can_write"):
        frappe.throw(_("Write permission denied"), frappe.PermissionError)

    row = get_wopi_file(file_id)

    # //// Neoffice — see check_token_permission above. `can_write` in the token says
    # //// what was true when the editor opened, up to jwt_expiry_hours ago; this says
    # //// what is true now, and it is the one that decides whether bytes land.
    require_token_permission(row, token_data, EDIT)
    if row.state != "Active":
        frappe.throw(_("Trashed Drive nodes are read-only"), frappe.PermissionError)
    node_core.require_replaceable(row)

    # //// Neoffice — optimistic concurrency (craft.py). The editor saving from the Drive page holds no lock, so two
    # //// people editing the same document would overwrite each other without a word. It says which content it
    # //// opened in X-Neoffice-Base-Version: when the file has changed since, nothing is written (409) and the page
    # //// offers a copy. A save that names no version (the person chose to replace) writes without the check.
    # //// The lock calls of the WOPI protocol (LOCK, UNLOCK…) went with Collabora, the only client that used them.
    base_version = frappe.request.headers.get("X-Neoffice-Base-Version")
    if base_version and base_version != content_version(row):
        frappe.local.response.http_status_code = 409
        send_content_version(row)
        return {"error": "The file changed since it was opened"}

    content = frappe.request.get_data()
    if len(content) > MAX_SAVE_BYTES:
        frappe.throw(_("The document is too large"), frappe.ValidationError)

    # The save is a replacement of the node's head, as a WebDAV PUT is: the Drive charges what it adds to the root
    # (and refuses over the quota), keeps the previous bytes as an automatic version, and hands out the new strong
    # ETag. One transaction: a failure anywhere leaves the document as it was.
    principals = principals_of(token_data)
    blob = put_blob(io.BytesIO(content), is_private=True, filename=row.title)
    node_core.update(principals, row.name, blob=blob.name, size=blob.file_size, mime=blob.mime_type)
    frappe.db.commit()

    saved = node_core._node(row.name)
    set_response_header("X-WOPI-ItemVersion", str(saved.modified))
    # //// Neoffice — the version the next save of the same editor builds on.
    send_content_version(saved)

    return {}


# =============================================================================
# Nginx-routable wrapper endpoint — the nginx wopi.conf snippet rewrites
# /wopi/files/{id}/contents onto this method.
# =============================================================================


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def handle_contents(file_id: str):
    """Handle /wopi/files/{file_id}/contents — GET = GetFile, POST = PutFile."""
    if frappe.request.method == "GET":
        return get_file(file_id)
    elif frappe.request.method == "POST":
        return put_file(file_id)
