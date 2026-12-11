# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite.suite_core.file_size import set_default_max_file_size


def execute() -> None:
    """Existing sites get the 1 GB limit a new install sets, unless they chose their own."""
    set_default_max_file_size()
