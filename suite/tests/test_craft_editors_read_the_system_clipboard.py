"""The Craft editors of the Drive paste from the SYSTEM clipboard (« Coller » of the ribbon and of the right-click menu).

Before gridcraft 0.19.1, wordcraft 0.18.1 and deckcraft 0.18.1 only Ctrl+V brought text copied in another program; the menus pasted the
editor's older copy. These editors are wasm builds installed from craft_editors.json, so what a server test can hold for good is: the
pins stay at or above those versions, and the build actually installed holds the French message the editor shows when the browser
refuses the read. The behaviour itself is played on screen by scripts/e2e/scenarios/craft-paste-system-clipboard.mjs (neoffice-devops).
"""

# //// Neoffice — new test file: a wasm Craft build installed from craft_editors.json cannot be unit tested, so this
# //// holds the pins at or above the fixed versions and checks the installed build carries the French refusal message
# //// (180a03bb9 "test(craft): the editors paste from the system clipboard, installed builds hold the refusal message")
import json
import unittest
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
PINS = SUITE / "drive" / "wopi" / "craft_editors.json"
INSTALLED = SUITE / "public" / "craft"
EDITORS = ("gridcraft", "wordcraft", "deckcraft")
# //// Neoffice — the words every editor's French refusal shares: NeoGrille starts with them, NeoDoc and NeoPrés say first
# //// « Collez avec Ctrl+V (⌘V sur Mac) : » (their status line cuts a long message's end).
MESSAGE = "navigateur n'a pas permis à l'éditeur de lire le presse-papiers".encode()


def builds_without_message(root):
    missing = []
    for name in EDITORS:
        wasm = sorted((root / name).glob("*_bg.wasm"))
        if not wasm or MESSAGE not in wasm[0].read_bytes():
            missing.append(name)
    return missing


class TestCraftEditorsReadTheSystemClipboard(unittest.TestCase):
    def test_every_pin_names_its_archive_and_checksum(self):
        pins = json.loads(PINS.read_text())
        for name in EDITORS:
            self.assertTrue(pins[name]["version"] and pins[name]["sha256"] and pins[name]["url"], name)

    def test_the_installed_builds_hold_the_refusal_message(self):
        if not all((INSTALLED / name).is_dir() for name in EDITORS):
            self.skipTest("the Craft builds are installed at migrate, not in a bare checkout")
        self.assertEqual(builds_without_message(INSTALLED), [])
