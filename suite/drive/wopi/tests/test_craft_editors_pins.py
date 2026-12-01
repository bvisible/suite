# //// Neoffice — added file (no upstream equivalent). The pins of the four Craft editors of the Drive
# //// (craft_editors.json) are what every site downloads and runs inside a frame of its own origin: each one
# //// must name a release of our own fork whose tag, file and version agree, and carry a full SHA-256.
from __future__ import annotations

import re
from unittest import TestCase

from suite.drive.wopi import craft_install as install

# editor folder -> (our fork, the asset name stem)
EDITORS = {
    "gridcraft": "gridcraft",
    "wordcraft": "wordcraft",
    "deckcraft": "deckcraft",
    "pdfcraft": "pdfcraft",
}


class TestCraftEditorPins(TestCase):
    def setUp(self):
        self.manifest = install.load_manifest()

    def test_the_four_document_editors_are_pinned(self):
        for folder in EDITORS:
            self.assertIn(folder, self.manifest, f"{folder} is not pinned")

    def test_each_pin_is_a_release_of_our_own_fork_whose_tag_file_and_version_agree(self):
        for folder, repo in EDITORS.items():
            entry = self.manifest[folder]
            match = re.fullmatch(r"(\d+\.\d+\.\d+)\+([0-9a-f]{7,40})", entry["version"])
            self.assertTrue(match, f"{folder}: version {entry['version']!r} is not <x.y.z>+<commit>")
            number, commit = match.groups()
            expected = f"https://github.com/bvisible/{repo}/releases/download/web-{number}-{commit}/{repo}-web-{number}.zip"
            self.assertEqual(entry["url"], expected, f"{folder}: the url does not follow its version")
            self.assertTrue(entry["url"].startswith(install.ALLOWED_URL_PREFIX))

    def test_each_pin_carries_a_full_sha256(self):
        for folder in EDITORS:
            self.assertRegex(self.manifest[folder]["sha256"], r"^[0-9a-f]{64}$", f"{folder}: sha256")

    def test_two_editors_never_share_a_hash(self):
        hashes = [entry["sha256"] for entry in self.manifest.values()]
        self.assertEqual(len(hashes), len(set(hashes)), "two editors pin the same archive")
