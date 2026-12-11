# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from suite.drive._core.previews import MAX_PREVIEW_SIZE, MIN_PREVIEW_SIZE, is_plausible_preview_size
from suite.drive._core.quota import site_quota_bytes
from suite.drive.webdav import ALLOWED_METHODS, parse_webdav_methods


class DriveDiskSettings(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        default_personal_quota: DF.Int
        preview_size: DF.Int
        shared_quota: DF.Int
        webdav_allowed_methods: DF.SmallText | None
        webdav_enabled: DF.Check
    # end: auto-generated types

    def validate(self):
        self._validate_preview_size()
        self._validate_drive_quotas()
        self._validate_webdav_methods()
        # //// Neoffice — the S3 endpoint is a public storage service (neoffice-maintenance#2296), see below
        self._validate_endpoint_url()
        # //// Neoffice — the Drive folder and the thumbnails' prefix are names inside the files folder (GHSA-73gm), below
        self._validate_storage_prefixes()

    # //// Neoffice — added (GHSA-73gm-29h2-x4jf of frappe/drive): the Drive folder and the thumbnails' prefix are joined
    # //// to the site's private files for every upload, chunk and thumbnail. Suite Admin (a role of the client's admin)
    # //// set them freely: « ../../x » or an absolute path put the chunks of an upload outside the files folders. Each
    # //// is a relative path of plain names, for everyone.
    def _validate_storage_prefixes(self):
        for field in ("root_folder", "thumbnail_prefix"):
            value = (self.get(field) or "").strip()
            if not value:
                continue
            parts = value.rstrip("/").split("/")
            if value.startswith("/") or "\\" in value or any(part in ("", ".", "..") for part in parts):
                frappe.throw(
                    frappe._("{0} must be a folder name inside the Drive, without « .. »").format(
                        frappe._(self.meta.get_label(field))
                    ),
                    frappe.ValidationError,
                )

    # //// Neoffice — added (neoffice-maintenance#2296): Suite Admin, a role of the client's own admin, set the endpoint
    # //// the Drive's S3 client calls with no check, and the server then sent signed requests to an address of its
    # //// choosing (a metadata service, a loopback port, a host of our network) and gave back what they answered. An
    # //// endpoint set by anyone but Administrator is an http(s) URL whose host resolves to public addresses only.
    def _validate_endpoint_url(self):
        if not self.endpoint_url or frappe.session.user == "Administrator":
            return
        if not self.is_new():
            before = self.get_doc_before_save()
            if before is not None and before.endpoint_url == self.endpoint_url:
                return
        import ipaddress
        import socket
        from urllib.parse import urlsplit

        refused = frappe._("The storage endpoint must be a public http(s) address")
        try:
            parts = urlsplit(self.endpoint_url.strip())
            port = parts.port
        except ValueError:
            frappe.throw(refused, frappe.ValidationError)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            frappe.throw(refused, frappe.ValidationError)
        try:
            infos = socket.getaddrinfo(parts.hostname, port or (443 if parts.scheme == "https" else 80))
        except (socket.gaierror, UnicodeError):
            frappe.throw(refused, frappe.ValidationError)
        for info in infos:
            address = ipaddress.ip_address(info[4][0].split("%", 1)[0])
            if not address.is_global:
                frappe.throw(refused, frappe.ValidationError)

    def _validate_preview_size(self):
        if not is_plausible_preview_size(cint(self.preview_size)):
            frappe.throw(
                _("Preview size must be between {0} and {1} pixels").format(
                    MIN_PREVIEW_SIZE, MAX_PREVIEW_SIZE
                ),
                frappe.ValidationError,
            )

    def _validate_drive_quotas(self):
        self.set(
            "default_personal_quota",
            site_quota_bytes(self.get("default_personal_quota"), _("Default personal quota")),
        )
        self.set("shared_quota", site_quota_bytes(self.get("shared_quota"), _("Shared quota")))

    def _validate_webdav_methods(self):
        methods, unknown = parse_webdav_methods(self.webdav_allowed_methods)
        if unknown:
            frappe.throw(
                "Unsupported WebDAV method(s): {}. Valid methods are: {}".format(
                    ", ".join(unknown), ", ".join(ALLOWED_METHODS)
                ),
                frappe.ValidationError,
            )
        self.webdav_allowed_methods = (
            ", ".join(methods) if self.webdav_allowed_methods and self.webdav_allowed_methods.strip() else ""
        )
