"""Suite composition registrations."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

SUITE_TABLE = "suite.api.framework.HTTP"

SUITE_RESOURCES = (
    "account",
    "site",
    "workspace",
    "users",
    "invitations",
    "signup",
    "people",
    "preferences",
    "languages",
    "storage",
    "admin",
    "onboarding",
    "errors",
    "security",
)


def check_suite_resources(owners: dict[str, str]) -> None:
    """Refuse an owner table that gives a Suite resource name to anyone else."""

    taken = {name: owners.get(name) for name in SUITE_RESOURCES if owners.get(name) != SUITE_TABLE}
    if taken:
        raise ValueError(f"Suite resource names are reserved for {SUITE_TABLE}: {taken}")


HTTP_OWNERS = {
    **dict.fromkeys(SUITE_RESOURCES, SUITE_TABLE),
    "drive": "suite.drive.framework.HTTP",
    "draw": "suite.draw.http.framework.HTTP",
    "mail": "suite.mail.http.framework.HTTP",
    "calendar": "suite.calendar.http.framework.HTTP",
    "content": "suite.content.http.framework.HTTP",
    "writer": "suite.writer.http.framework.HTTP",
    "sheets": "suite.sheets.http.framework.HTTP",
    "slides": "suite.slides.http.framework.HTTP",
    "meet": "suite.meet.http.framework.HTTP",
}

check_suite_resources(HTTP_OWNERS)
