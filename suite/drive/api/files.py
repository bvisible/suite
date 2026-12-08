# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlparse  # //// Neoffice — urlparse: create_link (maintenance#1820)

import frappe
import mimemapper
from frappe.rate_limiter import rate_limit
from frappe.utils import validate_url
from pypika import Order
from werkzeug.utils import secure_filename, send_file
from werkzeug.wrappers import Response
from werkzeug.wsgi import wrap_file

from suite.drive.api.storage import acquire_owner_storage_lock, validate_quota
from suite.drive.utils import (
    ATTACHMENT_CONTENT_DOCTYPE,
    STATUS_ACTIVE,
    STATUS_TRASHED,
    WRITER_CONTENT_DOCTYPE,
    apply_file_size_delta,
    create_drive_file,
    # //// Neoffice — a folder's names given out one request at a time (suite/drive/utils, hold_folder_names; maintenance#1598)
    free_file_name,
    get_file_type,
    get_new_file_name,
    get_user_folder,
    # //// Neoffice — see free_file_name above
    hold_folder_names,
    taken_in_folder,
    update_file_size,
    validate_filename,
)
from suite.drive.utils import get_root_folder as drive_root
from suite.drive.utils.api import prettify_file
from suite.drive.utils.files import (
    FileManager,
    content_disposition,
    get_s3_key,
    get_s3_url,
    # //// Neoffice — a name is never "." nor ".." (neoffice-maintenance#2296, create_folder, ensure_path)
    refuse_dot_name,
    # //// Neoffice — the files of a folder follow it by their url (maintenance#1820, toggle_entity_status)
    repoint_descendants,
    storage_key,
    stored_on_disk,
)
from suite.drive.utils.users import mark_as_viewed

from .permissions import user_has_permission

FORBIDDEN_DOWNLOAD_TYPES = ["Folder", "Link", "Presentation"]


def _is_downloadable(file):
    """Whether `file` is stored as bytes that can be served.

    A Writer document's content is in the database, and its `file_url` points at a
    folder. An uploaded Word file also has file_type "Document", so the type cannot
    tell them apart. The mime check keeps refusing an old Writer document whose
    Writer Document link is missing.
    """
    is_writer_document = file.content_doctype == WRITER_CONTENT_DOCTYPE or file.mime_type == "frappe_doc"
    return file.file_type not in FORBIDDEN_DOWNLOAD_TYPES and not is_writer_document


@frappe.whitelist(allow_guest=True)
def upload_file(
    total_file_size: int = 0,
    file_modified: int | None = None,
    fullpath: str | None = None,
    parent: str | None = None,
    embed: int = 0,
):
    """
    Accept chunked file contents via a multipart upload.
    Store the file on disk, and insert a corresponding DriveFile doc.
    Works with normal uploads, and embeds.
    :return: DriveFile doc once the entire file has been uploaded
    """
    checks = frappe.get_hooks("validate_drive_upload")
    for check in checks:
        res = frappe.call(check, file=frappe.request.files["file"], parent=parent, embed=embed)
        if res is not None and res is not True:
            frappe.throw(res or "This upload was cancelled by a validation check.", TypeError)

    parent = parent or get_user_folder().name

    if not user_has_permission(parent, "upload"):
        frappe.throw("Ask the folder owner for upload access.", frappe.PermissionError)
    # //// Neoffice — a folder in the trash takes no file, nor does one inside it (maintenance#1820): the file's place
    # //// would be inside the trashed folder's, which the private-file check refuses after the upload, with a message
    # //// about permissions.
    folder, seen = parent, set()
    while folder and folder not in seen:
        seen.add(folder)
        status, folder = frappe.db.get_value("File", folder, ["status", "folder"]) or (None, None)
        if status != STATUS_ACTIVE:
            frappe.throw(frappe._("This folder is in the trash"), frappe.ValidationError)

    if fullpath:
        parent = ensure_path(fullpath, parent)

    # Support both chunked and non-chunked uploads
    if frappe.form_dict.chunk_index:
        current_chunk = int(frappe.form_dict.chunk_index)
        total_chunks = int(frappe.form_dict.total_chunk_count)
        offset = int(frappe.form_dict.chunk_byte_offset)
    else:
        offset = 0
        current_chunk = 0
        total_chunks = 1

    file = frappe.request.files["file"]
    # //// Neoffice — the file's name is no longer chosen here: it is given out once the last chunk is in (below)
    upload_session = frappe.form_dict.uuid
    if not upload_session and total_chunks == 1:
        upload_session = frappe.generate_hash(12)
    if not isinstance(upload_session, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,64}", upload_session):
        frappe.throw("Invalid upload session.", frappe.ValidationError)
    # //// Neoffice — the staging file is named after the upload, not after the name the file will get: that name is
    # //// given out under the folder's lock once the last chunk is in (below), and every chunk of one upload must land
    # //// in the same staging file even if a sibling takes the name meanwhile.
    temp_path = get_upload_path(f"{upload_session}_{secure_filename(file.filename)}")
    # //// Neoffice — the bytes of an upload count from its first chunk (neoffice-maintenance#2296): the quota was
    # //// asked once the last chunk was in, and an upload that never sent it grew its staging file with no limit, in a
    # //// place no row names (the hourly sweep clears what is left: scripts.clear_download_archives). Each chunk now
    # //// asks for the size the upload declares (an upload in several chunks declares one, as every client of the
    # //// Drive does), and the staged bytes never pass it.
    declared_size = max(frappe.utils.cint(total_file_size), 0)
    if total_chunks > 1 and not declared_size:
        frappe.throw(frappe._("An upload in several parts must declare its size"), frappe.ValidationError)
    validate_quota(incoming_size=declared_size)
    with temp_path.open("ab") as f:
        f.seek(offset)
        f.write(file.stream.read())
        # //// Neoffice — see the quota above
        overflow = bool(declared_size) and f.tell() > declared_size
        if not overflow and (not f.tell() >= int(total_file_size) or current_chunk != total_chunks - 1):
            return
    # //// Neoffice — see the quota above
    if overflow:
        temp_path.unlink(missing_ok=True)
        frappe.throw(frappe._("The upload is larger than the size it declared"), frappe.ValidationError)

    # Validate that file size is matching
    file_size = temp_path.stat().st_size
    # //// Neoffice — the WebDAV reads `content_hash` for its strong ETag and its `oc:checksums` (webdav/properties.py), and
    # //// a synchronising client compares files by it. An upload of the web page left the column empty (the framework
    # //// would have put an MD5 there): the SHA-256 is taken here, from the assembled file, before it is moved.
    with temp_path.open("rb") as assembled:
        content_hash = hashlib.file_digest(assembled, "sha256").hexdigest()
    # //// Neoffice — the name is given out here, while this request holds the folder's names, and after the commit that
    # //// shows it what the requests before it made (suite/drive/utils, hold_folder_names): chosen when the request came
    # //// in, two uploads of one name at once got the same one, and two rows shared one blob (maintenance#1598). Nothing
    # //// of this request is written yet but the folders of ensure_path, which stay anyway; and before the storage
    # //// lock, which that commit would release.
    hold_folder_names(parent, commit=True)
    acquire_owner_storage_lock(frappe.session.user)
    try:
        validate_quota(incoming_size=file_size)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    # //// Neoffice — a plain read: this request committed once it held the folder's names (hold_folder_names)
    file_name = free_file_name(file.filename, parent, locking=False)
    manager = FileManager()
    # //// Neoffice — and a name whose place on the disk is empty (maintenance#1820): bytes that no row names (an upload
    # //// whose request failed after its bytes were placed) were replaced without a word; FileManager.upload_file now
    # //// refuses to, so the name goes on to the next free one
    file_name = _free_on_disk(file_name, parent, manager, embed)

    mime_type = mimemapper.get_mime_type(str(temp_path), native_first=False)
    file_type = get_file_type(mime_type)
    # //// Neoffice — the FileManager is made above, where the name is given out

    drive_file = create_drive_file(
        file_name,
        parent,
        file_type,
        lambda file: "/" + str(manager.get_disk_path(file, embed)),
        mime_type,
        file_size,
        int(file_modified) / 1000 if file_modified else None,
    )

    # //// Neoffice — see content_hash above.
    drive_file.db_set("content_hash", content_hash, update_modified=False)

    # Upload and update parent folder size
    manager.upload_file(temp_path, drive_file, not embed)
    # Change path to be s3 compatible
    if manager.s3_enabled:
        drive_file.file_url = get_s3_url(get_s3_key(drive_file.file_url))
        drive_file.flags.drive_sets_url = True  # //// Neoffice — the Drive gives the address (File.validate)
        drive_file.save()

    try:
        update_file_size(parent, file_size)
    except Exception:
        # Find a cleaner way to handle folder sizes as multiple simultaneous uploads will break this
        pass

    # //// Neoffice — upstream published the new file's row with no user and no room, to every session of the site:
    # //// each browser received the name, owner and folder of every file anyone uploaded, private folders included
    # //// (maintenance#1532). Now to the room of its folder, which a Drive page joins for the folder it shows and which
    # //// Frappe opens only to those who may read that folder (can_subscribe_doc, the File permission hook), and to
    # //// the uploader's own sessions. Two publishes: a `user` takes precedence over a document's room.
    added = {"file": prettify_file(drive_file.as_dict())}
    frappe.publish_realtime("list-add", added, doctype="File", docname=parent)
    frappe.publish_realtime("list-add", added, user=frappe.session.user)

    return drive_file


@frappe.whitelist(allow_guest=True)
def get_thumbnail(entity_name: str):
    drive_file = frappe.get_cached_doc("File", entity_name)

    # Permission first, so callers can't probe type/existence of files they can't read.
    if not user_has_permission(drive_file, "read"):
        frappe.throw("No permission", frappe.PermissionError)

    # Thumbnails only exist for these types; bail before touching storage otherwise.
    if drive_file.is_folder or drive_file.file_type not in ("Image", "Video", "PDF"):
        return ""

    try:
        thumbnail = FileManager().get_thumbnail(entity_name)
        thumbnail_data = BytesIO(thumbnail.read())
        thumbnail.close()
    except Exception:
        return ""

    response = Response(
        wrap_file(frappe.request.environ, thumbnail_data),
        direct_passthrough=True,
    )
    response.headers.set("Content-Type", "image/webp")
    response.headers.set("Cache-Control", "private, max-age=3600")
    response.headers.set("Content-Disposition", "inline", filename=entity_name)
    return response


@frappe.whitelist()
def create_folder(file_name: str, parent: str | None = None):
    # //// Neoffice — before anything is made on the disk (neoffice-maintenance#2296): a folder called ".." climbed one
    # //// directory, and an upload below a few of them landed outside the Drive.
    refuse_dot_name(file_name)
    parent = parent or get_user_folder().name

    parent_doc = frappe.get_doc("File", parent)
    if not user_has_permission(parent_doc, "upload"):
        frappe.throw(
            "You don't have permissions for this.",
            frappe.PermissionError,
        )
    validate_filename(file_name, parent, "Folder", error=f"Folder '{file_name}' already exists.")
    # //// Neoffice — looked for again while this request holds the folder's names (suite/drive/utils, hold_folder_names):
    # //// two requests making one folder at once both passed the check above and made two folders sharing one directory.
    # //// Any entry of that name counts, a file too: its blob and the folder's directory would be the same path. Without a
    # //// commit: other apps call this from their own writes.
    hold_folder_names(parent)
    if taken_in_folder(parent, file_name) is not None:
        frappe.throw(f"'{file_name}' already exists in this folder.", frappe.ValidationError)

    manager = FileManager()
    path = manager.create_folder(
        frappe._dict(
            {
                "file_name": file_name,
                "parent_path": Path(storage_key(parent_doc.file_url or "")),
            }
        )
    )

    return create_drive_file(
        file_name,
        parent,
        "Folder",
        path,
    )


def ensure_path(fullpath, parent=None):
    """
    Walk through a folder path and ensure every part exists.

    :param fullpath: Path string, e.g. "foo/bar/baz"
    :param parent: Optional starting folder (defaults to the user folder)
    :return: The name of the deepest folder
    """
    parts = Path(fullpath).parts
    # //// Neoffice — every folder of the path is an entry, and the path is relative to `parent`
    # //// (neoffice-maintenance#2296): "../../x" made one folder per "..", each a directory higher, and the file's
    # //// bytes were written where the last one led. Path("a/./b").parts has no ".": only ".." and a root are left.
    if Path(fullpath).is_absolute():
        frappe.throw(frappe._("This name cannot be used: {0}").format(fullpath), frappe.ValidationError)
    for folder in parts:
        refuse_dot_name(folder)
    current_parent = parent or get_user_folder().name

    for folder in parts[:-1]:
        exists = frappe.db.get_value(
            "File",
            {
                "file_name": folder,
                "is_folder": 1,
                "status": STATUS_ACTIVE,
                "folder": current_parent,
            },
            "name",
        )
        if not exists:
            # //// Neoffice — the uploads of one new folder's files arrive together, and each found the folder missing:
            # //// it is looked for again while this request holds the parent's names (suite/drive/utils,
            # //// hold_folder_names), and the one a concurrent upload has just made is used, instead of a second folder
            # //// sharing its directory. With the commit: upload_file calls this before it writes anything (the folders
            # //// this loop made stay anyway), and every plain read that follows, of that folder's own row among others
            # //// (its path on the disk), must see it.
            hold_folder_names(current_parent, commit=True)
            made = taken_in_folder(current_parent, folder, locking=False)
            if made is not None and made.is_folder:
                current_parent = made.name
                continue
            # use the higher-level folder creation
            doc = create_folder(folder, parent=current_parent)
            current_parent = doc.name
        else:
            current_parent = exists
    return current_parent


# //// Neoffice — added (maintenance#1820, upload_file): `file_name`, else the first `title (n).ext` free in the folder
# //// (plain reads, as upload_file's) whose place on the disk is empty too. Flat storage keys a place by id: as given.
def _free_on_disk(file_name: str, parent: str, manager: FileManager, embed=False) -> str:
    if manager.flat or manager.s3_enabled:
        return file_name
    parent_path = Path(storage_key(frappe.db.get_value("File", parent, "file_url") or ""))

    def place_is_empty(name):
        place = manager.get_disk_path(frappe._dict(file_name=name, parent_path=parent_path), embed)
        place = manager.site_folder / place
        return not (place.exists() or place.is_symlink())

    if place_is_empty(file_name):
        return file_name
    title, extension = os.path.splitext(file_name)
    for number in range(1, 10_000):
        candidate = f"{title} ({number}){extension}"
        if taken_in_folder(parent, candidate, locking=False) is None and place_is_empty(candidate):
            return candidate
    frappe.throw(frappe._("No free name in this folder"), frappe.ValidationError)


@frappe.whitelist()
def create_link(file_name: str, link: str, parent: str | None = None):
    parent = parent or get_user_folder().name
    # //// Neoffice — a link is an address on the web (maintenance#1820): one written as a place of the site's files
    # //// ("private/files/…") counted as naming that place, and held a colleague's name in advance
    # //// (FileManager.named_by_another_row). Only http and https, with a host.
    parsed = urlparse(link or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        frappe.throw(frappe._("A link must be an http or https address"), frappe.ValidationError)

    if not user_has_permission(parent, "upload"):
        frappe.throw(
            "Cannot create link due to insufficient permissions.",
            frappe.PermissionError,
        )

    validate_filename(file_name, parent, "Link", error=f"Link '{file_name}' already exists.")
    validate_url(link, throw=True, valid_schemes=("http", "https"))

    drive_file = frappe.get_doc(
        {
            "doctype": "File",
            "is_private": 1,
            "file_name": file_name,
            "file_url": link,
            "file_type": "Link",
            "file_modified": frappe.utils.now_datetime(),
            "folder": parent,
        }
    )
    # file_created skips the framework's checks, and a link to this site can name a private file
    drive_file.validate_private_file_access()
    drive_file.flags.file_created = True
    drive_file.insert()

    return drive_file


@frappe.whitelist(allow_guest=True)
def create_auth_token(entity_name: str):
    if not user_has_permission(entity_name, "read"):
        raise frappe.PermissionError("You do not have permission to view this file")
    token = frappe.get_doc(
        {
            "doctype": "Drive Token",
            "file": entity_name,
            "user": frappe.session.user,
            "expiry": frappe.utils.add_to_date(None, minutes=5),
        }
    ).insert(ignore_permissions=True)
    return token.name


@frappe.whitelist(allow_guest=True)
def get_file_content(entity_name: str, trigger_download: bool = False, token: str | None = None):
    """
    Central function to get files.
    """
    if token:
        # Single-use capability minted by create_auth_token, for cookieless
        # fetches (e.g. the Office Online preview).
        auth = frappe.db.get_value("Drive Token", token, ["file", "expiry"], as_dict=True)
        if not auth or auth.file != entity_name or frappe.utils.now_datetime() > auth.expiry:
            raise frappe.PermissionError("You do not have permission to view this file")
        frappe.delete_doc("Drive Token", token, ignore_permissions=True, force=True)
    elif not user_has_permission(entity_name, "read"):
        raise frappe.PermissionError("You do not have permission to view this file")

    file = frappe.get_value(
        "File",
        {"name": entity_name},
        [
            "name",
            "file_name",
            "file_type",
            "status",
            "file_url",
            "is_private",
            "mime_type",
            "content_doctype",
        ],
        as_dict=1,
    )

    if not file or not _is_downloadable(file) or file.status != STATUS_ACTIVE:
        frappe.throw("Not found", frappe.DoesNotExistError)

    if not file.is_private:
        # Public files (adopted framework uploads) are served straight off /files.
        frappe.local.response["type"] = "redirect"
        frappe.local.response["location"] = file.file_url
        return

    return get_file_internal(file, trigger_download)


def _serve_resumable(manager, key, download_name, mime_type=None):
    """Range/resume-capable download served by storage, not this worker.

    S3 → presigned URL; disk+nginx → X-Accel-Redirect; disk → send_file.
    """
    if manager.s3_enabled and not stored_on_disk(key):
        frappe.local.response["type"] = "redirect"
        frappe.local.response["location"] = manager.presigned_url(key, download_name, mime_type)
        return

    xaccel_prefix = frappe.conf.get("drive_xaccel_prefix")
    if xaccel_prefix:
        key = str(manager.get_local_path(key).relative_to(manager.site_folder.resolve()))
        response = Response(status=200)
        # header values must be latin-1 and nginx expects an encoded URI
        response.headers["X-Accel-Redirect"] = f"{xaccel_prefix.rstrip('/')}/{quote(key)}"
        response.headers["Content-Disposition"] = content_disposition(download_name)
        if mime_type:
            response.headers["Content-Type"] = mime_type
        return response

    response = send_file(
        str(manager.get_local_path(key)),
        mimetype=mime_type or "application/octet-stream",
        as_attachment=True,
        download_name=download_name,
        conditional=True,
        max_age=0,
        environ=frappe.request.environ,
    )
    # advertise ranges on the 200 too, so browsers resume rather than restart
    response.headers["Accept-Ranges"] = "bytes"
    return response


def get_file_internal(file, trigger_download=0):
    if not trigger_download and file.file_type == "Video" and frappe.request.headers.get("Range"):
        return stream_file_content(file.name)

    manager = FileManager()
    if trigger_download:
        return _serve_resumable(manager, storage_key(file.file_url), file.file_name, file.get("mime_type"))
    # //// Neoffice — an inline file runs on the app's origin: anything not known to be passive is neutralized (below)
    return passive_inline(
        send_file(
            manager.get_file(file),
            as_attachment=False,
            conditional=True,
            max_age=3600,
            download_name=file.file_name,
            environ=frappe.request.environ,
        ),
        file.file_name,
    )


# //// Neoffice — a file shown in place is untrusted content served from the app's origin: an HTML, SVG or XML file
# //// opened from the Drive (or deposited there from a mail attachment) would run its scripts with the viewer's session.
# //// Pictures, PDF, audio, video and plain text stay viewable in place; anything else is handed over as a download
# //// with the sandbox WebDAV gives every file (webdav/get.py, _neutralize_active_content), and no type is ever sniffed.
# //// The download is what protects: a later hook may rewrite the CSP (v15_response_headers), none rewrites it.
PASSIVE_INLINE_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "image/bmp",
        "image/avif",
        "image/heic",
        "image/tiff",
        "application/pdf",
        "text/plain",
    }
)


def passive_inline(response: Response, download_name: str) -> Response:
    """`response` with the headers that keep an inline file passive: never sniffed, and, unless its type is one a browser
    shows without running anything, a download (`download_name`) under a sandbox."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    kind = (response.mimetype or "").lower()
    if not (kind in PASSIVE_INLINE_TYPES or kind.startswith(("audio/", "video/"))):
        response.headers["Content-Security-Policy"] = "sandbox"
        response.headers["Content-Disposition"] = content_disposition(download_name or "file")
    return response


@frappe.whitelist(allow_guest=True)
def stream_file_content(entity_name: str):
    """
    Stream file content and optionally trigger download

    :param entity_name: Document-name of the file whose content is to be streamed
    :param drive_entity: Drive Entity record object
    """
    range_header = frappe.request.headers.get("Range")
    if not range_header:
        return get_file_content(entity_name)
    entity = frappe.get_doc("File", entity_name)
    if not user_has_permission(entity, "read"):
        raise frappe.PermissionError("You do not have permission to view this file")

    if not entity.is_private:
        frappe.local.response["type"] = "redirect"
        frappe.local.response["location"] = entity.file_url
        return

    size = entity.file_size
    byte1, byte2 = 0, None

    m = re.search(r"(\d+)-(\d*)", range_header)
    g = m.groups()

    if g[0]:
        byte1 = int(g[0])
    if g[1]:
        byte2 = int(g[1])

    length = size - byte1

    max_length = 20 * 1024 * 1024  # 20 MB in bytes
    if length > max_length:
        length = max_length

    if byte2 is not None:
        length = byte2 - byte1

    manager = FileManager()
    data = None
    if manager.s3_enabled and not stored_on_disk(entity.file_url):
        data = manager.get_file(entity, f"bytes={byte1}-{byte1 + length - 1}")
    else:
        with manager.open_file(storage_key(entity.file_url)) as f:
            f.seek(byte1)
            data = f.read(length)

    res = Response(data, 206, mimetype=entity.mime_type, direct_passthrough=True)
    res.headers.add("Content-Range", "bytes {0}-{1}/{2}".format(byte1, byte1 + length - 1, size))
    return res


def _iter_folder_files(entity_name, prefix=""):
    """Recursively yield (arcname, file) for downloadable files in a folder.

    Read is checked per child, not once at the top: access does not simply cascade
    — a deny row anywhere below cuts it, and the Drive root is readable by every
    logged-in user, so a single top-level check would hand out the whole tree.

    Writer documents and links have no underlying blob, so they're skipped.
    """
    children = frappe.get_all(
        "File",
        filters={"folder": entity_name, "status": STATUS_ACTIVE},
        fields=[
            "name",
            "file_name",
            "is_folder",
            "file_type",
            "file_url",
            "mime_type",
            "content_doctype",
            # //// Neoffice — file_size: the archive's size is weighed first (neoffice-maintenance#2296, download_folder)
            "file_size",
        ],
    )
    for child in children:
        if not user_has_permission(child.name, "read"):
            continue
        arcname = f"{prefix}{child.file_name}"
        if child.is_folder:
            yield from _iter_folder_files(child.name, prefix=f"{arcname}/")
        elif _is_downloadable(child) and child.file_url:
            yield arcname, child


def _collect_download_files(entity_names):
    """Expand the selected top-level entities into (arcname, file) pairs.

    Read is checked here and again per descendant in `_iter_folder_files`; a single
    folder nests its contents under its own file name.
    """
    # //// Neoffice — each file once (neoffice-maintenance#2296): the selection was taken as sent, and one readable
    # //// file named twenty thousand times made a zip of twenty thousand copies on the site's disk. A name chosen
    # //// twice, or a file that is also inside a chosen folder, now goes in the archive at its first place.
    seen = set()
    for arcname, entity in _collect_download_files_as_sent(list(dict.fromkeys(entity_names or []))):
        if entity.name in seen:
            continue
        seen.add(entity.name)
        yield arcname, entity


# //// Neoffice — upstream's _collect_download_files, renamed: _collect_download_files above keeps each file once
def _collect_download_files_as_sent(entity_names):
    for name in entity_names:
        if not user_has_permission(name, "read"):
            raise frappe.PermissionError("You do not have permission to download this file")
        entity = frappe.get_value(
            "File",
            name,
            [
                "name",
                "file_name",
                "is_folder",
                "file_type",
                "file_url",
                "status",
                "mime_type",
                "content_doctype",
                # //// Neoffice — file_size: see _iter_folder_files
                "file_size",
            ],
            as_dict=True,
        )
        if not entity or entity.status != STATUS_ACTIVE:
            continue
        if entity.is_folder:
            yield from _iter_folder_files(entity.name, prefix=f"{entity.file_name}/")
        elif _is_downloadable(entity) and entity.file_url:
            yield entity.file_name, entity


DOWNLOAD_TTL = 60 * 60  # finished archives live for an hour
# a build's cache entry must outlive queue wait + the job timeout, or polls 404
# on a still-running build
BUILDING_TTL = 3 * 60 * 60
ARCHIVE_DIR = "private/files/.drive-downloads"


def _download_cache_key(token):
    return f"drive-download:{token}"


def _build_zip(manager, files, fileobj):
    """Write a ZIP_STORED archive to a seekable file, streaming each file in."""
    with zipfile.ZipFile(fileobj, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
        for arcname, child in files:
            info = zipfile.ZipInfo(arcname)
            info.compress_type = zipfile.ZIP_STORED
            with zf.open(info, "w") as dest:
                for block in manager.iter_blocks(child):
                    dest.write(block)


def _write_archive(token, files):
    """Build the zip into storage; return (storage_key, size). S3 builds to
    a temp file then uploads so nothing lands half-formed."""
    manager = FileManager()
    key = f"{ARCHIVE_DIR}/{token}.zip"
    if manager.s3_enabled:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            with open(tmp_path, "wb") as fh:
                _build_zip(manager, files, fh)
            size = os.path.getsize(tmp_path)
            s3_key = f".drive-downloads/{token}.zip"
            manager.conn.upload_file(tmp_path, manager.bucket, s3_key)
            return s3_key, size
        finally:
            os.remove(tmp_path)
    else:
        target = manager.site_folder / key
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "wb") as fh:
            _build_zip(manager, files, fh)
        return key, os.path.getsize(target)


def _publish_download_status(token, user, status, **extra):
    """Push the terminal build state over the user's realtime room so the
    client can drop polling and just listen."""
    frappe.publish_realtime("drive-download-status", {"token": token, "status": status, **extra}, user=user)


def build_download_archive(token, entities, zip_name, user):
    """Background job: build the archive as `user` and publish its state to cache."""
    cache = frappe.cache()
    cache_key = _download_cache_key(token)
    frappe.set_user(user)
    try:
        files = list(_collect_download_files(entities))
        if not files:
            raise frappe.NotFound("No downloadable files found")
        key, size = _write_archive(token, files)
        cache.set_value(
            cache_key,
            {"status": "ready", "owner": user, "key": key, "file_name": zip_name, "size": size},
            expires_in_sec=DOWNLOAD_TTL,
        )
        _publish_download_status(token, user, "ready", size=size)
    except Exception as e:
        frappe.log_error("Drive: archive build failed", e)
        cache.set_value(
            cache_key,
            {"status": "failed", "owner": user, "error": str(e)},
            expires_in_sec=DOWNLOAD_TTL,
        )
        _publish_download_status(token, user, "failed", error=str(e))


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=10, seconds=10 * 60)
def download_folder(entities: str):
    """Enqueue a zip build and return a token; client polls download_status then
    fetches download_archive. Avoids timing out large folders into a corrupt zip.

    :param entities: JSON list of File names (the user's selection)
    """
    if isinstance(entities, str):
        entities = frappe.parse_json(entities)
    if not entities:
        frappe.throw("Nothing to download", ValueError)
    # //// Neoffice — a selection names each entry once (neoffice-maintenance#2296, _collect_download_files)
    if not isinstance(entities, list) or not all(isinstance(name, str) for name in entities):
        frappe.throw("Nothing to download", ValueError)
    entities = list(dict.fromkeys(entities))

    # resolve up front so a permission error surfaces here, not in the job
    files = list(_collect_download_files(entities))
    if not files:
        frappe.throw("No downloadable files found", frappe.NotFound)
    # //// Neoffice — and the archive must fit on the disk with room to spare (neoffice-maintenance#2296): it is written
    # //// whole to the site's files before it is sent, beside everyone's files.
    _refuse_archive_too_large(files)

    cache = frappe.cache()
    user = frappe.session.user

    # same selection already building or built → hand back that token instead of
    # burning another job + artifact
    selection_key = (
        f"drive-download-sel:{user}:{hashlib.sha1(json.dumps(sorted(entities)).encode()).hexdigest()}"
    )
    existing = cache.get_value(selection_key)
    if existing:
        entry = cache.get_value(_download_cache_key(existing))
        if entry and entry.get("status") in ("building", "ready"):
            return {"token": existing, "file_name": entry["file_name"]}

    if len(entities) == 1:
        zip_name = f"{frappe.get_value('File', entities[0], 'file_name')}.zip"
    else:
        zip_name = f"Drive Download {frappe.utils.now()}.zip"

    token = secrets.token_urlsafe(24)
    cache.set_value(
        _download_cache_key(token),
        {"status": "building", "owner": user, "file_name": zip_name},
        expires_in_sec=BUILDING_TTL,
    )
    cache.set_value(selection_key, token, expires_in_sec=BUILDING_TTL)
    frappe.enqueue(
        "suite.drive.api.files.build_download_archive",
        queue="long",
        timeout=3600,
        token=token,
        entities=entities,
        zip_name=zip_name,
        user=user,
    )
    return {"token": token, "file_name": zip_name}


# //// Neoffice — added (neoffice-maintenance#2296, download_folder): refuse an archive the disk would not hold, leaving
# //// a tenth of the volume (at least 1 GiB) free. S3 builds it in a local temporary file first, so it counts too.
def _refuse_archive_too_large(files):
    import shutil

    total = sum(int(entity.get("file_size") or 0) for _arcname, entity in files)
    try:
        usage = shutil.disk_usage(frappe.get_site_path("private", "files"))
    except OSError:
        return
    margin = max(usage.total // 10, 1024**3)
    if total > usage.free - margin:
        frappe.throw(frappe._("This selection is too large to download at once"), frappe.ValidationError)


def _get_download_entry(token):
    entry = frappe.cache().get_value(_download_cache_key(token))
    if not entry or entry.get("owner") != frappe.session.user:
        frappe.throw("Not found", frappe.DoesNotExistError)
    return entry


@frappe.whitelist(allow_guest=True)
def download_status(token: str):
    """Poll the state of an archive build: building | ready | failed."""
    entry = _get_download_entry(token)
    return {"status": entry["status"], "error": entry.get("error"), "size": entry.get("size")}


@frappe.whitelist(allow_guest=True)
def download_archive(token: str):
    """Serve a finished archive as a Range/resume-capable download."""
    entry = _get_download_entry(token)
    if entry.get("status") != "ready":
        frappe.throw("Not found", frappe.DoesNotExistError)
    return _serve_resumable(FileManager(), entry["key"], entry["file_name"], "application/zip")


@frappe.whitelist()
def set_favourite(entities: list | None = None, clear_all: bool = False):
    """
    Favouite or unfavourite DriveEntities for specified user

    :param entities: List[dict] of document names and whether favorite
    :raises ValueError: If decoded entity_names is not a list
    """
    if clear_all:
        return frappe.db.delete("Drive Favourite", {"user": frappe.session.user})

    if not isinstance(entities, list):
        frappe.throw(f"Expected list but got {type(entities)}", ValueError)

    for entity in entities:
        existing_doc = frappe.db.exists(
            {
                "doctype": "Drive Favourite",
                "entity": entity["name"],
                "user": frappe.session.user,
            }
        )
        if not entity.get("is_favourite"):
            entity["is_favourite"] = not existing_doc

        if not isinstance(entity["is_favourite"], bool):
            entity["is_favourite"] = json.loads(entity["is_favourite"])

        if not entity["is_favourite"] and existing_doc:
            frappe.delete_doc("Drive Favourite", existing_doc)
        elif entity["is_favourite"] and not existing_doc:
            frappe.get_doc(
                {
                    "doctype": "Drive Favourite",
                    "entity": entity["name"],
                    "user": frappe.session.user,
                }
            ).insert()


@frappe.whitelist()
def remove_or_restore(entity_names: list[str] | str):
    """
    To move entities to or restore entities from the trash

    :param entity_names: List of document-names
    """
    if isinstance(entity_names, str):
        entity_names = json.loads(entity_names)
    if not isinstance(entity_names, list):
        frappe.throw(f"Expected list but got {type(entity_names)}", ValueError)
    manager = FileManager()
    locked_owners = set()

    # //// Neoffice — what toggle_entity_status refuses for a restore is refused here first, for all of them, before any
    # //// byte moves (maintenance#1820): a refusal half-way rolled back the rows of the ones already restored, whose
    # //// bytes stayed in the tree, and those could not be restored again.
    # A folder restored with its files goes first.
    docs = [frappe.get_doc("File", entity) for entity in entity_names]
    # a row deleted for good (Removed: from another tab, or through the API) is neither trashed nor restored
    if any(doc.status not in (STATUS_ACTIVE, STATUS_TRASHED) for doc in docs):
        frappe.throw(frappe._("This file has been deleted"), frappe.DoesNotExistError)
    # the storage of every owner is held before it is checked, so that nothing lands between the check and the restores
    # (an upload takes the same lock); in one order, so that two such requests cannot wait on each other
    for owner in sorted({doc.owner for doc in docs}):
        acquire_owner_storage_lock(owner)
        locked_owners.add(owner)
    restoring = {doc.name: doc for doc in docs if doc.status == STATUS_TRASHED}

    def depth(doc):
        level, folder = 0, doc.folder
        while folder in restoring and level < len(restoring):
            level, folder = level + 1, restoring[folder].folder
        return level

    incoming = {}
    for doc in restoring.values():
        parent = doc.folder
        if (
            parent
            and parent not in restoring
            and frappe.db.get_value("File", parent, "status") != STATUS_ACTIVE
        ):
            frappe.throw(frappe._("Restore its folder from the trash first"), frappe.ValidationError)
        if parent not in restoring:
            # a folder's size holds its files'
            incoming[doc.owner] = incoming.get(doc.owner, 0) + (doc.file_size or 0)
    # the storage of each owner, for all of theirs at once (toggle_entity_status checks one row at a time)
    for owner, size in incoming.items():
        validate_quota(owner, size)
    docs.sort(key=lambda doc: depth(doc) if doc.name in restoring else 0)

    for doc in docs:
        toggle_entity_status(doc, manager, locked_owners)


def toggle_entity_status(doc, manager: FileManager, locked_owners: set):
    """Trash an Active entity, or restore a Trashed one. Shared by
    remove_or_restore and WebDAV DELETE."""
    # row lock before the disk transfer — same discipline as File.move()
    frappe.db.get_value("File", doc.name, "name", for_update=True)
    if not user_has_permission(doc, "write"):
        raise frappe.PermissionError("You do not have permission to remove this file")
    # //// Neoffice — the Drive's check above decides who may trash a row. frappe's role rule on File judged the
    # //// save again and refused a row the user does not own wherever « All » writes only its own Files (osiris
    # //// since 2022): a shared folder's writer, a project's team (neoffice_activity/project_drive.py).
    doc.flags.ignore_permissions = True
    if doc.owner not in locked_owners:
        acquire_owner_storage_lock(doc.owner)
        locked_owners.add(doc.owner)
    # //// Neoffice — the place the row takes, when it changes (maintenance#1820, FileManager.get_trash_url): a row that
    # //// leaves the tree gives up its url there, which the next file of its name in its folder takes, and goes back
    # //// to a place in the tree when it is restored. Its folder's files follow it (repoint_descendants, below). Only in
    # //// the tree on the site's disk: flat storage keys every row by its id, and a site on S3 is flat.
    new_url = None
    in_tree = not manager.flat and not manager.s3_enabled and not doc._not_in_disk()
    if doc.status == STATUS_ACTIVE:
        flag = STATUS_TRASHED
        # //// Neoffice — the installed apps' word on a row about to go to the trash, BEFORE its bytes move (hook
        # //// `drive_before_trash`, called with the File; an app refuses by raising). A refusal raised later, from a hook
        # //// on the save, rolled back the row while its bytes were already in the trash, out of its reach. First user:
        # //// a construction app keeps a plan its takeoff measures on.
        for method in frappe.get_hooks("drive_before_trash"):
            frappe.get_attr(method)(doc)
        # //// Neoffice — read before the move: an adopted framework upload or an embed keeps its url, as upstream
        leaves_tree_url = in_tree and manager.holds_tree_url(doc)
        # //// Neoffice — bytes another row names stay where they are, a copy goes to the trash (maintenance#1828): frappe
        # //// gives one /private/files/<name> to two Files of one content (an attachment and its copy adopted by the
        # //// Drive), and moving them took the other one's bytes away.
        shared = (
            in_tree and not doc.is_folder and manager.named_by_another_row(doc.file_url, doc.name, exact=True)
        )
        # //// Neoffice — nor is anything taken to the trash for a row with no bytes on the disk (see the restore below)
        if not doc._not_in_disk():
            manager.move_to_trash(doc, copy=shared)
        if leaves_tree_url:
            new_url = manager.get_trash_url(doc)
    else:
        # //// Neoffice — only a trashed row is restored (maintenance#1820): a deleted one has no bytes in the trash
        if doc.status != STATUS_TRASHED:
            frappe.throw(frappe._("This file has been deleted"), frappe.DoesNotExistError)
        validate_quota(doc.owner, doc.file_size)
        # A trashed name is free — get_new_file_name only counts Active siblings —
        # so something may have taken it. Restoring onto it would overwrite the
        # newcomer's blob, or, for a folder, land inside it.
        available = get_new_file_name(doc.file_name, doc.folder, doc.file_type, doc.name)
        # //// Neoffice — `renamed` is kept: the place in the tree is given below, renamed or not (maintenance#1820)
        renamed = available != doc.file_name
        if renamed:
            doc.flags.drive_disk_rename = True
            doc.file_name = available
        # //// Neoffice — upstream gave a place in the tree only to a renamed row; a row that holds its place in the
        # //// trash (maintenance#1820) needs one too.
        if in_tree and (renamed or manager.holds_trash_url(doc)):
            new_url = str(manager.get_disk_path(doc)) + ("/" if doc.is_folder else "")
        # //// Neoffice — its folder first: a file restored into a folder still in the trash would get a place inside the
        # //// trashed folder's, which no save may name (File._refuse_drive_own_places).
        if in_tree and manager.in_trash(new_url or doc.file_url) and not manager.holds_trash_url(doc):
            frappe.throw(frappe._("Restore its folder from the trash first"), frappe.ValidationError)
        # //// Neoffice — never onto a place taken (maintenance#1820, #1821): bytes already there that no Active row names,
        # //// as a framework upload written at the url an adopted file kept while it was in the trash (upstream moved the
        # //// trashed bytes over it), or a place another row names with nothing there yet (one pointed at it in advance
        # //// would have read the bytes). The row takes a free place in its folder instead.
        # //// Neoffice — a restore tried again (maintenance#1823): when the bytes are no longer in the trash but at the
        # //// place the row goes back to, with nothing else naming it and the row's own content, an attempt whose
        # //// transaction was rolled back after the move put them there. They are taken as restored; upstream's move
        # //// looked for them in the trash and failed every time, until the purge.
        put_back = in_tree and _own_bytes_put_back(new_url or doc.file_url, doc, manager)
        # //// Neoffice — a row with no bytes on the disk (a link, a document kept in its own doctype) has nothing to
        # //// bring back from the trash (maintenance#1828): upstream moved « nothing » to its url, and the restore failed
        # //// with « This file doesn't exist on disk ». move_to_trash already leaves it alone.
        if not put_back and not doc._not_in_disk():
            if in_tree and _place_taken(new_url or doc.file_url, doc, manager):
                new_url = _free_place_in_folder(doc, manager)
            manager.restore(doc, new_url)
        # //// Neoffice — see _bring_back_what_the_trash_took (maintenance#1828)
        elif not put_back:
            _bring_back_what_the_trash_took(doc, manager)
        flag = STATUS_ACTIVE

    doc.status = flag
    doc.file_modified = frappe.utils.now_datetime()
    if doc.folder and doc.file_size:
        apply_file_size_delta(doc.folder, doc.file_size * (1 if flag == STATUS_ACTIVE else -1))

    # //// Neoffice — a folder's files follow its url (repoint_descendants). Upstream rewrote a renamed folder's url on
    # //// restore without its files': they kept pointing at the place the newcomer had taken, at its files' bytes.
    old_url = doc.file_url
    if new_url is not None and new_url != old_url:
        doc.file_url = new_url
        # //// Neoffice — the Drive gives the address (File.validate, maintenance#1828)
        doc.flags.drive_sets_url = True
    doc.save()
    # //// Neoffice — the Drive's trash reaches the document the row stands for (maintenance#1600), see
    # //// _mirror_trash_to_content_doc.
    _mirror_trash_to_content_doc(doc, flag)
    if new_url is not None and new_url != old_url and doc.is_folder:
        repoint_descendants(doc.name, old_url, new_url)


# //// Neoffice — added (maintenance#1600, toggle_entity_status): a content document that keeps a `trashed` flag of its own
# //// (Sheet) follows the Drive's trash. Sheets' own trash already reaches its Drive row (sync_content_file, on the flag's
# //// transition); the other direction did not exist, so a workbook put in the trash from the Drive stayed in the list of
# //// Sheets. The flag is written straight to the table: a save would fire sync_content_file, which has just been
# //// outrun by this very call. A document without the field (Writer, Slides) is untouched, and so is a row that holds
# //// no document. Nothing is done for the rows of a trashed folder (as before: only the rows asked for are toggled).
# //// To remove if upstream makes the Drive's trash reach the content documents itself.
def _mirror_trash_to_content_doc(doc, flag: str) -> None:
    if not (doc.content_doctype and doc.content_docname):
        return
    try:
        has_flag = frappe.get_meta(doc.content_doctype).has_field("trashed")
    except frappe.DoesNotExistError:  # the app that made the document is no longer installed
        return
    if not has_flag:
        return
    if flag == STATUS_TRASHED:
        values = {
            "trashed": 1,
            "trashed_on": frappe.utils.now_datetime(),
            "trashed_by": frappe.session.user,
        }
    else:
        values = {"trashed": 0, "trashed_on": None, "trashed_by": None}
    frappe.db.set_value(doc.content_doctype, doc.content_docname, values, update_modified=False)


# //// Neoffice — added (maintenance#1823, toggle_entity_status): whether `doc`'s bytes are at `url` rather than in its place
# //// in the trash: nothing left there, no other row naming `url`, and at `url` a directory for a folder, for a file its
# //// size and its SHA-256 (a row without one is not restored this way).
def _own_bytes_put_back(url: str, doc, manager: FileManager) -> bool:
    if (manager.site_folder / manager.get_trash_path(doc)).exists():
        return False
    path = manager.get_local_path(url)
    if not path.exists() or manager.named_by_another_row(url, doc.name):
        return False
    if doc.is_folder:
        return path.is_dir()
    if not path.is_file() or path.stat().st_size != (doc.file_size or 0):
        return False
    # without the row's SHA-256 (an MD5 of a framework upload, or none), bytes of the same size could be anyone's
    if not (len(doc.content_hash or "") == 64 and all(c in "0123456789abcdef" for c in doc.content_hash)):
        return False
    with path.open("rb") as stored:
        return hashlib.file_digest(stored, "sha256").hexdigest() == doc.content_hash


# //// Neoffice — added (maintenance#1828, toggle_entity_status, File.permanent_delete): before maintenance#1828 the trash took
# //// the bytes the url of a row without bytes of its own names (a library file's, for a reference to it) to the row's place
# //// in the trash. They go back to where the library file is now (its folder may have been renamed since), when nothing is
# //// there and its folder is, and the reference follows it; no folder is made for them. When the place holds bytes again
# //// (the file was uploaded anew), `discard` drops the old copy, at a deletion of the row.
def _bring_back_what_the_trash_took(doc, manager: FileManager, discard: bool = False) -> None:
    if manager.flat or manager.s3_enabled or not doc.file_url or doc.file_type == "Link":
        return
    trashed = manager.site_folder / manager.get_trash_path(doc)
    if not trashed.is_file():
        return
    url = doc.file_url
    if doc.content_doctype == ATTACHMENT_CONTENT_DOCTYPE and doc.content_docname:
        url = frappe.db.get_value("File", doc.content_docname, "file_url") or url
    place = manager.get_local_path(url)
    if place.exists() or place.is_symlink():
        if discard:
            frappe.db.after_commit.add(lambda: trashed.unlink(missing_ok=True))
        return
    if not place.parent.is_dir():
        return
    os.rename(trashed, place)
    if url != doc.file_url:
        doc.file_url = url
        doc.flags.drive_sets_url = True


# //// Neoffice — added (maintenance#1820, #1821, toggle_entity_status): whether the place `url` holds bytes or is named by
# //// a row other than `doc`.
def _place_taken(url: str, doc, manager: FileManager) -> bool:
    return manager.get_local_path(url).exists() or manager.named_by_another_row(url, doc.name)


# //// Neoffice — added (maintenance#1820, toggle_entity_status): a name of `doc`'s folder that no Active row holds and
# //// whose place is free (_place_taken): its own name, else `title (n).ext`, the first n that is.
def _free_place_in_folder(doc, manager: FileManager) -> str:
    title, extension = os.path.splitext(doc.file_name)
    for number in range(10_000):
        candidate = f"{title} ({number}){extension}" if number else doc.file_name
        if get_new_file_name(candidate, doc.folder, doc.file_type, doc.name) != candidate:
            continue
        doc.file_name = candidate
        url = str(manager.get_disk_path(doc)) + ("/" if doc.is_folder else "")
        if not _place_taken(url, doc, manager):
            doc.flags.drive_disk_rename = True
            return url
    frappe.throw(frappe._("No free name in this folder"), frappe.ValidationError)


@frappe.whitelist()
def delete_entities(entity_names: list[str] | None = None, clear_all: bool = False):
    if clear_all:
        entity_names = frappe.db.get_list(
            "File", {"status": STATUS_TRASHED, "owner": frappe.session.user}, pluck="name"
        )
    elif isinstance(entity_names, str):
        entity_names = json.loads(entity_names)
    elif not isinstance(entity_names, list) or not entity_names:
        frappe.throw(f"Expected non-empty list but got {type(entity_names)}", ValueError)

    for entity in entity_names:
        frappe.get_doc("File", entity).permanent_delete()


@frappe.whitelist()
def rename(entity_name: str, new_title: str):
    drive_file = frappe.get_doc("File", entity_name)
    return drive_file.rename(new_title)


# Will be replaced after new JS composables refactor
@frappe.whitelist()
def update_access(entity_name: str, method: str, **kwargs):
    drive_file = frappe.get_doc("File", entity_name)
    kwargs.pop("cmd")
    if not drive_file:
        frappe.throw("Entity does not exist", ValueError)
    if method == "share":
        return drive_file.share(**kwargs)
    elif method == "unshare":
        return drive_file.unshare(user=kwargs.get("user"))


@frappe.whitelist()
def remove_recents(entity_names: list[str] | None = None, clear_all: bool = False):
    """
    Clear recent DriveEntities for specified user

    :param entity_names: List of document-names
    :type entity_names: list[str]
    :raises ValueError: If decoded entity_names is not a list
    """
    entity_names = entity_names or []
    if clear_all:
        return frappe.db.delete("Drive Entity Log", {"user": frappe.session.user})
    elif not isinstance(entity_names, list):
        frappe.throw(f"Expected list but got {type(entity_names)}", ValueError)

    for entity in entity_names:
        existing_doc = frappe.db.exists(
            {
                "doctype": "Drive Entity Log",
                "entity_name": entity,
                "user": frappe.session.user,
            }
        )
        if existing_doc:
            frappe.delete_doc("Drive Entity Log", existing_doc)


@frappe.whitelist()
def does_entity_exist(name: str | None = None, folder: str | None = None):
    """Whether `folder` already holds a file called `name`.

    Answers about a folder the caller cannot open are an enumeration oracle:
    the reply is derived from names the caller is not entitled to see. Gate it
    on `upload` rather than `read` - this only ever serves the uploader naming
    a file it is about to write, so it should refuse anyone who could not write
    there, and `upload_file` resolves the same folder against the same level.
    """
    if not folder:
        folder = get_user_folder().name
    if not user_has_permission(folder, "upload"):
        frappe.throw("Ask the folder owner for upload access.", frappe.PermissionError)
    result = frappe.db.exists("File", {"folder": folder, "file_name": name})
    return result


@frappe.whitelist()
def get_new_title(title: str, parent_name: str, folder: bool = False):
    """Return `title`, suffixed to avoid a collision inside `parent_name`.

    Leaks strictly more than `does_entity_exist` - the suffix is a count of the
    matching siblings - so it takes the same `upload` gate, for the same reason.
    """
    if not user_has_permission(parent_name, "upload"):
        frappe.throw("Ask the folder owner for upload access.", frappe.PermissionError)
    return get_new_file_name(title, parent_name, folder)


@frappe.whitelist()
def move(entity_names: list[str], new_parent: str | None = None):
    """
    Move file or folder to the new parent folder

    :param new_parent: Document-name of the new parent folder. Defaults to the user directory
    :raises NotADirectoryError: If the new_parent is not a folder, or does not exist
    :raises FileExistsError: If a file or folder with the same name already exists in the specified parent folder
    :return: DriveEntity doc once file is moved
    """
    if isinstance(entity_names, str):
        entity_names = json.loads(entity_names)
    if not entity_names or not isinstance(entity_names, list):
        frappe.throw(f"Expected a non-empty list but got {type(entity_names)}", ValueError)

    for entity in entity_names:
        doc = frappe.get_doc("File", entity)
        res = doc.move(new_parent)

    return res


# `search` resolves access one row at a time, so the rows it scans are not the
# rows it can return. Walk the match set in windows and keep only what the
# caller may read, until the page is full or the scan budget is spent.
SEARCH_PAGE_LENGTH = 50
SEARCH_SCAN_WINDOW = 100
MAX_SEARCH_SCAN_WINDOWS = 10


def _add_presentation_thumbnails(rows):
    names = {
        row.get("content_docname")
        for row in rows
        if row.get("content_doctype") == "Presentation" and row.get("content_docname")
    }
    if not names:
        return rows
    thumbnails = {
        row.name: row.thumbnail
        for row in frappe.get_all(
            "Presentation",
            filters={"name": ["in", names]},
            fields=["name", "thumbnail"],
        )
    }
    for row in rows:
        if row.get("content_doctype") == "Presentation":
            row["thumbnail"] = thumbnails.get(row.get("content_docname"))
    return rows


SEARCH_QUERY = """
        SELECT  `tabFile`.name,
                `tabFile`.file_name,
                `tabFile`.file_type,
                `tabFile`.is_folder,
                `tabFile`.modified,
                `tabFile`.owner,
                `tabFile`.attached_to_doctype,
                `tabFile`.attached_to_name,
                `tabFile`.content_doctype,
                `tabFile`.content_docname,
                `tabUser`.name AS user_name,
                `tabUser`.user_image,
                `tabUser`.full_name
        FROM `tabFile`
        LEFT JOIN `tabUser` ON `tabFile`.`owner` = `tabUser`.`name`
        WHERE `tabFile`.`status` = %(status)s
            AND COALESCE(`tabFile`.`folder`, '') <> ''
            AND MATCH(`tabFile`.file_name) AGAINST (%(text)s IN BOOLEAN MODE)
        GROUP BY `tabFile`.`name`
        ORDER BY MATCH(`tabFile`.file_name) AGAINST (%(text)s IN BOOLEAN MODE) DESC,
                 `tabFile`.`name` ASC
        LIMIT %(limit)s OFFSET %(offset)s
        """


# //// Neoffice — upstream hands the typed words to a boolean-mode MATCH as they are: "@", "-", "(" and the
# //// other operators of that syntax made MariaDB refuse the query (an e-mail address typed in the search bar
# //// logged an error and found no file). They separate words in the index anyway (maintenance#3079).
BOOLEAN_MODE_OPERATORS = str.maketrans(dict.fromkeys('+-<>()~*"@', " "))


def _boolean_search_text(query: str) -> str:
    return " ".join(word + "*" for word in query.translate(BOOLEAN_MODE_OPERATORS).split())


@frappe.whitelist()
def search(query: str):  # permission-check: ok every row returned is filtered by user_has_permission(read)  # //// Neoffice
    """Search active files by name, returning only rows the caller may read.

    Access cannot be resolved in the query - `file_permission_criterion` does
    not model inheritance - so it is filtered per row in Python. Filtering a
    single fixed window that way makes the reply depend on how many *unreadable*
    rows happen to sort first: a caller shared on few files gets a short page,
    or an empty one, while matches they can read sit just past the window. Walk
    successive windows instead, stopping once the page is full.
    """
    text = _boolean_search_text(query)  # //// Neoffice
    if not text:
        return []
    try:
        rows = []
        seen = set()
        for window in range(MAX_SEARCH_SCAN_WINDOWS):
            batch = frappe.db.sql(
                SEARCH_QUERY,
                values={
                    "text": text,
                    "status": STATUS_ACTIVE,
                    "limit": SEARCH_SCAN_WINDOW,
                    "offset": window * SEARCH_SCAN_WINDOW,
                },
                as_dict=1,
            )
            for row in batch:
                # A window can overlap the one before it if rows are written
                # mid-scan; never pay for the same row - or return it - twice.
                if row.name in seen:
                    continue
                seen.add(row.name)
                # Pass the row, not its name: `user_has_permission` reloads the
                # whole document when given a string, and the access check only
                # reads fields this query already selects.
                if not user_has_permission(row, "read"):
                    continue
                rows.append(row)
                if len(rows) == SEARCH_PAGE_LENGTH:
                    return _add_presentation_thumbnails(rows)
            if len(batch) < SEARCH_SCAN_WINDOW:
                break
        return _add_presentation_thumbnails(rows)
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Frappe Drive Search Error")
        return {"error": str(e)}


@frappe.whitelist(allow_guest=True)
def translate_old_name(old_name: str):
    # The pre-team-restructure id mapping (Drive File's `old_name` field) was
    # dropped when Drive File merged into the framework File doctype, so ids
    # can only be passed through when they survived migration as File names.
    # Missing and inaccessible ids both return None so guests can't probe
    # which private files exist.
    if not frappe.db.exists("File", old_name):
        return None
    return old_name if user_has_permission(old_name, "read") else None


@frappe.whitelist(allow_guest=True)
def get_entity_type(entity_name: str):
    if not user_has_permission(entity_name, "read"):
        frappe.throw("You do not have permission to view this file.", frappe.PermissionError)

    entity = frappe.db.get_value(
        "File",
        {"status": STATUS_ACTIVE, "name": entity_name},
        ["name", "file_type"],
        as_dict=1,
    )
    if entity.file_type == "Folder":
        entity["type"] = "folder"
    else:
        entity["type"] = "file"
    return entity


@frappe.whitelist()
def get_root_folder():
    """The shared Drive tree and the caller's private folder."""
    return {"root": drive_root().name, "home": get_user_folder().name}


@frappe.whitelist(allow_guest=True)
def redirect_to_original(file_id: str):
    """
    Redirect Drive attachments to original files
    """
    file = frappe.get_cached_doc("File", file_id)
    if not user_has_permission(file_id, "read"):
        frappe.throw("You do not have permission to view this file.", frappe.PermissionError)
    if not file.content_doctype == ATTACHMENT_CONTENT_DOCTYPE:
        frappe.throw("This is not an attachment", ValueError)

    frappe.local.response["type"] = "redirect"
    frappe.local.response["location"] = "/drive/g/" + file.content_docname


@frappe.whitelist()
def track_visit(
    entity_name: str | None = None,
    doctype: str | None = None,
    docname: str | None = None,
):
    if not entity_name and doctype and docname:
        entity_name = frappe.db.get_value(
            "File", {"content_doctype": doctype, "content_docname": docname}, "name"
        )
    if not entity_name:
        frappe.throw("A Drive file or content document is required", ValueError)
    entity = frappe.get_doc("File", entity_name)
    mark_as_viewed(entity)
    frappe.db.set_value(
        "Drive Notification",
        {
            "to_user": frappe.session.user,
            "notif_doctype_name": entity_name,
            "read": False,
        },
        "read",
        True,
    )


def get_upload_path(file_name):
    root_folder = frappe.get_single("Drive Disk Settings").root_folder or ""
    uploads_path = Path(frappe.get_site_path("private/files"), root_folder, ".uploads")
    uploads_path.mkdir(exist_ok=True)
    uploads_path = uploads_path.resolve()
    upload_path = (uploads_path / file_name).resolve()
    if not upload_path.is_relative_to(uploads_path):
        frappe.throw("Invalid upload path.", frappe.ValidationError)
    return upload_path


@frappe.whitelist()
def resolve_legacy_route(old_id: str):
    """Where a pre-migration team link should land now.

    Teams became folders and their ids went with the doctype, so `/drive/t/<team>`
    can only be answered from the mapping the migration left behind. Returns None
    when there is nothing to point at, so the caller can 404 normally.
    """
    entity = frappe.db.get_value("Drive Legacy Route", old_id, "entity")
    if not entity:
        return None
    row = frappe.db.get_value("File", entity, ["name", "is_folder", "status"], as_dict=True)
    if not row or row.status != STATUS_ACTIVE:
        return None
    if not user_has_permission(entity, "read"):
        # don't confirm it exists to someone who cannot open it
        return None
    return {"name": row.name, "is_folder": bool(row.is_folder)}
