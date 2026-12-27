# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from frappe.model.document import Document


class SheetFastCopy(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        apply_version: DF.Int
        blob: DF.Link
        doc_id: DF.Data
        rev: DF.Int
    # end: auto-generated types

    pass
