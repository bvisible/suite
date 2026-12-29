# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import shutil

import frappe

EXCHANGES = {
    "Mail Exchange": "mail-exchange",
    "Contacts Exchange": "contacts-exchange",
    "Calendar Exchange": "calendar-exchange",
}


def execute() -> None:
    """End what the removed exchange imports left behind: cancel the ones still queued or running,
    whose job no longer exists, delete the uploads attached to every import, and remove their
    working directories."""

    for doctype, directory in EXCHANGES.items():
        # //// Neoffice — a site last updated before 31.08.2026 never had « Contacts Exchange » nor « Calendar Exchange »,
        # //// and upstream's update of a table that is not there stops its migrate. Drop it once every instance has
        # //// played this patch.
        if not frappe.db.table_exists(doctype):
            continue
        imports = {"operation": "Import"}
        running = {**imports, "status": ["in", ("Queued", "In Progress")]}
        frappe.db.set_value(doctype, running, "status", "Cancelled", update_modified=False)
        names = frappe.get_all(doctype, imports, pluck="name")
        attached = {"attached_to_doctype": doctype, "attached_to_name": ["in", names]}
        for file in frappe.get_all("File", attached, pluck="name") if names else []:
            # //// Neoffice — the upload is let go of its import first, as `replace_exchange_exports` does for a download:
            # //// deleting a File opens the document it hangs on to note it there, that document's code is gone, and the
            # //// migrate of any site that kept one import stopped here. Drop when upstream does it.
            frappe.db.set_value("File", file, {"attached_to_doctype": None, "attached_to_name": None})
            frappe.delete_doc("File", file, ignore_permissions=True, force=True)
        shutil.rmtree(frappe.get_site_path(directory, "import"), ignore_errors=True)
