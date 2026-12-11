"""What other Suite modules may ask of Slides."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from frappe import _


def create_deck(parent: str, title: str, slides: list[list[dict]]) -> str:
    """Create a deck in the Drive folder `parent` with `slides`, and return its node.

    Each slide is its list of elements, as the editor stores them. The session
    user must be able to add to `parent`. The deck starts from `slides` in
    this transaction, so they must be starter text elements
    (`suite.slides.content.starter`).
    """
    from suite import content, drive
    from suite.content import checkpoints
    from suite.slides.content import APP, SCHEMA, starter
    from suite.slides.drive import DOCTYPE, docname_for_node

    node = drive.create_document(parent, title, content_doctype=DOCTYPE)
    docname = docname_for_node(node)
    if not docname:
        raise drive.DriveNotFound(_("That presentation was not found"))

    found = content.find(APP, node)
    if found is None:
        raise RuntimeError(f"Slides collaboration must be on to start {node!r}")

    checkpoints.replace_start(APP, found.id, starter.deck_state(slides), SCHEMA.version)
    return node
