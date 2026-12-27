# //// Neoffice — added file (no upstream equivalent): a server can hold this code before the packages it brings (another session
# //// pulls the app, a deployment stops half way). Then nobody may lose the sign-in, and no DocType its controller: `bench
# //// migrate` deletes a DocType whose controller does not load. Goes when the packages come with the bench (Frappe 16).
from __future__ import annotations

import importlib.util
import sys
import tempfile
from enum import Enum
from types import ModuleType
from unittest.mock import patch

from frappe.tests.utils import FrappeTestCase


class Kept(Enum):
    THING = "thing"


def loaded_without(module: str, *absent: str) -> ModuleType:
    """The module read anew on a bench where `absent` are not installed; the one in use is left alone."""
    spec = importlib.util.find_spec(module)
    fresh = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, dict.fromkeys(absent)):
        spec.loader.exec_module(fresh)
    return fresh


class TestCodeBeforeItsPackages(FrappeTestCase):
    def test_the_sign_in_hooks_load_without_webauthn(self):
        module = loaded_without("suite.suite_core.security.webauthn", "webauthn")
        self.assertIsNone(module.webauthn)

    def test_the_store_keeps_a_large_value_without_zstd(self):
        module = loaded_without("suite.store.data_store", "compression", "backports", "backports.zstd")
        self.assertIsNone(module.zstd)
        large = "a long letter " * 4000
        with tempfile.TemporaryDirectory() as folder:
            store = module.DataStore(base_path=folder, namespace=("test", "no-zstd"))
            store.set_many(Kept.THING, {"letter": large})
            self.assertEqual(store.get(Kept.THING, "letter"), large)
