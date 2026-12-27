# //// Neoffice — added file (no upstream equivalent): `orjson` for the Sheets sync. Frappe 16 brings the package; Frappe 15 does
# //// not, and its releases up to 3.13.0 carry three published flaws without a fix (PYSEC-2026-4403, -4405, -4406: a heap overflow
# //// in `dumps`, a field read under another name in `loads`), so the fleet does not install it for a module it does not use. The
# //// stand-in answers what the sync asks of it: compact UTF-8 bytes, NaN as null, the same two errors. Goes with Frappe 15.
"""What the Sheets sync asks of ``orjson``: the package when the bench has it, the standard library otherwise."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import json
import math
from typing import Any

DEEPEST = 254  # what the package writes; a change nested further is refused as malformed


class _StandIn:
    JSONDecodeError = json.JSONDecodeError
    JSONEncodeError = TypeError

    @staticmethod
    def loads(text: bytes | bytearray | memoryview | str) -> Any:
        if not isinstance(text, str):
            try:
                text = bytes(text).decode("utf-8")
            except UnicodeDecodeError as error:
                raise json.JSONDecodeError("str is not valid UTF-8", "", error.start) from error
        try:
            value = json.loads(
                text, parse_int=_whole_number, parse_float=_real_number, parse_constant=_no_constant
            )
        except RecursionError as error:
            raise json.JSONDecodeError("Recursion limit reached", "", 0) from error
        if "\\ud" in text or "\\uD" in text:
            _refuse_lone_surrogates(value)
        return value

    @staticmethod
    def dumps(value: Any) -> bytes:
        try:
            try:
                text = _compact(value)
            except UnicodeEncodeError as error:
                raise TypeError("str is not valid UTF-8: surrogates not allowed") from error
            except ValueError:
                text = _compact(_without_nan(value))
        except RecursionError as error:
            raise TypeError("Recursion limit reached") from error
        if text.count(b"[") + text.count(b"{") > DEEPEST:
            _refuse_too_deep(value)
        return text


def _compact(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _whole_number(digits: str) -> int | float:
    """A whole number, read as a float past 64 bits, as the package does."""
    number = int(digits) if len(digits) < 21 else None
    return number if number is not None and -(2**63) <= number < 2**64 else float(digits)


def _real_number(digits: str) -> float:
    number = float(digits)
    if math.isinf(number):
        raise json.JSONDecodeError("number is out of range", "", 0)
    return number


def _no_constant(name: str) -> Any:
    raise json.JSONDecodeError(f"unexpected {name}", "", 0)


def _refuse_lone_surrogates(value: Any) -> None:
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError as error:
        raise json.JSONDecodeError("lone surrogate in hex escape", "", 0) from error


def _refuse_too_deep(value: Any) -> None:
    level = [value]
    for _ in range(DEEPEST + 1):
        level = [
            item
            for held in level
            if isinstance(held, dict | list | tuple)
            for item in (held.values() if isinstance(held, dict) else held)
        ]
        if not level:
            return
    raise TypeError("Recursion limit reached")


def _without_nan(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _without_nan(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_without_nan(item) for item in value]
    return value


try:
    import orjson
except ImportError:
    orjson = _StandIn
