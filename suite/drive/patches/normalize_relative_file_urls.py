# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

# //// Neoffice — added file (no upstream equivalent): puts back the leading slash on the `file_url` of the files the
# //// Drive code of this fleet kept on local disk (`private/files/…`, `public/files/…`). Build follows only the two
# //// shapes the framework writes (`/private/files/…`, `/files/…`): a row without the slash would become a node with
# //// no bytes, the bytes staying on disk with nothing pointing at them. Runs just before Build; remove it when no
# //// instance can still hold such a row (every instance has run it once).
import frappe

RELATIVE_PREFIXES = ("private/files/", "public/files/")
ADD_SLASH = "UPDATE `tabFile` SET `file_url` = CONCAT('/', `file_url`) WHERE `file_url` LIKE %s"


def execute() -> None:
    """Prefix `file_url` with `/` where it starts with a files folder name and nothing before it.

    Idempotent: a row that already starts with `/` does not match, so a second run changes nothing. Only the
    pointer changes; the bytes, the `modified` stamp and every other column stay as they are.
    """
    for prefix in RELATIVE_PREFIXES:
        frappe.db.sql(ADD_SLASH, (f"{prefix}%",))
