"""Move the pictures drawings still embed after `store_pictures_in_drive` first ran.

That run skipped drawings in the trash and left those whose move failed with their data URLs, and some of
them are too large to convert. This runs the same move again on every drawing with no log and an Active
node. A drawing already moved has no data URL left and is not written, so a rerun changes nothing. A
drawing still in the trash moves when it is restored and opened (`suite.draw.pictures.queue_move`).
"""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from suite.draw.patches import store_pictures_in_drive


def execute() -> None:
    store_pictures_in_drive.execute()
