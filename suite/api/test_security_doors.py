# //// Neoffice — added file (no upstream equivalent).
"""Suite's own sign-in stays closed on a site that signs people in on Frappe's page."""

from __future__ import annotations

import frappe
from frappe.tests import UnitTestCase

from suite import hooks
from suite.api import routes, security

CREDENTIAL = {"id": "key"}


class TestSuitesOwnSignInIsClosed(UnitTestCase):
    def test_no_door_that_only_suites_sign_in_page_can_finish_opens(self) -> None:
        doors = {
            "password": lambda: security.security_login_password("someone@example.com", "a password"),
            "email link": lambda: security.security_login_email_link("someone@example.com"),
            "code": lambda: security.security_login_verify_code("challenge", "000000", "totp"),
            "passkey": lambda: security.security_login_webauthn_begin(),
            "passkey answer": lambda: security.security_login_webauthn_finish("challenge", CREDENTIAL),
            "new passkey": lambda: security.security_webauthn_register_begin(),
            "authenticator app": lambda: security.security_totp_begin(),
            "compulsory second factor": lambda: security.security_admin_policy_patch("Everyone", 0),
        }
        for name, knock in doors.items():
            with self.subTest(door=name), self.assertRaises(frappe.PermissionError):
                knock()

    def test_the_address_of_the_sign_in_page_is_left_to_the_site(self) -> None:
        self.assertNotIn("/login", [rule["from_route"] for rule in hooks.website_route_rules])

    def test_the_doors_are_the_ones_the_api_serves(self) -> None:
        """A route that upstream adds beside them must be looked at, not discovered open."""
        served = {route.handler for route in security.ROUTES}

        self.assertEqual(
            served,
            {
                "security_login_config_get",
                "security_login_password",
                "security_login_email_link",
                "security_login_verify_code",
                "security_login_webauthn_begin",
                "security_login_webauthn_finish",
                "security_status_get",
                "security_reauth_webauthn_begin",
                "security_reauth_verify",
                "security_webauthn_register_begin",
                "security_webauthn_register_finish",
                "security_credential_rename",
                "security_factor_remove",
                "security_totp_begin",
                "security_totp_confirm",
                "security_recovery_codes_regenerate",
                "security_admin_policy_get",
                "security_admin_policy_patch",
                "security_admin_user_reset",
            },
        )
        self.assertTrue(all(hasattr(routes, handler) for handler in served))
