"""Record sensitive workflow outcomes without request payloads, credentials, or exception text."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import logging

import frappe


def record(action: str, target: str | None, outcome: str) -> None:
    try:
        logger = frappe.logger("suite_admin", allow_site=True)
        logger.setLevel(logging.INFO)
        logger.info(
            {
                "actor": frappe.session.user,
                "action": action,
                "target": target,
                "outcome": outcome,
            }
        )
    except Exception:
        pass
