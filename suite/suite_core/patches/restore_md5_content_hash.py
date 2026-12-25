# //// Neoffice — added file (no upstream equivalent). Our first Drive (WebDAV) stamped the SHA-256 of each file in
# //// `File.content_hash`, hour after hour, and the word `unreadable` where it found no bytes; that pass left with the
# //// merge of Suite, its values stayed. Frappe and its apps compare that column with an MD5 (`get_content_hash`): the
# //// same document added again was not recognised, and of two rows that share one file, one with each sum, the delete
# //// of either took the file from the other (neoffice-maintenance#3870). Remove once every instance has run it.
"""Give `File.content_hash` its MD5 back, where a file on this site's disk holds a SHA-256 there."""

from __future__ import annotations

import hashlib
import os
import re
import time

import frappe

LEGACY_MARK = "unreadable"
SHA256 = re.compile(r"[0-9a-f]{64}")
PREFIXES = (("/private/files/", ("private", "files")), ("/files/", ("public", "files")))
CHUNK = 1024 * 1024
COMMIT_EVERY = 200
# What `bench migrate` may wait for: a site with more than that to read ends it in the background.
MIGRATE_SECONDS = 60
JOB_SECONDS = 1200


def execute():
    repair(budget=MIGRATE_SECONDS)


def repair(after: str = "", budget: float = JOB_SECONDS) -> dict:
    """Read each such file once and write its MD5 on the rows that name it.

    One query, then one read per file: the rows of a file change together. A file that is not on the disk keeps what it
    has: there is nothing to read. `modified` does not move. Safe to run again.
    """
    deadline = time.monotonic() + budget
    done = {"repaired": 0, "missing": 0, "left": False}
    for count, (url, rows) in enumerate(_rows_by_address(after), start=1):
        if md5 := _md5_of(url):
            for name, legacy in rows:
                frappe.db.sql(
                    "UPDATE `tabFile` SET content_hash = %s WHERE `name` = %s AND content_hash = %s",
                    (md5, name, legacy),
                )
            done["repaired"] += 1
        else:
            done["missing"] += 1
        if count % COMMIT_EVERY == 0:
            frappe.db.commit()
        if time.monotonic() > deadline:
            done["left"] = True
            frappe.enqueue(
                "suite.suite_core.patches.restore_md5_content_hash.repair",
                queue="long",
                timeout=JOB_SECONDS + 300,
                enqueue_after_commit=True,
                after=url,
            )
            break
    frappe.db.commit()
    print(
        f"suite: MD5 given back to {done['repaired']} files, {done['missing']} not on the disk, left as they were"
    )
    return done


def _rows_by_address(after: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """The rows that hold one of the old values, by the address of their file. Compared here and not in SQL, where two
    addresses that differ by a capital are the same."""
    found: dict[str, list[tuple[str, str]]] = {}
    for name, url, legacy in frappe.db.sql(
        """SELECT `name`, file_url, content_hash FROM `tabFile`
        WHERE is_folder = 0 AND (CHAR_LENGTH(content_hash) = 64 OR content_hash = %s)""",
        (LEGACY_MARK,),
    ):
        if url and url > after and (legacy == LEGACY_MARK or SHA256.fullmatch(legacy)):
            found.setdefault(url, []).append((name, legacy))
    return sorted(found.items())


def _md5_of(url: str) -> str | None:
    """The MD5 of the file at that address, or None when this site's disk does not have it."""
    for prefix, folder in PREFIXES:
        if url.startswith(prefix):
            root = os.path.realpath(frappe.get_site_path(*folder))
            path = os.path.realpath(os.path.join(root, url[len(prefix) :]))
            break
    else:
        return None
    if not path.startswith(root + os.sep):
        return None
    digest = hashlib.md5(usedforsecurity=False)
    try:
        with open(path, "rb") as handle:
            while block := handle.read(CHUNK):
                digest.update(block)
    except OSError:
        return None
    return digest.hexdigest()
