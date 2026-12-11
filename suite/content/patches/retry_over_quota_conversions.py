# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe

from suite.content import conversions
from suite.content.editors import editors
from suite.content.tables import table


def execute() -> None:
    """Clear the over_quota refusals a full Drive made, now only a full site refuses "Before collaboration"."""
    present = set(frappe.db.get_tables(cached=False))
    for app, spec in editors().items():
        if spec.conversion is not None and table(app, "conversion") in present:
            conversions.retry_over_quota(app)
