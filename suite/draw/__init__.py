"""Authenticated reads of a drawing's old scene, for one that has not converted yet."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

from typing import NotRequired, TypedDict

import frappe

from suite.content.conversions import ConversionStatus


class DrawingBody(TypedDict):
    name: str
    node: str
    content: str
    modified: str
    conversion: NotRequired[ConversionStatus]


class DrawingNotFound(frappe.ValidationError):
    http_status_code = 404


def get_drawing(node: str) -> DrawingBody:
    from suite.draw.documents import read

    return read(node)


def start_scene(node: str, scene: dict) -> None:
    """Make `scene` the start of the new drawing at `node`, for starter boards."""
    from suite.draw.content.seed import fill

    fill(node, scene)
