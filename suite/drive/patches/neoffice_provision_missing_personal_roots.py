# //// Neoffice — added file (no upstream equivalent): a patch, the accounts that predate Suite Drive get a folder.
# //// Upstream creates a personal folder when a user is created, and the migration gives one to whom owned a file;
# //// /drive answers nothing to an account without one, so it shows grey bars for ever (work instance, 16.12.2026:
# //// 8 desk and 89 portal accounts).
from __future__ import annotations

import frappe

from suite.drive._core.roots import provision_personal_root

WITHOUT_FOLDER_SQL = """
SELECT u.name
FROM `tabUser` u
LEFT JOIN `tabDrive Root` r ON r.user = u.name AND r.kind = 'Personal' AND r.state = 'Active'
WHERE u.enabled = 1 AND u.name NOT IN ('Guest', 'Administrator') AND r.node IS NULL
ORDER BY u.name
"""


def execute() -> None:
    for (user,) in frappe.db.sql(WITHOUT_FOLDER_SQL):
        try:
            provision_personal_root(user)
        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            # The database has rolled the transaction back: the migration has to fail, not carry on.
            raise
        except Exception:
            # One account that cannot have its folder must not stop the migration of the whole instance.
            # `create_root` has already rolled its own writes back to its savepoint.
            frappe.log_error(
                "Drive folder not created for an older account", f"{user}\n{frappe.get_traceback()}"
            )
