# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite.sheets.sync.tables import ensure_tables


def execute() -> None:
    """Add the agent columns to the saved changes of a site that has Sheets' new sync."""
    ensure_tables()
