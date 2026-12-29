# //// Neoffice — added file (no upstream equivalent): the Frappe v16 APIs that upstream Suite (written against
# //// Frappe `develop`) calls and that Frappe v15, which the fleet runs, does not have. Each graft is installed
# //// only when the API is absent, so it vanishes by itself on Frappe 16: drop this file and its call in
# //// suite/__init__.py when the fleet moves there (the line under each graft says what to remove).
# //// Called from suite/__init__.py, which always runs before any suite.* module resolves one of these names.
from __future__ import annotations

import importlib.util
import sys
import types
import warnings


def graft() -> None:
    _graft_transaction_control()
    _graft_permission_type_map()
    _graft_utils_names()
    _graft_system_settings_cache()
    _graft_boot_translations()
    _graft_query_builder_interval()
    _graft_cache_expire_key()
    _graft_logging_connection()
    _graft_sqlite_db_type()
    _graft_rate_limit_user_based()
    _graft_clear_meta_cache()
    _graft_client_cache()
    _graft_database_drop_columns()
    _graft_v2_refusal_envelope()
    _graft_before_login_trigger()
    _graft_sessions_by_stored_id()
    _graft_cache_past_the_local_copy()
    _graft_single_value_for_update()
    _graft_throw_permission_error()
    _graft_password_reuse()
    _graft_file_content_encodings()
    _graft_private_file_name()
    _graft_list_offset()


def _module_exists(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _graft_transaction_control() -> None:
    """`frappe.db._disable_transaction_control`, a counter (v16): while it is above zero `commit()` and a full
    `rollback()` only warn, and `rollback(save_point=...)` keeps working. Drive's `app_callback` raises it around
    the callback of a content app, so that the app cannot end the transaction Drive is in the middle of.
    Remove when Frappe is 16 (the class then carries it)."""
    from frappe.database.database import Database

    if hasattr(Database, "_disable_transaction_control"):
        return

    commit, rollback = Database.commit, Database.rollback
    Database._disable_transaction_control = 0

    def guarded_commit(self, *args, **kwargs):
        if self._disable_transaction_control:
            warnings.warn("commit() ignored: transaction control is disabled", stacklevel=2)
            return None
        return commit(self, *args, **kwargs)

    def guarded_rollback(self, *args, save_point=None, **kwargs):
        if self._disable_transaction_control and not save_point:
            warnings.warn("rollback() ignored: transaction control is disabled", stacklevel=2)
            return None
        return rollback(self, *args, save_point=save_point, **kwargs)

    Database.commit = guarded_commit
    Database.rollback = guarded_rollback


def _graft_permission_type_map() -> None:
    """`frappe.core.doctype.permission_type.permission_type.get_doctype_ptype_map` (v16: custom permission
    types per DocType). Frappe 15 has none, so the map is empty. Remove when Frappe is 16."""
    name = "frappe.core.doctype.permission_type.permission_type"
    if name in sys.modules or _module_exists(name):
        return
    package = types.ModuleType("frappe.core.doctype.permission_type")
    package.__path__ = []  # a package, so that the submodule below resolves
    module = types.ModuleType(name)
    module.get_doctype_ptype_map = lambda: {}
    package.permission_type = module
    sys.modules["frappe.core.doctype.permission_type"] = package
    sys.modules[name] = module


def _graft_utils_names() -> None:
    """`frappe.utils.get_attr` and `frappe.utils.response.respond_as_web_page` (v16 moved them there; v15 has
    them on `frappe` itself). Remove when Frappe is 16."""
    import frappe
    import frappe.utils
    import frappe.utils.response

    if not hasattr(frappe.utils, "get_attr"):
        frappe.utils.get_attr = frappe.get_attr
    if not hasattr(frappe.utils.response, "respond_as_web_page"):
        frappe.utils.response.respond_as_web_page = frappe.respond_as_web_page


def _graft_system_settings_cache() -> None:
    """`clear_system_settings_cache()` of the System Settings module (v16). On v15 the settings are one cached
    document plus a request-local copy, and `clear_document_cache` drops both. Remove when Frappe is 16."""
    import frappe
    from frappe.core.doctype.system_settings import system_settings

    if hasattr(system_settings, "clear_system_settings_cache"):
        return

    def clear_system_settings_cache() -> None:
        frappe.clear_document_cache("System Settings", "System Settings")

    system_settings.clear_system_settings_cache = clear_system_settings_cache


def _graft_boot_translations() -> None:
    """`frappe.translate.get_boot_translations()` (v16): the catalogue of the session's language, which the
    Suite shell loads once at start through `/api/v2/method/frappe.translate.get_boot_translations`. v15 has the same
    catalogue as `get_all_translations(lang)`. The graft is a web method a guest may call, as v16's is (the login page
    reads it): a plain function answered every page with a 403. Remove when Frappe is 16."""
    import frappe
    from frappe import translate

    if hasattr(translate, "get_boot_translations"):
        return

    # permission-check: ok the catalogue of a language holds no document: a guest reads the site's, as in Frappe 16
    @frappe.whitelist(allow_guest=True, methods=["GET"])
    def get_boot_translations() -> dict[str, str]:
        return translate.get_all_translations(frappe.local.lang or "en")

    translate.get_boot_translations = get_boot_translations


def _graft_query_builder_interval() -> None:
    """`frappe.query_builder.functions.Interval` (v16 re-exports pypika's). Remove when Frappe is 16."""
    from frappe.query_builder import functions

    if hasattr(functions, "Interval"):
        return
    from pypika.terms import Interval

    functions.Interval = Interval


def _graft_cache_expire_key() -> None:
    """`frappe.cache.expire_key(key, seconds)` (v16): a time to live on a key written through the wrapper, so on
    the site-prefixed name that `sadd` and `get_value` use. Remove when Frappe is 16."""
    from frappe.utils.redis_wrapper import RedisWrapper

    if hasattr(RedisWrapper, "expire_key"):
        return

    def expire_key(self, key, time, user=None, shared=False):
        return self.expire(self.make_key(key, user, shared), time)

    RedisWrapper.expire_key = expire_key


def _graft_logging_connection() -> None:
    """`frappe.utils.logging.connection_for(doctype)` and `log_table(doctype)` (Frappe's `develop` keeps the log DocTypes
    on a connection of their own; Suite's tests and one patch of Sheets ask for it). On v15 and v16 they live in the site's
    database, so it is that connection, and the query builder with the table. Only
    `sys.modules` gets the module: setting `frappe.utils.logging` would hide the standard library's `logging`
    that `frappe.utils` itself uses. Remove when Frappe is 16."""
    name = "frappe.utils.logging"
    if name in sys.modules or _module_exists(name):
        return
    import frappe

    module = types.ModuleType(name)
    module.connection_for = lambda doctype: frappe.db
    module.log_table = lambda doctype: (frappe.qb, frappe.qb.DocType(doctype))
    sys.modules[name] = module


def _graft_sqlite_db_type() -> None:
    """`db_type_is.SQLITE` (v16 runs on SQLite too). The content modules name it as a key of a per-engine
    table at import; a v15 site is never on SQLite, so the member is only ever a key that nothing selects.
    An Enum takes no new member after its class is made, so the member is built by hand. Remove when Frappe
    is 16."""
    from frappe.query_builder.utils import db_type_is

    if "SQLITE" in db_type_is.__members__:
        return
    member = object.__new__(db_type_is)
    member._name_ = "SQLITE"
    member._value_ = "sqlite"
    # Before the member map: an Enum refuses to set a name that it already holds.
    type.__setattr__(db_type_is, "SQLITE", member)
    db_type_is._member_map_["SQLITE"] = member
    db_type_is._member_names_.append("SQLITE")
    db_type_is._value2member_map_["sqlite"] = member


def _graft_rate_limit_user_based() -> None:
    """`frappe.rate_limiter.rate_limit(user_based=True)` (v16): the limit counts per signed-in user, not per
    address, and per endpoint: the counter is named after the decorated function. v15 has the argument since
    15.132, but names its counter after `form_dict.cmd`, which a path-routed endpoint does not carry: a person
    had one counter for the whole of Suite, and the endpoint with the lowest limit refused them after thirty
    calls of any other. `endpoint`, the argument that came with v16's naming, names the counter itself, and each
    window has its own: v15 counts the limit of an hour and the one of a day of a method in the same counter. A
    caller that gives neither argument gets v15's own decorator. Remove when Frappe is 16."""
    import inspect
    from collections.abc import Callable
    from functools import wraps

    import frappe
    import frappe.rate_limiter as rate_limiter
    from frappe import _

    original = rate_limiter.rate_limit
    if "endpoint" in inspect.signature(original).parameters:
        return

    def rate_limit(
        key: str | None = None,
        limit: int | Callable = 5,
        seconds: int = 24 * 60 * 60,
        methods: str | list = "ALL",
        ip_based: bool = True,
        endpoint: str | None = None,
        user_based: bool = False,
    ):
        if not user_based and endpoint is None:
            return original(key=key, limit=limit, seconds=seconds, methods=methods, ip_based=ip_based)

        def decorator(fn):
            counter = endpoint or f"{fn.__module__}.{fn.__qualname__}"

            @wraps(fn)
            def wrapper(*args, **kwargs):
                if not frappe.request or (
                    methods != "ALL"
                    and frappe.request.method
                    and frappe.request.method.upper() not in methods
                ):
                    return fn(*args, **kwargs)

                # The identity and the key are v16's, character for character (`rl:<endpoint>:<identity>:<seconds>`):
                # a test, or an operator, that clears a counter by name finds the same key on both versions.
                user_key = frappe.form_dict.get(key, "") if key else ""
                if user_based:
                    user = frappe.session.user
                    if user and user != "Guest":
                        identity = user
                    else:  # v16 reads the address of a guest whether or not `ip_based` is set
                        identity = getattr(frappe.local, "request_ip", None) or "Guest"
                    if user_key:
                        identity = f"{identity}:{user_key}"
                else:
                    ip = frappe.local.request_ip if ip_based else None
                    identity = f"{ip}:{user_key}" if key and ip else ip or user_key
                    if not identity:
                        frappe.throw(_("Either key, IP flag, or User flag is required."))
                cache_key = frappe.cache.make_key(f"rl:{counter}:{identity}")
                if not callable(seconds):
                    cache_key += f":{seconds}".encode()
                # nosemgrep: frappe-cache-breaks-multitenancy
                frappe.cache.set(cache_key, 0, ex=seconds, nx=True)
                if frappe.cache.incrby(cache_key, 1) > (limit() if callable(limit) else limit):
                    # what the fork's own decorator leaves for the page of a refusal
                    frappe.local.retry_after = max(frappe.cache.ttl(cache_key), 1)
                    frappe.throw(
                        _("You hit the rate limit because of too many requests. Please try after sometime."),
                        frappe.RateLimitExceededError,
                    )
                return fn(*args, **kwargs)

            return wrapper

        return decorator

    rate_limiter.rate_limit = rate_limit


def _graft_clear_meta_cache() -> None:
    """`frappe.model.meta.clear_meta_cache(doctype=None)` (v16), which Suite's WebDAV test setup imports. On v15
    the metadata is part of the document cache that `frappe.clear_cache` empties. Remove when Frappe is 16."""
    import frappe
    from frappe.model import meta

    if hasattr(meta, "clear_meta_cache"):
        return

    def clear_meta_cache(doctype: str | None = None) -> None:
        frappe.clear_cache(doctype=doctype)

    meta.clear_meta_cache = clear_meta_cache


def _graft_client_cache() -> None:
    """`frappe.client_cache` (v16), which the Drive Build tests and two helpers call to forget a table's column list
    (`delete_value("table_columns::tabX")`). Frappe 15 has no client cache: the column lists are the Redis hash
    `table_columns`, keyed by table name. Production code does not call it. Remove when Frappe is 16."""
    import frappe

    if hasattr(frappe, "client_cache"):
        return

    class ClientCache:
        def delete_value(self, keys) -> None:
            for key in [keys] if isinstance(keys, str) else keys:
                kind, _, table = key.partition("::")
                if kind == "table_columns":
                    frappe.cache.hdel("table_columns", table)
                else:
                    frappe.cache.delete_value(key)

    frappe.client_cache = ClientCache()


def _graft_database_drop_columns() -> None:
    """`frappe.db.drop_columns(doctype, fieldnames)` (Frappe 16), which the legacy-schema helper of the Drive Build
    tests calls to take back the columns it added. Frappe 15 has the DDL call and the column-list cache, not this
    method. Production code does not call it (Cleanup drops columns through its own port). Remove when the fleet runs Frappe 16."""
    import frappe
    from frappe.database.database import Database

    if hasattr(Database, "drop_columns"):
        return

    def drop_columns(self, doctype, fieldnames) -> None:
        table = f"tab{doctype}"
        drops = ", ".join(f"DROP COLUMN `{fieldname}`" for fieldname in fieldnames)
        if drops:
            self.sql_ddl(f"ALTER TABLE `{table}` {drops}")
            frappe.cache.hdel("table_columns", table)

    Database.drop_columns = drop_columns


def _graft_v2_refusal_envelope() -> None:
    """A refused call on `/api/v2/method/...` answers in the v2 JSON envelope (v16), 403 with
    `{"errors": [{"type": "PermissionError", ...}]}`. The fork of Frappe 15 shares `frappe.is_whitelisted` with
    the v1 API, where a refused guest is sent to `/login`: it sets the response to a redirect before it raises,
    and the redirect wins over the error body, so a script or the single-page app reads an HTML page with no
    `errors` at all. The v2 module keeps its own binding of that function, so only v2 is changed: the redirect
    is dropped, the refusal stays. Installed only where the function still sets the redirect.
    Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    import frappe

    try:
        import frappe.api.v2 as v2
    except ImportError:
        return
    original = getattr(v2, "is_whitelisted", None)
    if original is None or getattr(original, "_suite_v2_envelope", False):
        return
    try:
        if '"redirect"' not in inspect.getsource(frappe.is_whitelisted):
            return
    except (OSError, TypeError):
        return

    @wraps(original)
    def is_whitelisted(method):
        try:
            return original(method)
        except frappe.PermissionError:
            for key in ("type", "location", "status_code"):
                frappe.local.response.pop(key, None)
            raise

    is_whitelisted._suite_v2_envelope = True
    v2.is_whitelisted = is_whitelisted


def _graft_before_login_trigger() -> None:
    """`LoginManager.login()` runs the `before_login` hooks first (v16). Frappe 15 never fires them, so Suite's
    own (`composition.access.before_login`, which turns a business address into the account that holds it before
    the password is checked) did not run and that address could not sign in. Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    from frappe.auth import LoginManager

    original = LoginManager.login
    if getattr(original, "_suite_before_login", False):
        return
    try:
        if "before_login" in inspect.getsource(original):
            return
    except (OSError, TypeError):
        pass

    @wraps(original)
    def login(self):
        self.run_trigger("before_login")
        return original(self)

    login._suite_before_login = True
    LoginManager.login = login


def _graft_sessions_by_stored_id() -> None:
    """`frappe.sessions.hash_sid(sid)` and `delete_session(sid_hash=...)` (v16, whose `tabSessions` keeps a hash of the
    session id). v15 keeps the id itself, so its stored form is the id: every comparison with `tabSessions.sid` then
    holds on both. What a page is shown of it is another matter: see `suite.api.sessions`. Remove when Frappe is 16."""
    from functools import wraps

    from frappe import sessions

    if hasattr(sessions, "hash_sid"):
        return
    original = sessions.delete_session

    @wraps(original)
    def delete_session(sid=None, user=None, reason="Session Expired", *, sid_hash=None):
        return original(sid=sid_hash or sid, user=user, reason=reason)

    sessions.hash_sid = lambda sid: sid
    sessions.delete_session = delete_session


def shown_session_id(stored: str) -> str:
    """What a page may be given of a row of `tabSessions`. v16 stores a hash, which opens nothing; v15 stores the id that
    opens the session, so the page gets a hash of it. Remove when Frappe is 16, for `stored`."""
    from frappe.sessions import hash_sid
    from frappe.utils.data import sha256_hash

    return sha256_hash(stored) if hash_sid(stored) == stored else stored


def _graft_cache_past_the_local_copy() -> None:
    """`frappe.cache.get_value(key, use_local_cache=False)` (v16): read Redis, not the copy this request kept. A sign-in
    challenge, a booking code or an undo must see what another process has just written. Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    import frappe
    from frappe.utils.redis_wrapper import RedisWrapper

    original = RedisWrapper.get_value
    if "use_local_cache" in inspect.signature(original).parameters:
        return

    @wraps(original)
    def get_value(self, key, generator=None, user=None, expires=False, shared=False, *, use_local_cache=True):
        if not use_local_cache:
            frappe.local.cache.pop(self.make_key(key, user, shared), None)
        return original(self, key, generator=generator, user=user, expires=expires, shared=shared)

    RedisWrapper.get_value = get_value


def _graft_single_value_for_update() -> None:
    """`frappe.db.get_single_value(doctype, fieldname, for_update=True)` (v16): the row is locked until the transaction
    ends, and read past the copy kept in memory. Two people who finish the setup at once must not both do it. Remove when
    Frappe is 16."""
    import inspect
    from functools import wraps

    from frappe.database.database import Database

    original = Database.get_single_value
    if "for_update" in inspect.signature(original).parameters:
        return

    @wraps(original)
    def get_single_value(self, doctype, fieldname, cache=True, *, for_update=False):
        if for_update:
            self.sql(
                "SELECT `value` FROM `tabSingles` WHERE `doctype` = %s AND `field` = %s FOR UPDATE",
                (doctype, fieldname),
            )
        return original(self, doctype, fieldname, cache=cache and not for_update)

    Database.get_single_value = get_single_value


def _graft_throw_permission_error() -> None:
    """`frappe.throw_permission_error()` (v16); v15 has it on `frappe.handler`. Remove when Frappe is 16."""
    import frappe

    if hasattr(frappe, "throw_permission_error"):
        return

    def throw_permission_error():
        from frappe.handler import throw_permission_error as refuse

        refuse()

    frappe.throw_permission_error = throw_permission_error


def _graft_password_reuse() -> None:
    """`frappe.utils.password.is_password_reused(user, password)` (Frappe's `develop`, absent from v15 and from v16.65):
    whether the new password is the one the account already has. Remove when Frappe carries it."""
    import frappe
    from frappe.utils import password

    if hasattr(password, "is_password_reused"):
        return

    def is_password_reused(user: str, new_password: str) -> bool:
        try:
            password.check_password(user, new_password, delete_tracker_cache=False)
        except frappe.AuthenticationError:
            return False
        return True

    password.is_password_reused = is_password_reused


def _graft_file_content_encodings() -> None:
    """`File.get_content(encodings=())` (v16): the bytes of the file, whatever they are. v15 answers a text file as `str`,
    read as strict UTF-8, so writing it back as UTF-8 gives the very same bytes. Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    from frappe.core.doctype.file.file import File

    original = File.get_content
    if "encodings" in inspect.signature(original).parameters:
        return

    @wraps(original)
    def get_content(self, encodings=None):
        content = original(self)
        if encodings is None or isinstance(content, bytes):
            return content
        if encodings:
            raise NotImplementedError("Frappe 15 reads a File as UTF-8 only")
        return content.encode()

    File.get_content = get_content


def _graft_private_file_name() -> None:
    """`frappe.utils.response.send_private_file(path, filename)` (v16): a private file sent under another name than the one
    it has on the disk. The zip of an account's export is sent so, and v15 takes the path alone: every download of an export
    failed. The person's browser saves the file under that name. Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    from frappe.utils import response

    original = response.send_private_file
    if "filename" in inspect.signature(original).parameters:
        return

    @wraps(original)
    def send_private_file(path: str, filename: str | None = None):
        sent = original(path)
        if filename:
            sent.headers.set("Content-Disposition", "attachment", filename=filename)
        return sent

    response.send_private_file = send_private_file


def _graft_list_offset() -> None:
    """`frappe.get_all(…, offset=n)` (v16, whose lists the query engine makes): v15 calls it `limit_start` and refuses the
    other name, so the pages of a person's imports and exports did not open. Remove when Frappe is 16."""
    import inspect
    from functools import wraps

    import frappe

    if "db_query.DatabaseQuery(" not in inspect.getsource(frappe.get_list):
        return
    from frappe.model.db_query import DatabaseQuery

    execute = DatabaseQuery.execute
    if "offset" in inspect.signature(execute).parameters:
        return

    @wraps(execute)
    def execute_from(self, *args, offset: int | None = None, **kwargs):
        if offset is not None:
            kwargs["limit_start"] = offset
        return execute(self, *args, **kwargs)

    DatabaseQuery.execute = execute_from
