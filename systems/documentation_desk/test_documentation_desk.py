"""Offline product contracts; no model or network required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from systems.documentation_desk.app import Desk, parse_documents

DOCS = [
    {"id": "billing.md", "text": "The Pro subscription costs $8 per month.\n\nAnnual subscriptions receive a 20 percent discount."},
    {"id": "accounts.md", "text": "Password reset links expire after 30 minutes."},
]


class DocumentationDeskTests(unittest.TestCase):
    def test_import_ask_evidence_and_history_roundtrip(self):
        desk = Desk()
        desk.import_documents(DOCS)
        result = desk.ask("How much does the Pro subscription cost?")
        self.assertFalse(result["abstained"])
        self.assertIn("$8", result["text"])
        evidence = result["evidence"][0]
        source = DOCS[0]["text"]
        self.assertEqual(source[evidence["start"]:evidence["end"]], evidence["text"])
        restored = Desk.from_json(desk.to_json())
        self.assertEqual(restored.history, desk.history)
        self.assertEqual(restored.documents, desk.documents)

    def test_unknown_empty_and_keyword_only_questions_abstain(self):
        desk = Desk(DOCS)
        self.assertTrue(desk.ask("Does it support interstellar teleportation?")["abstained"])
        self.assertTrue(desk.ask("the and a")["abstained"])
        with self.assertRaises(ValueError):
            desk.ask("")

    def test_sentence_coverage_not_paragraph_bag_of_words(self):
        desk = Desk([{"id": "mixed", "text": "Pro subscription exists. Dinosaur migration costs $99."}])
        self.assertTrue(desk.ask("What does Pro subscription migration cost?")["abstained"])

    def test_import_is_atomic_duplicate_and_limits(self):
        desk = Desk(DOCS)
        before = desk.to_json()
        for bad in ([DOCS[0], DOCS[0]], [{"id": "x", "text": ""}], [{"id": "x", "text": 3}], {"text": "x"}):
            with self.assertRaises(ValueError):
                desk.import_documents(bad)
            self.assertEqual(before, desk.to_json())
        with self.assertRaises(ValueError):
            desk.import_documents([DOCS[0]])
        with self.assertRaises(ValueError):
            parse_documents("not json")

    def test_replacement_clears_history_and_records_revision(self):
        desk = Desk(DOCS)
        desk.ask("When do password reset links expire?")
        desk.import_documents([{"id": "new", "text": "Support opens at nine."}], replace=True)
        self.assertEqual(desk.history, [])
        self.assertEqual(desk.revision, 2)

    def test_state_is_recomputed_and_corrupt_history_rejected(self):
        desk = Desk(DOCS)
        desk.ask("When do password reset links expire?")
        data = json.loads(desk.to_json())
        data["history"][0]["text"] = "fabricated"
        with self.assertRaises(ValueError):
            Desk.from_json(json.dumps(data))
        with self.assertRaises(ValueError):
            Desk.from_json('{"version":999}')

    def test_unpunctuated_lines_and_non_bmp_evidence_roundtrip(self):
        desk = Desk([{"id": "unicode", "text": "\U0001f600\nPassword reset links expire after 30 minutes\nSupport opens daily"}])
        answer = desk.ask("When do password reset links expire?")
        self.assertFalse(answer["abstained"])
        evidence = answer["evidence"][0]
        self.assertEqual(evidence["start"], 2)
        self.assertEqual(Desk.from_json(desk.to_json()).history, desk.history)

    def test_html_is_plain_text_and_history_is_bounded(self):
        desk = Desk([{"id": "__proto__", "text": "<script>alert(1)</script> Password reset links expire after 30 minutes."}])
        for _ in range(205):
            desk.ask("When do password reset links expire?")
        self.assertEqual(len(desk.history), 200)
        self.assertIn("<script>", desk.documents[0]["text"])

    def test_model_selection_is_bounded_and_roundtrips_without_model(self):
        desk = Desk(DOCS)
        answer = desk.ask_selected("When do password reset links expire?", lambda question, hits: hits[0]["id"], "synthetic-selector")
        self.assertFalse(answer["abstained"])
        self.assertEqual(answer["mode"], "local-model-passage-selection")
        self.assertEqual(Desk.from_json(desk.to_json()).history, desk.history)
        answer = desk.ask_selected("When do password reset links expire?", lambda question, hits: "made-up", "synthetic-selector")
        self.assertTrue(answer["abstained"])

    def test_cli_import_ask_export(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, state = root / "docs.json", root / "state.json"
            source.write_text(json.dumps(DOCS))
            base = [sys.executable, "-m", "systems.documentation_desk.app"]
            for args in (["import", str(source), "--state", str(state)],
                         ["ask", "When do password reset links expire?", "--state", str(state)],
                         ["export", "--state", str(state)]):
                result = subprocess.run(base + args, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["history"]), 1)
            result = subprocess.run(base + ["ask", "x", "--state", str(root / "missing")], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
