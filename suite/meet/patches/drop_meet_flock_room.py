# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def execute() -> None:
    """Every room of a connected site runs on Flock, so Meet Settings no longer lists rooms."""
    frappe.delete_doc_if_exists("DocType", "Meet Flock Room")
    frappe.db.sql_ddl("DROP TABLE IF EXISTS `tabMeet Flock Room`")
