# //// Neoffice — added file (no upstream equivalent): cuts the link between a Writer, Sheets or Slides document and
# //// a legacy `File` row that sits outside Drive's tree. Build refuses such a document (`legacy File … has no
# //// document node`, `BuildHistoryError`) while its dry run says GO, so one trial document kept in a project
# //// folder stops the whole migrate. Without the link the document is an orphan, and Build adopts it with a new node
# //// in its owner's personal root: nothing is lost. Runs just before Build; remove it once every instance has
# //// passed Build.
from __future__ import annotations

import frappe

# The two folder rows Build treats as Drive's roots (`build.ports.DRIVE_ROOT_ROW` and `USERS_ROW`).
DRIVE_ROOT_ROWS = ("Drive", "Users")
DEPTH_CAP = 40


def execute() -> list[tuple[str, str, str]]:
    """Unlink every document whose legacy `File` row ends outside Drive's tree; return what was unlinked.

    A chain that ends cleanly at a top-level folder other than Drive's two roots (`Home`, a project folder) is
    outside; one that dangles, loops or is deeper than Build walks is left to Build's own report. A Removed row
    is left alone: Build purges that document on purpose. Idempotent: an unlinked row no longer matches.
    """
    if not frappe.db.has_column("File", "content_doctype"):
        return []

    removed = "AND IFNULL(`status`, '') != 'Removed'" if frappe.db.has_column("File", "status") else ""
    rows = frappe.db.sql(
        f"""SELECT `name`, `content_doctype`, `content_docname` FROM `tabFile`
        WHERE IFNULL(`content_doctype`, '') != '' AND IFNULL(`content_docname`, '') != '' {removed}""",
        as_dict=True,
    )
    unlinked = []
    for row in rows:
        if not _ends_outside(row.name):
            continue
        frappe.db.sql(
            "UPDATE `tabFile` SET `content_doctype` = NULL, `content_docname` = NULL WHERE `name` = %s",
            (row.name,),
        )
        unlinked.append((row.content_doctype, row.content_docname, row.name))
        print(
            f"suite.drive: {row.content_doctype} {row.content_docname} sits in File {row.name}, outside "
            "Drive's tree; the link is cut and Build adopts the document as an orphan"
        )
    return unlinked


def _ends_outside(name: str) -> bool:
    """True when the `folder` chain above `name` ends cleanly at a top-level row that is not a Drive root."""
    seen = {name}
    current = name
    for _ in range(DEPTH_CAP):
        parent = frappe.db.get_value("File", current, "folder")
        if not parent:
            return current not in DRIVE_ROOT_ROWS
        if parent in seen or not frappe.db.exists("File", parent):
            return False
        seen.add(parent)
        current = parent
    return False
