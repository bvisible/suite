# //// Neoffice — added file (no upstream equivalent): the twelve colours a calendar may wear, decided here for every
# //// screen (asked on 24.12.2026).
# ////
# //// Why: upstream offers seven colours, two of which are hard to tell apart and two of which read as « late », gives
# //// a calendar without a colour one by its rank in the list, and draws the same hex in light and in dark. Neodesk had
# //// a table of its own. The same calendar was therefore green here, orange there, and seven lists out of seventeen
# //// wore the same orange. Now each row of the list says its colour by name and its two shades (`painted`), and the
# //// screens draw what the row says: the page of Suite through its own copy of this table (utils/palette.ts, held to
# //// this one by a test), Neodesk through the shades.
# ////
# //// Red and bright orange are not here on purpose: they say that something is late.
# //// The hexes were measured (OKLab, light and dark): the two closest are 11 apart, against 3 before. The design
# //// system keeps the same table (readme §6.30).
# //// Remove this file the day upstream lets the server name a calendar's colour.
from __future__ import annotations

import re
from typing import NamedTuple


class Shade(NamedTuple):
    name: str
    light: str
    dark: str


# In the order a new calendar takes them: the ones the dates of Neoffice wear the least come first.
COLORS = (
    Shade("blue", "#2F7DE1", "#3C94F4"),
    Shade("violet", "#5B3FD0", "#8767F1"),
    Shade("green", "#0AA145", "#0AB45E"),
    Shade("pink", "#D45BB0", "#F2A2DE"),
    Shade("burgundy", "#7A184D", "#E95C9E"),
    Shade("brown", "#74421C", "#B08A62"),
    Shade("teal", "#1F7F86", "#1DA6A8"),
    Shade("ochre", "#B8790B", "#E9AB1F"),
    Shade("plum", "#8C569E", "#B585D0"),
    Shade("olive", "#647B1E", "#98CA5A"),
    Shade("slate", "#33526E", "#8AB2DD"),
    Shade("taupe", "#8A8072", "#CEBEAD"),
)
BY_NAME = {shade.name: shade for shade in COLORS}

# What was offered before, read as its nearest neighbour: nobody has to choose again, and nothing stored is rewritten.
# `#d68a59` is the clay every calendar kept in Neoffice was born with: a colour nobody chose, and the brand's own.
FORMER = {
    "#30a66d": "green",
    "#0289f7": "blue",
    "#6846e3": "violet",
    "#db7706": "ochre",
    "#e34aa6": "pink",
    "#3bbde5": "teal",
    "#e86c13": "brown",
    "#d68a59": "blue",
    "amber": "ochre",
    "yellow": "ochre",
    "cyan": "teal",
    "orange": "brown",
    "purple": "violet",
    "red": "burgundy",
    "gray": "taupe",
    "grey": "taupe",
}

_BY_HEX = {shade.light.lower(): shade.name for shade in COLORS}
# Apple writes a colour with its opacity (#RRGGBBAA): the first six digits are the colour.
_HEX = re.compile(r"^#([0-9a-f]{6})(?:[0-9a-f]{2})?$")


def name_of(color: str | None) -> str | None:
    """The colour of the palette a stored colour is, or is read as. None for one of somebody's own, and for none."""

    value = str(color or "").strip().lower()
    if value in BY_NAME:
        return value
    if value in FORMER:
        return FORMER[value]
    if found := _HEX.match(value):
        value = f"#{found.group(1)}"
    return _BY_HEX.get(value) or FORMER.get(value)


def own_hex(color: str | None) -> str | None:
    """A colour set by another application, as `#rrggbb`. Anything that is not a colour is none: it goes into styles."""

    found = _HEX.match(str(color or "").strip().lower())
    return f"#{found.group(1)}" if found else None


def next_color(worn: list[str | None], passed_over: list[str | None] = ()) -> str:
    """The colour a new calendar takes: the first that no calendar wears, avoiding those of the dates of Neoffice
    (`passed_over`) while another is left. Past twelve calendars, the one worn the least."""

    names = [name for name in map(name_of, worn) if name]
    for taken in ({*names, *map(name_of, passed_over)}, set(names)):
        for shade in COLORS:
            if shade.name not in taken:
                return shade.name
    return min(BY_NAME, key=names.count)


def _said(row: dict) -> str | None:
    return row.get("palette") or row.get("color")


def _shown(rows: list[dict]) -> tuple[list[str | None], list[str | None]]:
    """The colours a list shows: those of its calendars, then those of its lists of dates. A list of dates that has none
    (`empty`) is not drawn, and keeps no colour busy."""

    dates = [_said(row) for row in rows if row.get("virtual") and not row.get("empty")]
    return [_said(row) for row in rows if not row.get("virtual")], dates


def free_color(rows: list[dict]) -> str:
    """What a calendar made or followed now is given, and keeps: a colour nothing beside it wears, the dates of Neoffice
    included (24.12.2026: a Google calendar came out violet beside the violet « Events »). `rows` is the whole list."""

    return BY_NAME[next_color(*_shown(rows))].light


def painted(rows: list[dict]) -> list[dict]:
    """The rows of the list of calendars, each saying the colour it wears: `palette`, its name (empty for a colour set
    by another application), and `color_light` / `color_dark`, what to draw.

    A calendar nobody gave a colour takes the first one free in the list, own calendars first, so the same list gives
    the same colours whoever draws it."""

    worn, dates = _shown(rows)
    for row in rows:
        name, custom = name_of(_said(row)), own_hex(row.get("color"))
        if not name and not custom:
            name = next_color(worn, dates)
            worn.append(name)
        shade = BY_NAME.get(name) or Shade("", custom, custom)
        row.update(palette=shade.name, color_light=shade.light, color_dark=shade.dark)
    return rows
