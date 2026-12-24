# //// Neoffice — added file (no upstream equivalent): the colours of the calendars, decided by the server for the page
# //// of Suite and for Neodesk (suite/calendar/palette.py, asked on 24.12.2026).
from __future__ import annotations

import re
from pathlib import Path

import frappe
from frappe.tests import UnitTestCase

from suite.calendar.palette import (
    BY_NAME,
    COLORS,
    FORMER,
    free_color,
    name_of,
    next_color,
    own_hex,
    painted,
)

PAGE_TABLE = Path(frappe.get_app_path("suite")).parent / "frontend/src/apps/calendar/utils/palette.ts"


def _row(name: str, color: str | None = None, **more) -> dict:
    return {"name": f"account|{name}", "id": name, "color": color, **more}


class TestPalette(UnitTestCase):
    def test_a_colour_offered_before_is_read_as_one_of_the_twelve(self):
        for former, name in FORMER.items():
            self.assertEqual(name_of(former), name)
            self.assertIn(name, BY_NAME)
        self.assertEqual(name_of("#DB7706"), "ochre")
        self.assertEqual(name_of("#D68A59"), "blue")  # every calendar kept in Neoffice was born clay

    def test_a_colour_of_the_palette_is_itself_in_any_writing(self):
        for shade in COLORS:
            self.assertEqual(name_of(shade.name), shade.name)
            self.assertEqual(name_of(shade.light), shade.name)
            self.assertEqual(
                name_of(shade.light.lower() + "ff"), shade.name
            )  # with its opacity, as Apple writes it

    def test_no_colour_of_the_palette_says_late(self):
        # Red and bright orange say that a date is late: a calendar in them would cry wolf.
        for shade in COLORS:
            for value in (shade.light, shade.dark):
                red, green, blue = (int(value[at : at + 2], 16) for at in (1, 3, 5))
                self.assertFalse(red > 200 and green < 120 and blue < 90, f"{shade.name} {value}")

    def test_a_new_calendar_takes_a_colour_nobody_wears(self):
        self.assertEqual(next_color([]), "blue")
        self.assertEqual(next_color(["#2F7DE1", "violet"]), "green")
        self.assertEqual(next_color(["#D68A59", None, "#336699"]), "violet")

    def test_a_new_calendar_avoids_the_dates_of_neoffice_while_it_can(self):
        self.assertEqual(next_color(["blue"], ["violet", "green"]), "pink")
        everything = [shade.name for shade in COLORS]
        self.assertEqual(next_color(["blue"], everything), "violet")

    def test_past_twelve_calendars_the_colour_worn_the_least(self):
        everything = [shade.name for shade in COLORS]
        self.assertEqual(next_color([*everything, "blue"]), "violet")

    def test_each_row_says_its_name_and_its_two_shades(self):
        mine, theirs = painted([_row("mine", "#D68A59"), _row("theirs", "#336699ff")])
        self.assertEqual(
            (mine["palette"], mine["color_light"], mine["color_dark"]), ("blue", "#2F7DE1", "#3C94F4")
        )
        self.assertEqual(
            (theirs["palette"], theirs["color_light"], theirs["color_dark"]), ("", "#336699", "#336699")
        )

    def test_a_calendar_without_a_colour_takes_a_free_one_and_keeps_it_when_the_list_grows(self):
        own = [_row("first"), _row("second", "violet"), _row("third")]
        self.assertEqual([row["palette"] for row in painted(own)], ["blue", "violet", "green"])
        longer = painted([_row("first"), _row("second", "violet"), _row("third"), _row("shared")])
        self.assertEqual([row["palette"] for row in longer][:3], ["blue", "violet", "green"])

    def test_the_dates_of_neoffice_keep_the_colour_they_were_given(self):
        rows = painted(
            [_row("mine"), _row("tasks", palette="teal", virtual=1), _row("old", palette="amber", virtual=1)]
        )
        self.assertEqual([row["palette"] for row in rows], ["blue", "teal", "ochre"])

    def test_a_list_without_a_date_keeps_no_colour_busy(self):
        shown = _row("events", palette="violet", virtual=1, empty=0)
        self.assertEqual(painted([_row("mine"), _row("second"), shown])[1]["palette"], "green")
        self.assertEqual(
            painted([_row("mine"), _row("second"), {**shown, "empty": 1}])[1]["palette"], "violet"
        )

    def test_a_calendar_made_beside_the_dates_of_neoffice_takes_none_of_their_colours(self):
        events = _row("events", palette="violet", virtual=1, empty=0)
        self.assertEqual(free_color([_row("mine", "blue"), events]), BY_NAME["green"].light)
        self.assertEqual(free_color([_row("mine", "blue"), {**events, "empty": 1}]), BY_NAME["violet"].light)

    def test_what_is_not_a_colour_never_reaches_a_style(self):
        for written in ("red; background: url(//x)", "expression(1)", "#12", "var(--x)", 7):
            self.assertIsNone(own_hex(written))
            [row] = painted([_row("strange", written)])
            self.assertIn(row["palette"], BY_NAME)
            self.assertRegex(row["color_light"], r"^#[0-9A-F]{6}$")

    def test_the_page_draws_the_same_twelve_in_the_same_order(self):
        table = PAGE_TABLE.read_text()
        drawn = re.findall(r"name: '(\w+)', light: '(#\w{6})', dark: '(#\w{6})'", table)
        self.assertEqual(drawn, [tuple(shade) for shade in COLORS])
        former = dict(re.findall(r"^  '?(#?\w+)'?: '(\w+)',$", table, re.M))
        self.assertEqual(former, FORMER)
