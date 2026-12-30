# //// Neoffice — added file (no upstream equivalent): the calendar of a desk user who has no mailbox (maintenance#1387).
# ////
# //// Upstream keeps every calendar and every event on the mail server (Stalwart), through JMAP: without a mailbox
# //// there was no calendar at all. On a site without Stalwart, and for Administrator everywhere, a desk user found
# //// « Aucun compte de calendrier pour le moment ». Here a Local Calendar Account answers the few JMAP calls of the
# //// calendar itself (Calendar/get|set, CalendarEvent/get|set|query, ParticipantIdentity/get) on objects kept in
# //// Frappe (Local Calendar, Local Calendar Event), shaped as the mail server shapes them.
# ////
# //// Since the merge of 2026-10-14 upstream speaks JMAP through jmaplib (suite/mail/jmap.py), over httpx. The local
# //// account therefore gets a real jmaplib client (get_local_client) whose HTTP transport is the one below
# //// (LocalTransport): it is the mail server's end of the wire, answering from Frappe records. The Calendar doctypes,
# //// suite/calendar/jmap_events.py and the screens run unchanged on top of it. A method it does not know is answered
# //// `unknownMethod` like a real server would, a capability it does not advertise is refused by jmaplib before
# //// anything is sent. The plan: Obsidian, Neoffice/Suite-Adoption/15 and 17.
from __future__ import annotations

import copy
import json as jsonlib
import math
import re
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import frappe
import httpx
from dateutil import rrule
from frappe import _
from frappe.utils import get_system_timezone

from suite.calendar import shares
from suite.calendar.palette import COLORS

LOCAL_PREFIX = "local-"
STATE = "local"
UTC = UTC
MAX_OCCURRENCES = 2000  # occurrences unrolled for one series in one call: a rule without an end stops here
CORE_URN = "urn:ietf:params:jmap:core"
CALENDARS_URN = "urn:ietf:params:jmap:calendars"
CAPABILITIES = {
    CORE_URN: {"maxObjectsInGet": 1000, "maxObjectsInSet": 500, "maxCallsInRequest": 16},
    CALENDARS_URN: {"mayCreateCalendar": True},
}
# Never resolved: the transport answers it. `.invalid` is reserved (RFC 2606), so a request that escaped fails.
API_URL = "https://local.invalid/jmap/"
# The owner may do everything here but answer invitations: RSVP needs a mail account.
RIGHTS = {
    "mayReadFreeBusy": True,
    "mayReadItems": True,
    "mayWriteAll": True,
    "mayWriteOwn": True,
    "mayUpdatePrivate": True,
    "mayRSVP": False,
    "mayAdmin": True,
    "mayDelete": True,
}


# --- the account ------------------------------------------------------------------------------------------------


def is_local_account(account: str | None) -> bool:
    return (
        bool(account)
        and str(account).startswith(LOCAL_PREFIX)
        and bool(frappe.db.exists("Local Calendar Account", account))
    )


def get_local_account(user: str | None = None, create: bool = True) -> str | None:
    """The local calendar account of a desk user who has no mail account, made on first use. A portal (Website)
    user gets none: the informational page stays. A user with a mail account gets none either: the mail server's
    calendar is the calendar."""

    user = user or frappe.session.user
    if not user or user == "Guest":
        return None
    if frappe.db.get_value("User", user, "user_type") != "System User":
        return None
    if frappe.db.exists("User Account", {"user": user}):
        return None

    account = frappe.db.get_value("Local Calendar Account", {"user": user})
    if account or not create:
        return account

    # Two requests of a first visit can both get here. The user's row is the lock: the second one waits for the
    # first to commit, then a locking read, which sees committed rows, finds the account the first one made.
    frappe.db.get_value("User", user, "name", for_update=True)
    if account := frappe.db.get_value("Local Calendar Account", {"user": user}, for_update=True):
        return account
    doc = frappe.get_doc({"doctype": "Local Calendar Account", "user": user})
    doc.insert(ignore_permissions=True)
    return doc.name


def close_local_account(user: str) -> None:
    """Somebody's account is deleted: their agenda no longer answers to that address, or the next person given it would
    open it. It is kept, as their mail is (maintenance#1743): the colleagues it was shared with go on with the calendars
    they were given, under the name of who left. An agenda nobody wrote in and nobody was given goes. The link to the
    user would refuse the deletion, too."""

    account = frappe.db.get_value("Local Calendar Account", {"user": user})
    if not account:
        return
    calendars = frappe.get_all("Local Calendar", {"account": account}, pluck="name")
    if frappe.db.exists("Local Calendar Event", {"account": account}) or shares.people_of(calendars):
        left = {"user": None, "former_user": shares.name_of(user)}
        frappe.db.set_value("Local Calendar Account", account, left)
        return
    frappe.db.delete("Local Calendar", {"account": account})
    frappe.db.delete("Local Calendar Account", {"name": account})


def mailbox_possible(user: str) -> bool:
    """Whether a mailbox can be made for this user here (Stalwart configured, a desk user with an e-mail, not
    Administrator): the calendar guard then tries that first (suite.mail.events.ensure_personal_mail_account)."""

    from suite.mail.events import _should_provision_mail

    try:
        return bool(_should_provision_mail(frappe.get_doc("User", user)))
    except Exception:
        return False


@frappe.whitelist(methods=["POST"])  # //// Neoffice — a write: POST only, a GET is not CSRF-checked
def ensure_local_calendar_account() -> str | None:
    """The calendar guard's way out when no mailbox could be made: the session user's local calendar account
    (None for a portal user, or one who has a mail account)."""

    return get_local_account(frappe.session.user, create=True)


def local_account_user(
    account: str,
    allow_system_manager: bool = True,
    raise_exception: bool = False,
    ignore_permissions: bool = False,
) -> str | None:
    """Who a call on a local account acts as, under the same rules as a mail account's (get_user_for_jmap_account): its
    owner, or whoever asks when the owner shares a calendar with them. None, or refused, for anybody else. An account
    whose owner left (close_local_account) has nobody but those it was shared with."""

    from suite.utils.user import is_administrator, is_system_manager

    kept = frappe.db.get_value("Local Calendar Account", account, ["name", "user"], as_dict=True)
    if not kept:
        if raise_exception:
            frappe.throw(_("Calendar account {0} does not exist.").format(frappe.bold(account)))
        return None

    owner, user = kept.user, frappe.session.user
    if owner and (user == owner or ignore_permissions):
        return owner
    # Somebody the owner shares a calendar with acts as themselves, as on the mail server: the connection then holds
    # what they are given and nothing else (guest.py). Asked before the System Manager's right to act on any account,
    # who would otherwise see all of a calendar given to them to read.
    if shares.given_to(user, account):
        return user
    if owner and (is_administrator(user) or (allow_system_manager and is_system_manager(user))):
        return owner

    if raise_exception:
        # Whoever asks had it open when its owner took it back: nothing else leads to somebody else's account.
        frappe.throw(_("This calendar is no longer shared with you."))
    return None


def get_local_connection(account: str, ignore_permissions: bool = False) -> LocalJMAPConnection | None:
    """The records of a local account, those the session user may see, or None when the account is a mail account."""

    if not is_local_account(account):
        return None

    user = local_account_user(account, raise_exception=True, ignore_permissions=ignore_permissions)
    return _connection(account, user)


def _connection(account: str, user: str) -> LocalJMAPConnection:
    """The account as that person may see it: its owner all of it, anybody else what they are given (guest.py)."""

    owner = frappe.db.get_value("Local Calendar Account", account, "user")
    if user == owner:
        return LocalJMAPConnection(account, owner)

    from suite.calendar.guest import GuestConnection

    return GuestConnection(account, owner, guest=user)


def get_local_client(account: str, user: str | None = None, ignore_permissions: bool = False):
    """A jmaplib client (suite.mail.jmap.SuiteJMAPClient) for a local account, as the session user may see it
    (local_account_user), or None when the account is a mail account. `user` is who the call is for when it is not the
    session user: the alert sender runs in a job and names the account's owner, who must be the account's owner indeed."""

    if not is_local_account(account):
        return None

    if user is not None:
        if frappe.db.get_value("Local Calendar Account", account, "user") != user:
            frappe.throw(
                _("Calendar account {0} does not belong to the user {1}.").format(
                    frappe.bold(account), frappe.bold(user)
                ),
                frappe.PermissionError,
            )
    else:
        user = local_account_user(account, raise_exception=True, ignore_permissions=ignore_permissions)
    connection = _connection(account, user)

    # Lazy: suite.mail.jmap imports the user-account module, which imports this one.
    from jmap import Id
    from jmap.core.session import Session
    from jmap.defaults import default_registry

    from suite.mail.jmap import RETRY_POLICY, SuiteHTTPClient, SuiteJMAPClient

    named = connection.user or account  # an account whose owner left has no user to name
    session = Session.from_wire(session_document(account, named, personal=user == connection.user))
    registry = default_registry()
    client = SuiteJMAPClient(
        session,
        registry.resolve(session, Id(account), experimental=True),
        SuiteHTTPClient(transport=LocalTransport(connection)),
        registry=registry,
        retry_policy=RETRY_POLICY,
        default_account=Id(account),
        owns_http=True,
        session_url=API_URL,
        experimental=True,
    )
    client.user = user
    client.peers = [client]
    return client


def session_document(account: str, user: str, personal: bool = True) -> dict:
    """The JMAP session of a local account, as the mail server would hand it out: one writable account, personal for its
    owner, that has the calendars and nothing else (no mail, no principals, no blobs), so jmaplib refuses the rest by
    itself."""

    return {
        "capabilities": CAPABILITIES,
        "accounts": {
            account: {
                "name": user,
                "isPersonal": personal,
                "isReadOnly": False,
                "accountCapabilities": CAPABILITIES,
            }
        },
        "primaryAccounts": {urn: account for urn in CAPABILITIES},
        "username": user,
        "apiUrl": API_URL,
        "downloadUrl": f"{API_URL}download/{{accountId}}/{{blobId}}/{{name}}?accept={{type}}",
        "uploadUrl": f"{API_URL}upload/{{accountId}}/",
        "eventSourceUrl": f"{API_URL}eventsource/?types={{types}}&closeafter={{closeafter}}&ping={{ping}}",
        "state": STATE,
    }


def suggest_colleagues(text: str, limit: int = 10) -> list[dict]:
    """The participants a local calendar suggests: the site's enabled desk users whose name or e-mail matches."""

    pattern = f"%{text}%"
    users = frappe.get_all(
        "User",
        filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]},
        or_filters={"full_name": ["like", pattern], "email": ["like", pattern]},
        fields=["full_name", "email", "user_image"],
        order_by="full_name asc",
        limit=limit,
    )
    return [
        {"name": user.full_name or None, "email": user.email, "user_image": user.user_image}
        for user in users
        if user.email
    ]


# --- times ------------------------------------------------------------------------------------------------------

_DURATION = re.compile(
    r"^(?P<sign>[-+])?P(?:(?P<w>\d+)W)?(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?)?$"
)


def parse_duration(value: str | None) -> timedelta:
    """An ISO 8601 duration as JSCalendar writes them (P1D, PT1H30M, -PT10M); zero when absent."""

    if not value:
        return timedelta(0)
    match = _DURATION.match(str(value).strip())
    if not match:
        raise ValueError(f"Not a duration: {value}")
    parts = match.groupdict()
    delta = timedelta(
        weeks=int(parts["w"] or 0),
        days=int(parts["d"] or 0),
        hours=int(parts["h"] or 0),
        minutes=int(parts["m"] or 0),
        seconds=float(parts["s"] or 0),
    )
    return -delta if parts["sign"] == "-" else delta


def zone_of(name: str | None, fallback: str | None = None) -> ZoneInfo:
    """The zone of an event; a floating one (no zone) is read in the owner's zone."""

    for candidate in (name, fallback, get_system_timezone(), "UTC"):
        if candidate:
            try:
                return ZoneInfo(candidate)
            except Exception:
                continue
    return ZoneInfo("UTC")


def parse_local(value: str, tz: ZoneInfo | None = None) -> datetime:
    """A JSCalendar LocalDateTime ("2026-10-12T09:00:00") as a naive wall-clock time. A UTC time ("…Z"), which
    the calendar sometimes writes for an end of series, is brought to the wall clock of `tz`."""

    text = str(value).strip()
    if text.endswith("Z"):
        moment = datetime.fromisoformat(text[:-1]).replace(tzinfo=UTC)
        return moment.astimezone(tz or UTC).replace(tzinfo=None)
    return datetime.fromisoformat(text).replace(tzinfo=None)


def format_local(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def to_utc(local: datetime, tz: ZoneInfo) -> datetime:
    return local.replace(tzinfo=tz).astimezone(UTC)


def parse_utc(value: str) -> datetime:
    """A JMAP UTCDate ("2026-10-12T07:00:00Z") as an aware datetime."""

    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone(UTC)


def _naive_utc(moment: datetime | None) -> datetime | None:
    return moment.astimezone(UTC).replace(tzinfo=None) if moment else None


# --- series -----------------------------------------------------------------------------------------------------

_FREQUENCY = {
    "yearly": rrule.YEARLY,
    "monthly": rrule.MONTHLY,
    "weekly": rrule.WEEKLY,
    "daily": rrule.DAILY,
    "hourly": rrule.HOURLY,
    "minutely": rrule.MINUTELY,
    "secondly": rrule.SECONDLY,
}
_WEEKDAY = {
    "mo": rrule.MO,
    "tu": rrule.TU,
    "we": rrule.WE,
    "th": rrule.TH,
    "fr": rrule.FR,
    "sa": rrule.SA,
    "su": rrule.SU,
}
_RULE_LISTS = {
    "byMonthDay": "bymonthday",
    "byYearDay": "byyearday",
    "byWeekNo": "byweekno",
    "byHour": "byhour",
    "byMinute": "byminute",
    "bySecond": "bysecond",
    "bySetPosition": "bysetpos",
}


def rule_of(event: dict, start: datetime, tz: ZoneInfo) -> rrule.rrule:
    """The JSCalendar recurrenceRule of an event as a dateutil rule, on wall-clock times."""

    rule = event["recurrenceRule"]
    frequency = _FREQUENCY[str(rule.get("frequency") or "").lower()]
    arguments = {"dtstart": start, "interval": int(rule.get("interval") or 1)}
    if rule.get("firstDayOfWeek"):
        arguments["wkst"] = _WEEKDAY[str(rule["firstDayOfWeek"]).lower()]
    if rule.get("byDay"):
        arguments["byweekday"] = [
            _WEEKDAY[str(day["day"]).lower()](int(day["nthOfPeriod"]))
            if day.get("nthOfPeriod")
            else _WEEKDAY[str(day["day"]).lower()]
            for day in rule["byDay"]
        ]
    if rule.get("byMonth"):
        arguments["bymonth"] = [int(str(month).rstrip("L")) for month in rule["byMonth"]]
    for source, target in _RULE_LISTS.items():
        if rule.get(source):
            arguments[target] = [int(value) for value in rule[source]]
    if rule.get("count"):
        arguments["count"] = int(rule["count"])
    elif rule.get("until"):
        arguments["until"] = parse_local(rule["until"], tz)
    return rrule.rrule(frequency, **arguments)


def _recurrence_key(local_start: datetime) -> str:
    return format_local(local_start)


def instance_id(base_id: str, recurrence_id: str) -> str:
    """The id of one occurrence of a series: "<id>.<its start, digits only>"."""

    return f"{base_id}.{re.sub(r'[^0-9T]', '', recurrence_id)}"


def split_id(id: str) -> tuple[str, str | None]:
    """(the event's id, the occurrence's recurrence id or None)."""

    base, _, stamp = str(id).partition(".")
    if not stamp:
        return base, None
    try:
        return base, format_local(datetime.strptime(stamp, "%Y%m%dT%H%M%S"))
    except ValueError:
        return str(id), None


def make_instance(event: dict, recurrence_id: str, patch: dict | None) -> dict:
    """One occurrence: the series' properties, its own exception applied, without the rule and the exceptions."""

    instance = copy.deepcopy(event)
    instance.pop("recurrenceRule", None)
    instance.pop("recurrenceOverrides", None)
    for key, value in (patch or {}).items():
        if key != "excluded":
            instance[key] = value
    instance["start"] = (patch or {}).get("start") or recurrence_id
    # A series being stored has no id yet: its span is measured before it gets one (span_of).
    base_id = event.get("id") or ""
    instance["id"] = instance_id(base_id, recurrence_id)
    instance["baseEventId"] = base_id
    instance["recurrenceId"] = recurrence_id
    instance["recurrenceIdTimeZone"] = event.get("timeZone")
    return instance


def occurrences(
    event: dict, after: datetime | None, before: datetime | None, fallback_tz: str | None
) -> list[dict]:
    """The occurrences of a series that overlap [after, before) (UTC), exceptions applied and excluded ones left out.
    Without bounds, the first MAX_OCCURRENCES."""

    tz = zone_of(event.get("timeZone"), fallback_tz)
    start = parse_local(event["start"], tz)
    duration = parse_duration(event.get("duration"))
    overrides = event.get("recurrenceOverrides") or {}

    starts: list[datetime] = []
    if event.get("recurrenceRule"):
        rule = rule_of(event, start, tz)
        if after or before:
            # The wall-clock window, widened by the duration and a day each side for the zone's offset.
            low = (
                (after.astimezone(tz).replace(tzinfo=None) if after else start) - duration - timedelta(days=1)
            )
            high = (
                before.astimezone(tz).replace(tzinfo=None) if before else low + timedelta(days=3660)
            ) + timedelta(days=1)
            for moment in rule.xafter(low, inc=True):
                if moment > high or len(starts) >= MAX_OCCURRENCES:
                    break
                starts.append(moment)
        else:
            for moment in rule:
                if len(starts) >= MAX_OCCURRENCES:
                    break
                starts.append(moment)
    else:
        starts.append(start)

    keys = {_recurrence_key(moment) for moment in starts}
    # An exception for a time the rule does not give is an added occurrence.
    keys |= {key for key, patch in overrides.items() if not (patch or {}).get("excluded")}

    result = []
    for key in sorted(keys):
        patch = overrides.get(key)
        if (patch or {}).get("excluded"):
            continue
        instance = make_instance(event, key, patch)
        instance_tz = zone_of(instance.get("timeZone"), fallback_tz)
        begins = to_utc(parse_local(instance["start"], instance_tz), instance_tz)
        ends = begins + parse_duration(instance.get("duration"))
        if (after and ends <= after) or (before and begins >= before):
            continue
        instance["_start_utc"] = begins
        result.append(instance)
    return result


# dateutil walks a rule period by period from the series' start, and stops at the first date the rule gives or at
# its year 9999; `until` and `count` are only checked against a date it gives. A rule whose filters never match (the
# 30th of February, every second of it) therefore walked to 9999 on every expansion: seconds of a web worker to store
# it, then again on every query of the calendar and every minute in deliver_due_alerts. And a rule more frequent than
# daily walks every hour, minute or second since its start before it reaches the window asked for. A stored series
# is therefore daily at most (the only frequencies the calendar's screens make) and gives at least one date.
SUB_DAILY = {"hourly", "minutely", "secondly"}
# The Gregorian calendar repeats exactly every 400 years (month lengths, leap days, weekdays): that many periods.
CYCLE_PERIODS = {rrule.DAILY: 146097, rrule.WEEKLY: 20871, rrule.MONTHLY: 4800, rrule.YEARLY: 400}


def check_rule(event: dict, fallback_tz: str | None) -> None:
    """Refuse a recurrence rule that would make every expansion of the series walk for seconds."""

    rule = event.get("recurrenceRule")
    if not rule:
        return
    frequency = str(rule.get("frequency") or "").lower()
    if frequency in SUB_DAILY:
        raise ValueError(_("A repeat more frequent than daily is not supported."))
    interval = int(rule.get("interval") or 1)
    if interval < 1:
        raise ValueError(_("The repeat interval must be at least 1."))

    # Whether the rule gives any date at all, whatever its count or end. The calendar and the rule's own interval
    # both come back to the same state after `cycle` years, so the walk starts on the last such return that still
    # leaves a whole cycle before year 9999: at most two cycles of periods are walked, never 8000 years of them.
    tz = zone_of(event.get("timeZone"), fallback_tz)
    start = parse_local(event["start"], tz)
    base = CYCLE_PERIODS[_FREQUENCY[frequency]]
    cycle = 400 * interval // math.gcd(base, interval)
    room = datetime.max.year - start.year
    if room >= 2 * cycle:
        start = start.replace(year=start.year + (room // cycle - 1) * cycle)
    probe = {**event, "recurrenceRule": {k: v for k, v in rule.items() if k not in ("count", "until")}}
    if next(iter(rule_of(probe, start, tz)), None) is None:
        raise ValueError(_("This repeat rule never gives a date."))


def span_of(event: dict, fallback_tz: str | None) -> tuple[datetime, datetime | None, int]:
    """(first start, last end or None for a series without an end, recurs) in naive UTC, for the period queries."""

    tz = zone_of(event.get("timeZone"), fallback_tz)
    start = to_utc(parse_local(event["start"], tz), tz)
    end = start + parse_duration(event.get("duration"))
    rule = event.get("recurrenceRule")
    overrides = event.get("recurrenceOverrides") or {}
    if not rule and not overrides:
        return _naive_utc(start), _naive_utc(end), 0

    if rule and not (rule.get("count") or rule.get("until")):
        firsts = occurrences(event, None, start + timedelta(days=1), fallback_tz)
        begin = min([start] + [instance["_start_utc"] for instance in firsts])
        return _naive_utc(begin), None, 1

    instances = occurrences(event, None, None, fallback_tz)
    if not instances:
        return _naive_utc(start), _naive_utc(end), 1
    begin = min(instance["_start_utc"] for instance in instances)
    finish = max(instance["_start_utc"] + parse_duration(instance.get("duration")) for instance in instances)
    return _naive_utc(begin), _naive_utc(finish), 1


# --- the stored objects -----------------------------------------------------------------------------------------


def _loads(data) -> dict:
    if isinstance(data, dict):
        return data
    return jsonlib.loads(data or "{}")


# The mail server leaves out a map an event does not have, where the services write null: the formatter reads
# `event.get("alerts", {})` and would fail on a null.
_MAPS = {
    "alerts",
    "locations",
    "links",
    "participants",
    "recurrenceOverrides",
    "keywords",
    "categories",
    "relatedTo",
    "replyTo",
    "virtualLocations",
}


def _dumps(obj: dict) -> str:
    kept = {
        key: value
        for key, value in obj.items()
        if not key.startswith("_") and not (key in _MAPS and value is None)
    }
    return jsonlib.dumps(kept, default=str)


def apply_patch(obj: dict, patch: dict) -> dict:
    """A JMAP /set update: a property replaced, or a path inside one ("recurrenceOverrides/<id>/title") set;
    a null value at the end of a path removes that entry."""

    for key, value in patch.items():
        if "/" not in key:
            obj[key] = value
            continue
        parts = [part.replace("~1", "/").replace("~0", "~") for part in key.split("/")]
        target = obj
        for part in parts[:-1]:
            if not isinstance(target.get(part), dict):
                target[part] = {}
            target = target[part]
        if value is None:
            target.pop(parts[-1], None)
        else:
            target[parts[-1]] = value
    return obj


# --- the connection ---------------------------------------------------------------------------------------------


SEEN_BY = ["name", "data", "owner"]  # what `seen` reads of an event's row: owner is who wrote it


class LocalJMAPConnection:
    """The records of one local account, which the JMAP methods below answer from (see the top of the file)."""

    def __init__(self, account: str, user: str | None) -> None:
        self.account = account
        self.user = user
        self.reader = user  # who asks: the owner here, somebody they share a calendar with in guest.py

    @property
    def time_zone(self) -> str:
        zone = self.user and frappe.db.get_value("User", self.user, "time_zone")
        return zone or get_system_timezone()

    # calendars

    def calendar_rows(self, locking: bool = False) -> list:
        return frappe.db.get_values(
            "Local Calendar",
            {"account": self.account},
            ["name", "data"],
            as_dict=True,
            order_by="creation asc",
            for_update=locking,
        )

    def calendars(self) -> list[dict]:
        rows = self.calendar_rows()
        if not rows:
            # The screen asks for the calendars from several places at once, so two requests of a first visit can
            # both find none (two default calendars on the hub, 10.10). The account's row is the lock: the second
            # one waits for the first to commit, and its locking read sees the calendar the first one made.
            frappe.db.get_value("Local Calendar Account", self.account, "name", for_update=True)
            rows = self.calendar_rows(locking=True)
        if not rows:
            self.insert_calendar(
                {
                    "name": _("Calendar"),
                    "description": "",
                    "color": COLORS[0].light,
                    "sortOrder": 0,
                    "isDefault": True,
                    "isSubscribed": True,
                    "isVisible": True,
                    "includeInAvailability": "all",
                    "timeZone": self.time_zone,
                }
            )
            rows = self.calendar_rows()
        people = shares.people_of([row.name for row in rows])
        return [
            {
                **_loads(row.data),
                "id": row.name,
                "shareWith": {
                    user: shares.RIGHTS[level] for user, level in (people.get(row.name) or {}).items()
                }
                or None,
                "myRights": RIGHTS,
            }
            for row in rows
        ]

    def calendars_refused(self) -> dict | None:
        """Why the reader may not change the calendars themselves, None for the owner."""

        return None

    def insert_calendar(self, obj: dict) -> str:
        doc = frappe.get_doc({"doctype": "Local Calendar", "account": self.account})
        doc.data = _dumps({**obj, "shareWith": None})
        doc.insert(ignore_permissions=True)
        return doc.name

    def save_calendar(self, id: str, obj: dict) -> None:
        kept = {key: value for key, value in obj.items() if key != "myRights"}
        frappe.db.set_value(
            "Local Calendar", id, "data", _dumps({**kept, "id": id, "shareWith": None}), update_modified=True
        )

    def set_only_default(self, id: str) -> None:
        for calendar in self.calendars():
            want = calendar["id"] == id
            if bool(calendar.get("isDefault")) != want:
                calendar["isDefault"] = want
                self.save_calendar(calendar["id"], calendar)

    # events

    def event_row(self, id: str):
        return frappe.db.get_value(
            "Local Calendar Event", {"name": id, "account": self.account}, SEEN_BY, as_dict=True
        )

    def seen(self, row) -> dict | None:
        """An event as the reader sees it, None when it is not for them. What somebody began and never saved is kept as
        a draft: it is theirs alone, in a calendar that others read or write too (25.12.2026)."""

        event = {**_loads(row.data), "id": row.name}
        return None if event.get("isDraft") and row.owner != self.reader else event

    def event(self, id: str) -> dict | None:
        row = self.event_row(id)
        return self.seen(row) if row else None

    def stored(self, id: str) -> dict | None:
        """An event the reader sees, as it is kept: what a change is applied to."""

        return self.event(id)

    def event_refused(self, event: dict) -> dict | None:
        """Why the reader may not write this event, None for the owner."""

        return None

    def event_gone(self) -> dict:
        """The answer about an event that is not there: whoever names it had it open when it went. Without a sentence the
        page shows the type, a word of the protocol."""

        return {"type": "notFound", "description": _("This event no longer exists.")}

    def store_event(self, obj: dict, id: str | None = None) -> str:
        check_rule(obj, self.time_zone)
        begin, finish, recurs = span_of(obj, self.time_zone)
        values = {"uid": obj.get("uid"), "range_start": begin, "range_end": finish, "recurs": recurs}
        if id:
            frappe.db.set_value(
                "Local Calendar Event",
                id,
                {**values, "data": _dumps({**obj, "id": id})},
                update_modified=True,
            )
            return id
        doc = frappe.get_doc({"doctype": "Local Calendar Event", "account": self.account, **values})
        doc.data = "{}"
        doc.insert(ignore_permissions=True)
        frappe.db.set_value("Local Calendar Event", doc.name, "data", _dumps({**obj, "id": doc.name}))
        return doc.name


# --- the JMAP methods it answers --------------------------------------------------------------------------------


def _project(obj: dict, properties: list[str] | None) -> dict:
    clean = {key: value for key, value in obj.items() if not key.startswith("_")}
    if not properties:
        return clean
    return {key: clean.get(key) for key in {*properties, "id"}}


def calendar_get(connection: LocalJMAPConnection, arguments: dict) -> dict:
    calendars = connection.calendars()
    ids = arguments.get("ids")
    found = calendars if ids is None else [calendar for calendar in calendars if calendar["id"] in ids]
    not_found = [] if ids is None else [id for id in ids if id not in {c["id"] for c in calendars}]
    return {
        "accountId": connection.account,
        "state": STATE,
        "list": [_project(calendar, arguments.get("properties")) for calendar in found],
        "notFound": not_found,
    }


def _resolve_creation_reference(value, created: dict):
    """`onSuccessSetIsDefault: "#<creation id>"` names a calendar created in the same call."""

    if isinstance(value, str) and value.startswith("#"):
        return (created.get(value[1:]) or {}).get("id")
    return value


def _calendar_gone() -> dict:
    return {"type": "notFound", "description": _("This calendar no longer exists.")}


def calendar_set(connection: LocalJMAPConnection, arguments: dict) -> dict:
    result = {
        "accountId": connection.account,
        "oldState": STATE,
        "newState": STATE,
        "created": {},
        "notCreated": {},
        "updated": {},
        "notUpdated": {},
        "destroyed": [],
        "notDestroyed": {},
    }
    if refused := connection.calendars_refused():
        for given, answered in (
            ("create", "notCreated"),
            ("update", "notUpdated"),
            ("destroy", "notDestroyed"),
        ):
            result[answered] = {id: refused for id in arguments.get(given) or []}
        return result
    known = {calendar["id"]: calendar for calendar in connection.calendars()}

    for creation_id, obj in (arguments.get("create") or {}).items():
        people = _people(obj.get("shareWith"))
        if why := shares.refusal(connection.user, None, people):
            result["notCreated"][creation_id] = {"type": "invalidProperties", "description": why}
            continue
        calendar = {
            "description": "",
            "color": COLORS[0].light,
            "sortOrder": 0,
            "isSubscribed": True,
            "isVisible": True,
            "includeInAvailability": "all",
            "timeZone": connection.time_zone,
            **obj,
            "isDefault": False,
        }
        result["created"][creation_id] = {"id": connection.insert_calendar(calendar)}
        if people:
            shares.replace(result["created"][creation_id]["id"], people)

    for id, patch in (arguments.get("update") or {}).items():
        if id not in known:
            result["notUpdated"][id] = _calendar_gone()
            continue
        calendar = apply_patch(
            copy.deepcopy(known[id]), {key: value for key, value in patch.items() if key != "myRights"}
        )
        if any(key.split("/")[0] == "shareWith" for key in patch):
            people = _people(calendar.get("shareWith"))
            if why := shares.refusal(connection.user, id, people):
                result["notUpdated"][id] = {"type": "invalidProperties", "description": why}
                continue
            shares.replace(id, people)
        connection.save_calendar(id, calendar)
        if patch.get("isDefault"):
            connection.set_only_default(id)
        result["updated"][id] = None

    for id in arguments.get("destroy") or []:
        calendar = known.get(id)
        if not calendar:
            result["notDestroyed"][id] = _calendar_gone()
            continue
        if calendar.get("isDefault"):
            result["notDestroyed"][id] = {
                "type": "forbidden",
                "description": _("The default calendar stays."),
            }
            continue
        _remove_calendar_from_events(connection, id, bool(arguments.get("onDestroyRemoveEvents")))
        frappe.delete_doc("Local Calendar", id, ignore_permissions=True, force=True)
        result["destroyed"].append(id)

    if default := _resolve_creation_reference(arguments.get("onSuccessSetIsDefault"), result["created"]):
        connection.set_only_default(default)

    return result


def _people(share_with: dict | None) -> dict[str, str]:
    """`shareWith` as the levels kept here; somebody given nothing to read is not given the calendar."""

    return {user: level for user, rights in (share_with or {}).items() if (level := shares.level_of(rights))}


def _remove_calendar_from_events(
    connection: LocalJMAPConnection, calendar_id: str, remove_events: bool
) -> None:
    default = next((c["id"] for c in connection.calendars() if c.get("isDefault")), None)
    for row in frappe.get_all(
        "Local Calendar Event", filters={"account": connection.account}, fields=["name", "data"]
    ):
        event = {**_loads(row.data), "id": row.name}
        calendar_ids = dict(event.get("calendarIds") or {})
        if calendar_id not in calendar_ids:
            continue
        calendar_ids.pop(calendar_id, None)
        if not calendar_ids:
            if remove_events:
                frappe.delete_doc("Local Calendar Event", row.name, ignore_permissions=True, force=True)
                continue
            calendar_ids = {default: True} if default else {}
        event["calendarIds"] = calendar_ids
        connection.store_event(event, row.name)


def participant_identity_get(connection: LocalJMAPConnection, arguments: dict) -> dict:
    # Whoever asks, by their own address: an event somebody adds in a colleague's calendar is called by them.
    reader = connection.reader
    user = frappe.db.get_value("User", reader, ["full_name", "email"], as_dict=True) or {}
    identity = {
        "id": "local",
        "name": user.get("full_name") or reader,
        "calendarAddress": f"mailto:{(user.get('email') or reader).lower()}",
        "isDefault": True,
    }
    return {"accountId": connection.account, "state": STATE, "list": [identity], "notFound": []}


def event_get(connection: LocalJMAPConnection, arguments: dict) -> dict:
    ids = arguments.get("ids")
    if ids is None:
        rows = frappe.get_all("Local Calendar Event", {"account": connection.account}, SEEN_BY)
        ids = [row.name for row in rows if connection.seen(row)]

    found, not_found = [], []
    for id in ids:
        base_id, recurrence_id = split_id(id)
        event = connection.event(base_id)
        if not event:
            not_found.append(id)
            continue
        if recurrence_id:
            patch = (event.get("recurrenceOverrides") or {}).get(recurrence_id)
            if (patch or {}).get("excluded"):
                not_found.append(id)
                continue
            event = make_instance(event, recurrence_id, patch)
        found.append(_project(event, arguments.get("properties")))
    return {"accountId": connection.account, "state": STATE, "list": found, "notFound": not_found}


def _matches(event: dict, condition: dict | None) -> bool:
    """A JMAP FilterOperator / FilterCondition, the time bounds left to the query itself."""

    if not condition:
        return True
    if "operator" in condition:
        results = [_matches(event, sub) for sub in condition.get("conditions") or []]
        operator = str(condition["operator"]).upper()
        if operator == "OR":
            return any(results)
        if operator == "NOT":
            return not any(results)
        return all(results)
    if (calendar := condition.get("inCalendar")) and calendar not in (event.get("calendarIds") or {}):
        return False
    if (uid := condition.get("uid")) and event.get("uid") != uid:
        return False
    words = _words_of(event)
    if any(
        (needle := condition.get(key)) and str(needle).lower() not in words[key]
        for key in ("title", "description", "location", "owner", "attendee")
    ):
        return False
    needle = condition.get("text")
    return not needle or str(needle).lower() in " ".join(words.values())


def _words_of(event: dict) -> dict[str, str]:
    """What an event says, by the condition of a search that reads it. `text` reads all of it, as on the mail server."""

    people = (event.get("participants") or {}).values()
    said = {
        "title": [event.get("title")],
        "description": [event.get("description")],
        "location": [place.get("name") for place in (event.get("locations") or {}).values()],
        "owner": [event.get("organizerCalendarAddress")],
        "attendee": [person.get(key) for person in people for key in ("name", "calendarAddress", "email")],
    }
    return {key: " ".join(str(word) for word in words if word).lower() for key, words in said.items()}


def _bounds(condition: dict | None) -> tuple[datetime | None, datetime | None]:
    """The after/before of a filter (at its top or in an AND)."""

    if not condition:
        return None, None
    if "operator" in condition:
        if str(condition["operator"]).upper() != "AND":
            return None, None
        after = before = None
        for sub in condition.get("conditions") or []:
            sub_after, sub_before = _bounds(sub)
            after = sub_after or after
            before = sub_before or before
        return after, before
    after = parse_utc(condition["after"]) if condition.get("after") else None
    before = parse_utc(condition["before"]) if condition.get("before") else None
    return after, before


def event_query(connection: LocalJMAPConnection, arguments: dict) -> dict:
    condition = arguments.get("filter") or {}
    after, before = _bounds(condition)
    expand = bool(arguments.get("expandRecurrences"))
    fallback = arguments.get("timeZone") or connection.time_zone

    filters = [["account", "=", connection.account]]
    if before:
        filters.append(["range_start", "<", _naive_utc(before)])
    rows = frappe.get_all("Local Calendar Event", filters=filters, fields=[*SEEN_BY, "range_end"])

    hits: list[tuple[datetime, str]] = []
    for row in rows:
        if after and row.range_end and row.range_end <= _naive_utc(after):
            continue
        event = connection.seen(row)
        if not event:
            continue
        if event.get("recurrenceRule") or event.get("recurrenceOverrides"):
            instances = occurrences(event, after, before, fallback)
            if expand:
                hits.extend(
                    (instance["_start_utc"], instance["id"])
                    for instance in instances
                    if _matches(instance, condition)
                )
            elif instances and _matches(event, condition):
                hits.append((instances[0]["_start_utc"], event["id"]))
            continue
        tz = zone_of(event.get("timeZone"), fallback)
        begins = to_utc(parse_local(event["start"], tz), tz)
        ends = begins + parse_duration(event.get("duration"))
        if (after and ends <= after) or (before and begins >= before):
            continue
        if _matches(event, condition):
            hits.append((begins, event["id"]))

    sort = (arguments.get("sort") or [{"property": "start", "isAscending": True}])[0]
    hits.sort(key=lambda hit: (hit[0], hit[1]), reverse=not sort.get("isAscending", True))
    position = int(arguments.get("position") or 0)
    limit = arguments.get("limit")
    ids = [id for _start, id in hits]
    window = ids[position : position + int(limit)] if limit is not None else ids[position:]
    return {
        "accountId": connection.account,
        "queryState": STATE,
        "canCalculateChanges": False,
        "position": position,
        "ids": window,
        "total": len(ids),
    }


def _with_calendar(connection: LocalJMAPConnection, event: dict) -> dict:
    """An event lives in calendars of this account: its own, or the default one."""

    known = {calendar["id"] for calendar in connection.calendars()}
    calendar_ids = {id: True for id, on in (event.get("calendarIds") or {}).items() if on and id in known}
    if not calendar_ids:
        default = next((c["id"] for c in connection.calendars() if c.get("isDefault")), None)
        calendar_ids = {default: True} if default else {}
    event["calendarIds"] = calendar_ids
    return event


def event_set(connection: LocalJMAPConnection, arguments: dict) -> dict:
    result = {
        "accountId": connection.account,
        "oldState": STATE,
        "newState": STATE,
        "created": {},
        "notCreated": {},
        "updated": {},
        "notUpdated": {},
        "destroyed": [],
        "notDestroyed": {},
    }

    for creation_id, obj in (arguments.get("create") or {}).items():
        if refused := connection.event_refused(obj):
            result["notCreated"][creation_id] = refused
            continue
        try:
            event = _with_calendar(connection, {**obj, "sequence": int(obj.get("sequence") or 0)})
            parse_local(event["start"])
            parse_duration(event.get("duration"))
            result["created"][creation_id] = {"id": connection.store_event(event)}
        except (KeyError, ValueError, TypeError) as error:
            result["notCreated"][creation_id] = {"type": "invalidProperties", "description": str(error)}

    for id, patch in (arguments.get("update") or {}).items():
        base_id, recurrence_id = split_id(id)
        event = connection.stored(base_id)
        if not event:
            result["notUpdated"][id] = connection.event_gone()
            continue
        if refused := connection.event_refused(event):
            result["notUpdated"][id] = refused
            continue
        # An event keeps its uid for life (RFC 8984 §4.1.2). A caller that names none sends an empty one, and an event
        # without a uid is left out of every list: it was gone from the screen after such a change.
        patch = {key: value for key, value in patch.items() if key != "uid"}
        if recurrence_id:  # an occurrence's own update is an exception of its series
            patch = {f"recurrenceOverrides/{recurrence_id}/{key}": value for key, value in patch.items()}
        try:
            changed = apply_patch(event, dict(patch))
            if refused := connection.event_refused(changed):
                result["notUpdated"][id] = refused
                continue
            if "sequence" not in patch:
                changed["sequence"] = int(changed.get("sequence") or 0) + 1
            connection.store_event(_with_calendar(connection, changed), base_id)
            result["updated"][id] = None
        except (KeyError, ValueError, TypeError) as error:
            result["notUpdated"][id] = {"type": "invalidProperties", "description": str(error)}

    for id in arguments.get("destroy") or []:
        base_id, recurrence_id = split_id(id)
        event = connection.stored(base_id)
        if not event:
            result["notDestroyed"][id] = connection.event_gone()
            continue
        if refused := connection.event_refused(event):
            result["notDestroyed"][id] = refused
            continue
        if recurrence_id:
            connection.store_event(
                apply_patch(event, {f"recurrenceOverrides/{recurrence_id}": {"excluded": True}}), base_id
            )
        else:
            frappe.delete_doc("Local Calendar Event", base_id, ignore_permissions=True, force=True)
        result["destroyed"].append(id)

    return result


# --- alerts -----------------------------------------------------------------------------------------------------

# The mail server pushes an alert when it falls due (a CalendarAlert) and send_event_alert_notification shows it: the
# socket of an open tab, then the device. A calendar kept here has no server to push it: every minute,
# deliver_due_alerts (hooks.py) finds the alerts that fell due since the run before and hands each one, once, to that
# same sender.
ALERT_HORIZON = timedelta(days=8)  # how long before its event an alert may ring and still be found
ALERT_GRACE = timedelta(minutes=2)  # how far back a run looks when no run went before it
# A run carries on from where the last one stopped: the job waits in the queue behind the others on a busy site (on
# the hub, 10.10, a run was skipped and the next came two minutes later). The mark is kept in the cache, not as a
# global default (setting one clears the whole cache, every minute); a clear-cache loses it, and the next run then
# looks back ALERT_GRACE, as the first one does. However long since the last run, an older reminder no longer rings.
ALERT_CATCH_UP = timedelta(minutes=30)
ALERT_MARK = "local-calendar-alerts-until"


def alerts_of(event: dict, calendars: dict[str, dict]) -> dict:
    """The event's own alerts, or its calendar's defaults when it uses them."""

    if not event.get("useDefaultAlerts"):
        return event.get("alerts") or {}
    key = "defaultAlertsWithoutTime" if event.get("showWithoutTime") else "defaultAlertsWithTime"
    for calendar_id in event.get("calendarIds") or {}:
        if defaults := (calendars.get(calendar_id) or {}).get(key):
            return defaults
    return {}


def may_ring(event: dict) -> bool:
    """Whether the event, or one of its occurrences changed alone, has alerts at all. One that was never saved has none."""

    if event.get("isDraft"):
        return False
    changed = [patch or {} for patch in (event.get("recurrenceOverrides") or {}).values()]
    return any(part.get("alerts") or part.get("useDefaultAlerts") for part in [event, *changed])


def due_alerts(
    event: dict, calendars: dict[str, dict], after: datetime, until: datetime, fallback_tz: str | None
) -> list[tuple[str, str | None, datetime]]:
    """(alert uid, recurrence id or None, when it rings) of each alert that rings in (after, until]: every
    occurrence by its own alerts, those of an occurrence changed alone included."""

    series = bool(event.get("recurrenceRule") or event.get("recurrenceOverrides"))
    due: dict[tuple[str, str | None, datetime], None] = {}  # in order, each once
    for instance in occurrences(event, after - ALERT_HORIZON, until + ALERT_HORIZON, fallback_tz):
        begins = instance["_start_utc"]
        for uid, alert in alerts_of(instance, calendars).items():
            trigger = (alert or {}).get("trigger") or {}
            if trigger.get("@type") == "AbsoluteTrigger":
                # One moment for the whole series: it rings once.
                rings = parse_utc(trigger["when"]) if trigger.get("when") else None
                recurrence_id = None
            else:
                from_end = str(trigger.get("relativeTo") or "start").lower() == "end"
                base = begins + parse_duration(instance.get("duration")) if from_end else begins
                rings = base + parse_duration(trigger.get("offset"))
                recurrence_id = instance["recurrenceId"] if series else None
            if rings and after < rings <= until:
                due[(uid, recurrence_id, rings)] = None
    return list(due)


def deliver_due_alerts(now: datetime | None = None) -> int:
    """Every minute: the alerts of the calendars kept here that rang since the run before, each handed once to the
    sender of the mail server's own alerts. An event that cannot be read is logged and left out, the others still
    ring. Returns how many went out."""

    from suite.calendar.doctype.calendar_event import calendar_event

    now = now or datetime.now(UTC)
    mark = frappe.cache.get_value(ALERT_MARK)
    after = parse_utc(mark) if mark else now - ALERT_GRACE
    if after >= now:  # a clock that went back
        after = now - ALERT_GRACE
    after = max(after, now - ALERT_CATCH_UP)
    rows = frappe.get_all(
        "Local Calendar Event",
        filters=[["range_start", "<=", _naive_utc(now + ALERT_HORIZON)]],
        or_filters=[["range_end", "is", "not set"], ["range_end", ">=", _naive_utc(now - ALERT_HORIZON)]],
        fields=["name", "account", "data"],
    )
    accounts: dict[str, tuple[str | None, str, dict[str, dict]]] = {}
    sent = 0
    for row in rows:
        try:
            event = {**_loads(row.data), "id": row.name}
            if not may_ring(event):
                continue
            if row.account not in accounts:
                accounts[row.account] = _alert_context(row.account)
            owner, zone, calendars = accounts[row.account]
            due = due_alerts(event, calendars, after, now, zone) if owner else []
        except Exception:
            _log_unreadable_event(row.name)
            continue
        for uid, recurrence_id, rings in due:
            # The moment is part of what rang: an event put off after its reminder rings again at its new time.
            key = f"local-calendar-alert|{row.name}|{recurrence_id or ''}|{uid}|{rings:%Y%m%dT%H%M%S}"
            if frappe.cache.get_value(key):
                continue
            frappe.cache.set_value(key, 1, expires_in_sec=3 * 24 * 60 * 60)
            calendar_event.send_event_alert_notification(
                owner, {"accountId": row.account, "calendarEventId": row.name, "recurrenceId": recurrence_id}
            )
            sent += 1
    frappe.cache.set_value(ALERT_MARK, now.isoformat())
    return sent


def _alert_context(account: str) -> tuple[str | None, str, dict[str, dict]]:
    """The account's user, the zone their events are read in, and their calendars (whose default alerts apply)."""

    owner = frappe.db.get_value("Local Calendar Account", account, "user")
    zone = (owner and frappe.db.get_value("User", owner, "time_zone")) or get_system_timezone()
    calendars = {
        calendar.name: _loads(calendar.data)
        for calendar in frappe.get_all(
            "Local Calendar", filters={"account": account}, fields=["name", "data"]
        )
    }
    return owner, zone, calendars


def _log_unreadable_event(name: str) -> None:
    """Once a day per event: a broken one would otherwise write an error every minute."""

    flag = f"local-calendar-alert-error|{name}"
    if frappe.cache.get_value(flag):
        return
    frappe.cache.set_value(flag, 1, expires_in_sec=24 * 60 * 60)
    frappe.log_error("Local calendar alert skipped an unreadable event", f"{name}\n{frappe.get_traceback()}")


HANDLERS = {
    "Calendar/get": calendar_get,
    "Calendar/set": calendar_set,
    "CalendarEvent/get": event_get,
    "CalendarEvent/set": event_set,
    "CalendarEvent/query": event_query,
    "ParticipantIdentity/get": participant_identity_get,
}


# --- the wire ---------------------------------------------------------------------------------------------------


def dispatch(connection: LocalJMAPConnection, request: dict) -> dict:
    """A JMAP request (RFC 8620 §3.3) answered from the account's records.

    The calls are answered in order. A result reference (`#ids` naming an earlier call) is resolved the way a server
    does it, with the library's own pointer evaluator; a method that is not in HANDLERS is answered `unknownMethod`
    on its own, and the calls around it still run."""

    from jmap.core.pointer import PointerError, resolve

    responses: list[list] = []
    answered: dict[str, tuple[str, dict]] = {}
    for call in request.get("methodCalls") or []:
        name, arguments, call_id = str(call[0]), dict(call[1] or {}), str(call[2])

        try:
            resolved = {}
            for key, value in arguments.items():
                if not key.startswith("#"):
                    resolved[key] = value
                    continue
                source_name, source = answered.get(str(value.get("resultOf"))) or (None, None)
                if source is None or source_name != value.get("name"):
                    raise PointerError(str(value.get("path")), "no such earlier call")
                resolved[key[1:]] = resolve(source, str(value.get("path")))
        except PointerError:
            responses.append(["error", {"type": "invalidResultReference"}, call_id])
            continue

        handler = HANDLERS.get(name)
        if handler is None:
            responses.append(["error", {"type": "unknownMethod"}, call_id])
            continue

        result = handler(connection, resolved)
        answered[call_id] = (name, result)
        responses.append([name, result, call_id])

    return {"methodResponses": responses, "sessionState": STATE}


class LocalTransport(httpx.BaseTransport):
    """What a local account's jmaplib client sends its requests to, in place of a network: the API endpoint answers
    from Frappe records (dispatch). The session, blobs and the event source are not served: a 404 problem, as the
    server's own would be for an endpoint it lacks."""

    def __init__(self, connection: LocalJMAPConnection) -> None:
        self.connection = connection

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        from jmap.core.ijson import dumps, loads

        if request.method == "POST" and request.url.path.rstrip("/") == "/jmap":
            body = loads(request.content)
            if isinstance(body, dict):
                return httpx.Response(
                    200,
                    content=dumps(dispatch(self.connection, body)).encode(),
                    headers={"Content-Type": "application/json"},
                )
            return _problem("urn:ietf:params:jmap:error:notRequest", 400)

        return _problem("about:blank", 404)


def _problem(problem_type: str, status: int) -> httpx.Response:
    return httpx.Response(
        status,
        content=jsonlib.dumps({"type": problem_type, "status": status}).encode(),
        headers={"Content-Type": "application/problem+json"},
    )
