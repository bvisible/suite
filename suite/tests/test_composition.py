import importlib
import unittest

from suite import hooks


class TestSuiteComposition(unittest.TestCase):
    def test_lifecycle_hooks_are_owned_by_composition(self):
        self.assertEqual(hooks.before_install, "suite.composition.lifecycle.before_install")
        # //// Neoffice — the fork's own steps ride after composition's in `hooks.py` (suite_core/neoffice.py, the Craft
        # //// editors' install): composition's step stays first and alone in its name, and the list is exact, so a step
        # //// added there without a line here still fails this test.
        self.assertEqual(
            hooks.after_install,
            ["suite.composition.lifecycle.after_install", "suite.suite_core.neoffice.run"],
        )
        self.assertEqual(
            hooks.after_migrate,
            [
                "suite.composition.lifecycle.after_migrate",
                "suite.drive.wopi.craft_install.after_migrate",
                "suite.suite_core.neoffice.run",
            ],
        )
        self.assertEqual(hooks.after_app_install, "suite.composition.lifecycle.after_app_install")

    def test_user_hooks_dispatch_lifecycle_and_invalidate_mail_directory(self):
        # //// Neoffice — the fork provisions the mailbox on user creation (`provision_mail_account`, hooks.py).
        self.assertEqual(
            hooks.doc_events["User"]["after_insert"],
            ["suite.composition.users.after_insert", "suite.mail.events.provision_mail_account"],
        )
        self.assertEqual(
            hooks.doc_events["User"]["on_trash"],
            ["suite.composition.users.on_trash", "suite.mail.email_suggestions.clear_directory_addresses"],
        )

    def test_the_suite_core_lifecycle_shim_is_gone(self):
        """Lifecycle orchestration lives in composition, with no compatibility shim.

        `suite_core` is product-neutral platform code (ARCHITECTURE.md rule
        1.2). Nothing imports `suite.suite_core.boot` any more, so the module
        is removed rather than kept as a re-export.
        """
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module("suite.suite_core.boot")
