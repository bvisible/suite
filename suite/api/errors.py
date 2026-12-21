"""Browser errors recorded in the site's Error Log."""

# //// Neoffice — no `from __future__ import annotations` here, on purpose: this file has no `X | None` annotation to
# //// defer, and a deferred annotation puts the argument check of `errors_post` in report-only mode on a live
# //// request (Frappe 15 fork, `typing_validations.py`). Real annotations are checked, except a `Literal` (below).
from typing import Literal, TypedDict, get_args

import frappe
from frappe.rate_limiter import rate_limit

# //// Neoffice — for the refusal of an unknown `source` in `errors_post` (Frappe 15 skips a `Literal`)
from frappe.utils.typing_validations import raise_type_error

from suite.composition.http import Route

Source = Literal["component", "script", "promise"]

TITLE_LENGTH = 140
STACK_LENGTH = 20_000


class BrowserError(TypedDict):
    source: Source
    title: str
    stack: str
    route: str


# //// Neoffice — the CI of our forks asks every web method for a right or a reason it needs none (neoffice-ci,
# //// `check_whitelist_permissions.py`), and the body of this one changed above. It stays open on purpose: any
# //// browser reports its own uncaught error, and the rate limit below bounds it.
# permission-check: ok a browser reports its own uncaught error, and the rate limit bounds it
@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=10 * 60, ip_based=False, user_based=True)
def errors_post(source: Source, title: str, stack: str, route: str) -> None:
    """Record one uncaught browser error, with where it happened and in which browser.

    The browser reports at most a few errors per page load. The rate limit
    bounds a client that does not.
    """

    # //// Neoffice — Frappe 15's argument check skips an annotation whose `__args__` hold a `str` (meant for forward
    # //// references), and a `Literal` of strings holds nothing else: a `source` that is not a `Source` went through
    # //// with a 200. Upstream's test expects the refusal Frappe 16 gives, so give it here, with the same error
    # //// (417). Drop this when the Frappe 15 check validates a `Literal` of strings (found in CI on 13.12.2026).
    if source not in get_args(Source):
        # //// Neoffice — Frappe 16 asks for the function first (it refuses such a value before this line; kept for a call made
        # //// from the code, which no argument check reads)
        of_the_function = (errors_post,) if int(str(frappe.__version__).split(".")[0]) >= 16 else ()
        raise_type_error(*of_the_function, "source", Source, source)

    user_agent = frappe.get_request_header("User-Agent") or ""
    one_line_title = " ".join(title.split())
    frappe.log_error(
        title=f"Browser: {one_line_title}"[:TITLE_LENGTH],
        message=f"Source: {source}\nRoute: {route}\nUser agent: {user_agent}\n\n{stack[:STACK_LENGTH]}",
    )


ROUTES = (
    Route(
        "POST",
        "errors",
        "errors_post",
        body=BrowserError,
        output=type(None),
        kind="mutation",
        public_name="errors.report",
    ),
)
