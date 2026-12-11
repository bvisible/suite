"""Database operations shared by Suite apps."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def affected_rows() -> int:
    """Return the affected row count immediately after a write on this connection."""
    [[count]] = frappe.db.multisql({"mariadb": "SELECT ROW_COUNT()", "sqlite": "SELECT changes()"})
    return int(count)
