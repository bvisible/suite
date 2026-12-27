# Copyright (c) 2025, Frappe and contributors
# For license information, please see license.txt

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from frappe.model.document import Document

from suite.meet import flock


class MeetSettings(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        allow_guest: DF.Check
        # //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
        codec_strategy: DF.Literal["svc", "simulcast"]
        enable_recording: DF.Check
        flock_connection_source: DF.Data | None
        flock_project: DF.Data | None
        flock_secret: DF.Password | None
        flock_url: DF.Data | None
        flock_webhook_secret: DF.Password | None
    # end: auto-generated types

    def validate(self) -> None:
        flock.keep_connection(self)
