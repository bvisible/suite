"""What other Suite modules may ask of Writer."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations


def create_document(parent: str, title: str, html: str) -> str:
    """Create a Writer document in the Drive folder `parent`, start it from `html`, and return its node.

    `html` holds only what the editor declares (`suite.writer.content.seed`).
    The session user must be able to add to `parent`. Writer collaboration must
    be on; without it this raises RuntimeError.
    """
    from suite import drive
    from suite.writer.content.seed import fill

    node = drive.create_document(parent, title, content_doctype="Writer Document")
    fill(node, html)
    return node
