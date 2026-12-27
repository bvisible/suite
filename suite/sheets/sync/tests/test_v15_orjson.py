# //// Neoffice — added file (no upstream equivalent): the stand-in for `orjson` on Frappe 15 (`v15_orjson.py`). The answers
# //// below are those orjson 3.11.9 gave to the same values on 27.12.2026. Goes with the stand-in.
# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import json
import math

from frappe.tests.utils import FrappeTestCase

from suite.sheets.sync.v15_orjson import _StandIn as stand_in

READ = {
    b' [1, "\xc3\xa9"] ': [1, "é"],
    b'"\\ud83d\\ude00"': "😀",
    b'"\\\\ud800"': "\\ud800",
    b"18446744073709551615": 2**64 - 1,
    b"18446744073709551616": 1.8446744073709552e19,
    b"-9223372036854775809": -9.223372036854775809e18,
    b'{"a":1,"a":2}': {"a": 2},
}
REFUSED = [
    b"",
    b"{",
    b"NaN",
    b"[Infinity]",
    b"1e400",
    b"\xff",
    b'"\xff"',
    b'"\\ud800"',
    b"\xef\xbb\xbf{}",
    b"[1,]",
    b"01",
]


def nested(levels: int) -> list:
    value: list = []
    for _ in range(levels - 1):
        value = [value]
    return value


class TestV15Orjson(FrappeTestCase):
    def test_reads_what_orjson_reads(self):
        for text, value in READ.items():
            with self.subTest(text=text):
                self.assertEqual(stand_in.loads(text), value)
                self.assertEqual(type(stand_in.loads(text)), type(value))

    def test_refuses_what_orjson_refuses(self):
        for text in REFUSED:
            with self.subTest(text=text), self.assertRaises(stand_in.JSONDecodeError):
                stand_in.loads(text)

    def test_writes_compact_utf8_and_null_for_nan(self):
        self.assertEqual(
            stand_in.dumps({"é": [1, 1.5, None, True, math.nan, -math.inf]}),
            '{"é":[1,1.5,null,true,null,null]}'.encode(),
        )

    def test_refuses_to_write_what_no_browser_could_read(self):
        for value in ("\ud800", {"a": "\ud800"}, object(), nested(256)):
            with self.subTest(value=type(value)), self.assertRaises(stand_in.JSONEncodeError):
                stand_in.dumps(value)
        self.assertEqual(json.loads(stand_in.dumps(nested(255))), nested(255))
