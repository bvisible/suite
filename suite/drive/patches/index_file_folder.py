# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def execute():
    """Every Drive listing and tree walk filters on `File.folder`, which core leaves
    unindexed."""
    if frappe.db.sql("show index from `tabFile` where Column_name = %s", "folder"):
        return
    frappe.db.sql_ddl("ALTER TABLE `tabFile` ADD INDEX `folder` (`folder`)")
