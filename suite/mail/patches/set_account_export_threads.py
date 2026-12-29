# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite.mail.patches.set_account_import_threads import set_defaults

FIELDS = ("account_export_read_threads",)


def execute() -> None:
    """Give an existing site the export read threads a new one gets from the field's default."""

    set_defaults(FIELDS)
