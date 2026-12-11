# //// Neoffice — added file (no upstream equivalent). The Drive's Office editors are
# //// ours and so are the defects fixed on 2026-09-04; each test below pins one of
# //// them, so a later merge that drops a guard fails here instead of in production.
from __future__ import annotations

import hashlib
import os
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from suite import drive
from suite.drive.webdav.properties import compute_etag
from suite.drive.webdav.tests.utils import drop_nodes, file_node, folder_node, personal_dav_root
from suite.drive.wopi import endpoints
from suite.drive.wopi.editor import create_office_file
from suite.drive.wopi.token import generate_wopi_token, get_wopi_secret, validate_wopi_token
from suite.tests.utils import ensure_user

OWNER = "wopi-owner@example.com"
INTRUDER = "wopi-intruder@example.com"


def _office_file(owner: str, folder: str):
    """A .docx file node owned by `owner`, with real bytes behind it."""
    return file_node(owner, folder, f"{frappe.generate_hash(length=8)}.docx", b"DOCX")


class TestCreateOfficeFilePermission(IntegrationTestCase):
    """create_office_file() stores through the Drive's own call, so the Drive's check on `parent` is the only thing
    between a signed-in user and anybody else's folder."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_user(OWNER)
        ensure_user(INTRUDER)
        cls.home = personal_dav_root(OWNER)

    def setUp(self):
        self.folder = folder_node(OWNER, self.home, frappe.generate_hash(length=8))

    def _children(self) -> list[str]:
        return frappe.get_all("Drive Node", filters={"parent_node": self.folder}, pluck="name")

    def test_another_user_cannot_create_in_my_folder(self):
        with self.set_user(INTRUDER):
            with self.assertRaises(drive.DriveError):
                create_office_file("docx", "intruder", parent=self.folder)

        self.assertEqual(self._children(), [], "the refusal must happen before anything is stored")

    def test_a_file_that_is_not_a_folder_cannot_be_a_parent(self):
        document = _office_file(OWNER, self.folder)
        with self.set_user(OWNER):
            with self.assertRaises(drive.DriveError):
                create_office_file("docx", "wrong parent", parent=document.name)

    def test_a_parent_that_does_not_exist_is_refused(self):
        with self.set_user(OWNER):
            with self.assertRaises(drive.DriveNotFound):
                create_office_file("docx", "nowhere", parent="does-not-exist")

    def test_owner_can_still_create_in_their_own_folder(self):
        """The positive control: the guard refuses the intruder, not everybody."""
        with self.set_user(OWNER):
            result = create_office_file("docx", "mine", parent=self.folder)
        self.addCleanup(drop_nodes, [result["file_id"]])

        self.assertEqual(result["file_name"], "mine.docx")
        self.assertEqual(frappe.db.get_value("Drive Node", result["file_id"], "parent_node"), self.folder)

    def test_without_a_parent_the_document_lands_in_the_callers_own_drive(self):
        with self.set_user(OWNER):
            result = create_office_file("xlsx", "ledger")
        self.addCleanup(drop_nodes, [result["file_id"]])

        self.assertEqual(frappe.db.get_value("Drive Node", result["file_id"], "parent_node"), self.home)


class TestWopiSigningSecret(IntegrationTestCase):
    """A secret invented per request cannot verify the token it signed."""

    def test_the_secret_is_the_same_from_one_call_to_the_next(self):
        self.assertEqual(get_wopi_secret(), get_wopi_secret())

    def test_a_token_signed_now_validates_now(self):
        token = generate_wopi_token("some-file-id", user=OWNER, can_write=True)
        payload = validate_wopi_token(token["access_token"])

        self.assertEqual(payload["file_id"], "some-file-id")
        self.assertEqual(payload["user_id"], OWNER)
        self.assertTrue(payload["can_write"])

    def test_a_missing_secret_is_reported_not_invented(self):
        """Before the fix this returned a fresh random value on every call."""
        with patch(
            "suite.drive.wopi.token.get_wopi_settings",
            return_value={"enabled": True, "jwt_secret": None, "jwt_expiry_hours": 4},
        ):
            with self.assertRaises(frappe.ValidationError):
                get_wopi_secret()


class TestWopiTokenExpiry(IntegrationTestCase):
    """`access_token_ttl` is what the editor believes; `exp` is what we enforce."""

    def _force_timezone(self, name: str) -> None:
        previous = os.environ.get("TZ")

        def restore():
            if previous is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = previous
            time.tzset()

        self.addCleanup(restore)
        os.environ["TZ"] = name
        time.tzset()

    def test_the_ttl_and_the_signed_expiry_agree_off_utc(self):
        """datetime.utcnow() is naive, so .timestamp() read it as LOCAL time and the
        ttl handed to the editor was off by the server's UTC offset. Forcing a
        non-UTC zone is the only way to see it: the fleet's servers run on UTC."""
        self._force_timezone("Europe/Zurich")

        token = generate_wopi_token("some-file-id", user=OWNER)
        payload = validate_wopi_token(token["access_token"])

        self.assertEqual(token["access_token_ttl"] // 1000, payload["exp"])

    def test_the_expiry_is_the_configured_number_of_hours_away(self):
        with patch(
            "suite.drive.wopi.token.get_wopi_settings",
            return_value={"enabled": True, "jwt_secret": get_wopi_secret(), "jwt_expiry_hours": 3},
        ):
            token = generate_wopi_token("some-file-id", user=OWNER)

        payload = validate_wopi_token(token["access_token"])
        expected = datetime.now(UTC) + timedelta(hours=3)
        self.assertAlmostEqual(payload["exp"], int(expected.timestamp()), delta=5)


class TestWopiEndpointsRecheckPermission(IntegrationTestCase):
    """A WOPI token freezes `can_write` for hours. Revocation has to bite before it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_user(OWNER)
        ensure_user(INTRUDER)
        cls.home = personal_dav_root(OWNER)

    def setUp(self):
        self.folder = folder_node(OWNER, self.home, frappe.generate_hash(length=8))
        self.file = _office_file(OWNER, self.folder)
        # a save commits, so the nodes are removed by hand
        self.addCleanup(lambda: drop_nodes([self.file.name, self.folder]))

    def _request(self, token: str, method: str = "GET", data: bytes = b""):
        """An editor calls in with no session: the token is the whole identity."""
        builder = EnvironBuilder(
            path=f"/wopi/files/{self.file.name}",
            method=method,
            headers={"X-WOPI-Access-Token": token},
            data=data,
        )
        frappe.local.request = Request(builder.get_environ())

    def _grant(self, user: str, role: int) -> None:
        frappe.get_doc(
            {"doctype": "Drive Grant", "node": self.file.name, "principal": user, "role": role}
        ).insert(ignore_permissions=True)

    def _bytes(self) -> bytes:
        with self.set_user(OWNER):
            stream, _mime = drive.read_file(self.file.name)
            return stream.read()

    def test_get_file_refuses_a_token_whose_user_lost_read(self):
        token = generate_wopi_token(self.file.name, user=INTRUDER, can_write=False)
        self._request(token["access_token"])

        with self.assertRaises(frappe.PermissionError):
            endpoints.get_file(self.file.name)

    def test_put_file_refuses_a_token_whose_user_lost_write(self):
        """The token still says can_write; the share behind it only reads."""
        self._grant(INTRUDER, drive.READ)
        token = generate_wopi_token(self.file.name, user=INTRUDER, can_write=True)
        self._request(token["access_token"], method="POST", data=b"NEW BYTES")

        with self.assertRaises(frappe.PermissionError):
            endpoints.put_file(self.file.name)

        self.assertEqual(self._bytes(), b"DOCX", "the refusal must precede the write")

    def test_the_owner_still_reads_and_writes(self):
        """The positive control: re-checking must not break the normal session."""
        token = generate_wopi_token(self.file.name, user=OWNER, can_write=True)

        self._request(token["access_token"])
        endpoints.get_file(self.file.name)
        self.assertEqual(frappe.response.filecontent, b"DOCX")

        self._request(token["access_token"], method="POST", data=b"NEW BYTES")
        endpoints.put_file(self.file.name)

        self.assertEqual(self._bytes(), b"NEW BYTES")

    def test_a_save_keeps_the_old_head_as_a_version(self):
        """The Drive's own update keeps what the save replaced: an editor save is as recoverable as a WebDAV PUT."""
        token = generate_wopi_token(self.file.name, user=OWNER, can_write=True)
        self._request(token["access_token"], method="POST", data=b"NEW BYTES")
        endpoints.put_file(self.file.name)

        with self.set_user(OWNER):
            kept = [
                drive.read_version(self.file.name, row["seq"]).read()
                for row in drive.list_versions(self.file.name)["rows"]
            ]
        self.assertIn(b"DOCX", kept)

    def test_a_saved_document_carries_the_checksum_of_the_bytes_it_now_holds(self):
        """The WebDAV's ETag and `oc:checksums` are the blob's checksum: after a save they must not be the old ones."""
        fields = ["name", "blob", "size", "content_modified", "modified"]
        before = frappe.db.get_value("Drive Node", self.file.name, fields, as_dict=True)
        self.assertEqual(compute_etag(before), f'"{hashlib.sha256(b"DOCX").hexdigest()}"')

        token = generate_wopi_token(self.file.name, user=OWNER, can_write=True)
        self._request(token["access_token"], method="POST", data=b"NEW BYTES")
        endpoints.put_file(self.file.name)

        after = frappe.db.get_value("Drive Node", self.file.name, fields, as_dict=True)
        self.assertEqual(compute_etag(after), f'"{hashlib.sha256(b"NEW BYTES").hexdigest()}"')
        self.assertNotEqual(compute_etag(after), compute_etag(before))
