# //// Neoffice — added file (no upstream equivalent): `local_attribute` of `suite/drive/http/tests` for the tests of the other
# //// products. `test_architecture` refuses that import from outside Drive. Drop it the day upstream offers one in `utils.py`.
"""Set one name on `frappe.local` for the length of a test, and give it back after."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import frappe

from suite.tests.utils import ABSENT, restore_local


@contextmanager
def local_attribute(name: str, value: object) -> Iterator[object]:
    """`patch.object(frappe.local, …, create=True)` deletes the name on exit instead of giving it back."""
    previous = getattr(frappe.local, name, ABSENT)
    setattr(frappe.local, name, value)
    try:
        yield value
    finally:
        restore_local(name, previous)
