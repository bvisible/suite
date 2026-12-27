"""Which system keeps a sheet's edits: the shared content log ("old"), for a sheet that never moved, or Sheets' own sync
("new"), where every new sheet starts."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from typing import Literal

from suite.sheets.sync import rows


def system_of(node: str) -> Literal["old", "new"]:
    """Read which system `node` is on; "old" where the tables are missing."""
    return "new" if rows.find_doc(node) else "old"
