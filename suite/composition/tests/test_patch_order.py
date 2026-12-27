# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from pathlib import Path

from frappe.tests import UnitTestCase

PATCHES = Path(__file__).resolve().parents[2] / "patches.txt"
# //// Neoffice — upstream's last word on the Suite roles gives them Desk access (make_suite_users_system_users); ours
# //// takes it away, and must come after the same patches. Theirs must not come back: a contract of the manifest.
SYSTEM_USER_PATCH = "suite.suite_core.patches.make_suite_users_system_users"
DESK_PATCH = "suite.suite_core.patches.remove_desk_access_from_suite_roles"
ROLE_PATCHES = (
    "suite.meet.patches.switch_meet_user_to_suite_user",
    "suite.mail.patches.create_suite_user_role",
    "suite.mail.patches.rename_mail_admin_to_suite_admin",
)


class TestPatchOrder(UnitTestCase):
    # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
    def test_the_suite_roles_lose_desk_access_after_they_are_given_out(self) -> None:
        lines = PATCHES.read_text().splitlines()

        for role_patch in ROLE_PATCHES:
            # //// Neoffice — a Suite role gives no desk access here (upstream: `desk_access: 1`, make_suite_users_system_users).
            self.assertGreater(lines.index(DESK_PATCH), lines.index(role_patch))
        self.assertNotIn(SYSTEM_USER_PATCH, lines)
