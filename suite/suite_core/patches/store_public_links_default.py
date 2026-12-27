# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite.suite_core.utils import store_public_links_default


def execute() -> None:
    """Existing sites keep their public links: Allow Public Links is stored as on unless already set."""
    store_public_links_default()
