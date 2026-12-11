"""Refresh provider accounting without placing network requests in Drive write transactions."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite import mail
from suite.suite_core.utils import is_suite_cloud_configured


def refresh_storage() -> None:
    if not is_suite_cloud_configured():
        return
    mail.provider_health(refresh=True)
    mail.refresh_storage()
