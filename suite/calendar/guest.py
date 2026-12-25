# //// Neoffice — added file (no upstream equivalent): the calendar account of a colleague, as somebody it is shared with
# //// may see and change it (24.12.2026).
# ////
# //// A calendar kept in Neoffice is read and written through one connection (local.py). For its owner that connection
# //// holds the whole account. For somebody invited it is this one: the calendars they are given and what is written in
# //// them, changed only where they may modify; the owner's other calendars do not exist for them, and neither do the
# //// names of the others who are invited. What the owner marked private is busy time and nothing more, whatever the
# //// level, in the list, in a search and in a series; what is secret is not there, nor what was begun and never saved.
from __future__ import annotations

from frappe import _

from suite.calendar import shares
from suite.calendar.local import RIGHTS, LocalJMAPConnection, _loads

# What stays of a private event for the others: that the time is taken, and when.
TIMES = ("start", "duration", "timeZone", "showWithoutTime", "status", "freeBusyStatus")
KEPT = (
    "@type",
    "id",
    "uid",
    "calendarIds",
    "privacy",
    "isDraft",
    "sequence",
    "created",
    "updated",
    "recurrenceRule",
    *TIMES,
)


def _privacy(value) -> str:
    """public, private or secret: an unknown word is private (RFC 8984 §4.4.3)."""

    value = str(value or "public").lower()
    return value if value in ("public", "secret") else "private"


def _forbidden(why: str) -> dict:
    return {"type": "forbidden", "description": why}


class GuestConnection(LocalJMAPConnection):
    """The records of somebody else's account that `guest` is given."""

    def __init__(self, account: str, user: str, guest: str) -> None:
        super().__init__(account, user)
        self.reader = guest
        self.levels = shares.levels_for(guest, account)

    # the calendars

    def calendar_rows(self, locking: bool = False) -> list:
        return [row for row in super().calendar_rows(locking) if row.name in self.levels]

    def calendars(self) -> list[dict]:
        none = dict.fromkeys(RIGHTS, False)
        return [
            {
                **_loads(row.data),
                "id": row.name,
                # The switch, the default and the reminders are the owner's: the guest's own switch is shown.py.
                "isDefault": False,
                "isVisible": True,
                "isSubscribed": True,
                "defaultAlertsWithTime": None,
                "defaultAlertsWithoutTime": None,
                "shareWith": None,
                "myRights": {**none, **shares.RIGHTS[self.levels[row.name]]},
            }
            for row in self.calendar_rows()
        ]

    def calendars_refused(self) -> dict:
        return _forbidden(_("Only the owner of this calendar can change it, share it or delete it."))

    # the events

    def seen(self, row) -> dict | None:
        event = super().seen(row)
        if not event:
            return None
        calendars = self._given(event)
        privacy = _privacy(event.get("privacy"))
        if not calendars or privacy == "secret":
            return None
        event["calendarIds"] = calendars
        overrides = {
            date: self._override(event, patch or {}, privacy)
            for date, patch in (event.get("recurrenceOverrides") or {}).items()
        }
        if privacy == "private":
            event = {**{key: event[key] for key in KEPT if key in event}, "title": _("Busy")}
        if overrides:
            event["recurrenceOverrides"] = overrides
        return event

    def _given(self, part: dict) -> dict[str, bool]:
        return {id: True for id, on in (part.get("calendarIds") or {}).items() if on and id in self.levels}

    def _override(self, event: dict, patch: dict, series: str) -> dict:
        """One date of a series changed alone, by the stricter of its own privacy and the series'."""

        own = _privacy(patch.get("privacy"))
        moved_away = "calendarIds" in patch and not self._given(patch)
        if patch.get("excluded") or own == "secret" or moved_away:
            return {"excluded": True}
        if "private" not in (own, series):
            return {**patch, "calendarIds": self._given(patch)} if "calendarIds" in patch else patch
        times = {key: patch[key] for key in TIMES if key in patch}
        if series == "private":
            return times
        hidden = {key: None for key in (*event, *patch) if key not in KEPT}
        return {**hidden, **times, "title": _("Busy"), "privacy": "private"}

    def stored(self, id: str) -> dict | None:
        row = self.event_row(id)
        return super().seen(row) if row and self.seen(row) else None

    def event_refused(self, event: dict) -> dict | None:
        parts = [event, *[patch or {} for patch in (event.get("recurrenceOverrides") or {}).values()]]
        named = [part.get("calendarIds") or {} for part in parts if part is event or "calendarIds" in part]
        for calendars in named:
            ids = [id for id, on in calendars.items() if on]
            if ids and not any(id in self.levels for id in ids):
                return _forbidden(_("This calendar is no longer shared with you."))
            if not ids or any(self.levels.get(id) != shares.WRITE for id in ids):
                return _forbidden(_("You can read this calendar, not change it."))
        if any(_privacy(part.get("privacy")) != "public" for part in parts):
            return _forbidden(
                _("Only the owner of a calendar can change a private event, or make an event private.")
            )
        return None

    def event_gone(self) -> dict:
        """One sentence whether it was deleted, moved to a calendar kept back, made secret or taken back with its calendar:
        which of these it was is the owner's."""

        return {"type": "notFound", "description": _("This event is no longer shared with you.")}
