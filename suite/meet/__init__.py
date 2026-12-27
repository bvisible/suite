# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

"""What other Suite modules may ask of Meet."""


def create_room(title: str) -> str:
    """Make an open Meet room owned by the session user and return its name."""
    from suite.meet.api.meeting import create

    return create(title=title)


def room_url(room: str) -> str:
    """The room's public link."""
    from suite.meet.links import meeting_url

    return meeting_url(room)
