# //// Neoffice — added file (no upstream equivalent)

"""Each visible field the suite adds to another document (`**/custom/*.json`) has its label and its help in the translation template.

Frappe's extractor reads these files, so nothing has to be written twice; but a template that is not made again after a field is added
keeps the words from the translators, and the desk shows them in English. Make it again, or add the two entries by hand.
"""

import ast
import json
import re
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


class TestFieldLabelsReachTheTranslators(unittest.TestCase):
    def test_every_label_and_help_of_a_field_is_in_the_template(self):
        written = re.findall(
            r'^msgid (".+")$', (APP / "locale" / "main.pot").read_text(encoding="utf-8"), re.M
        )
        known = {ast.literal_eval(text) for text in written}
        fields = [
            field
            for path in APP.glob("**/custom/*.json")
            for field in json.loads(path.read_text(encoding="utf-8")).get("custom_fields") or ()
            if not field.get("hidden")
        ]
        texts = {field.get(key): field["fieldname"] for field in fields for key in ("label", "description")}

        self.assertIn("suite_drive_bytes", texts.values())
        self.assertEqual({text: name for text, name in texts.items() if text and text not in known}, {})
