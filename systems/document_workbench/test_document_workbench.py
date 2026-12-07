"""Synthetic contract tests mirrored by web/src/app.test.ts."""
import copy
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from systems.document_workbench import app

TEXT = 'Note: 🧾\r\nVendor: Example Goods\r\nInvoice No: INV-1\r\nDate: 2024-02-29\r\nSubtotal: $1,000.10\r\nTax: 0.20\r\nTotal: 1,000.30\r\n'


class WorkbenchTests(unittest.TestCase):
    def state(self, text=TEXT):
        return app.extract(text, 'synthetic.txt')

    def test_fixed_schema_and_exact_unicode_evidence(self):
        state = self.state()
        self.assertEqual(set(state['fields']), set(app.FIELDS))
        self.assertEqual(state['fields']['total']['value'], '1000.30')
        self.assertEqual(app.validate(state), [])
        for field in state['fields'].values():
            for evidence in field['evidence']:
                self.assertEqual(TEXT[evidence['start']:evidence['end']], evidence['snippet'])
        self.assertEqual(state['provenance']['engine'], 'deterministic-regex-v1-not-slm')

    def test_missing_invalid_calendar_and_money(self):
        self.assertIn('missing:vendor', app.validate(self.state('')))
        for date in ['2023-02-29', '2024-04-31', '0000-01-01', '2024-2-01']:
            self.assertIn('invalid:invoice_date', app.validate(self.state(TEXT.replace('2024-02-29', date))))
        for amount in ['1,00.30', '1e3', 'NaN', '-1.00', '1.001', '1.00 junk', '1000000000000.00']:
            self.assertIn('invalid:total', app.validate(self.state(TEXT.replace('1,000.30', amount))))

    def test_conflicts_duplicates_and_arithmetic(self):
        self.assertIn('conflict:total', app.validate(self.state(TEXT + 'Total: 2.00\n')))
        self.assertEqual(app.validate(self.state(TEXT + 'Total: $1000.30\n')), [])
        self.assertIn('mismatch:total', app.validate(self.state(TEXT.replace('1,000.30', '1,000.31'))))
        self.assertIn('missing:vendor', app.validate(self.state(TEXT.replace('Example Goods', ''))))

    def test_correction_keeps_original_evidence_and_audit(self):
        state = self.state(TEXT + 'Total: 2.00\n')
        original = copy.deepcopy(state)
        updated = app.correct(state, 'total', '1000.30', 'Compared with original invoice')
        self.assertEqual(state, original, 'corrections are immutable')
        self.assertEqual(updated['fields']['total']['evidence'], original['fields']['total']['evidence'])
        self.assertEqual(updated['fields']['total']['original_value'], '1000.30')
        self.assertEqual(updated['audit'][0]['reason'], 'Compared with original invoice')
        self.assertNotIn('conflict:total', app.validate(updated))
        updated = app.correct(updated, 'vendor', 'Corrected name', 'Human review')
        self.assertEqual(updated['fields']['vendor']['evidence'][0]['snippet'], 'Example Goods')
        for field, value, reason in [('total', 'NaN', 'bad'), ('unknown', 'x', 'reason'), ('vendor', 'x', '  ')]:
            with self.assertRaises(ValueError):
                app.correct(state, field, value, reason)

    def test_missing_field_correction_has_no_source_evidence(self):
        state = app.correct(self.state(''), 'vendor', '=SUM(A1)', 'Provided by reviewer')
        self.assertEqual(state['fields']['vendor']['evidence'], [])
        self.assertIsNone(state['fields']['vendor']['original_value'])

    def test_import_roundtrip_and_tamper_rejection(self):
        state = app.correct(self.state(), 'vendor', 'Reviewed', 'Checked')
        self.assertEqual(app.import_state(app.export_json(state)), state)
        for path in ['value', 'snippet', 'audit', 'version']:
            bad = copy.deepcopy(state)
            if path == 'value': bad['fields']['total']['value'] = '0.00'
            if path == 'snippet': bad['fields']['vendor']['evidence'][0]['snippet'] = 'fake'
            if path == 'audit': bad['audit'][0]['before'] = 'fake'
            if path == 'version': bad['version'] = 99
            with self.assertRaises(ValueError): app.import_state(json.dumps(bad))
        for data in ['null', '{}', '[1]', '{', 'NaN']:
            with self.assertRaises(ValueError): app.import_state(data)

    def test_exports_complete_json_and_spreadsheet_safe_csv(self):
        state = app.correct(self.state(), 'vendor', '\t=HYPERLINK("bad")', 'CSV test')
        exported = json.loads(app.export_json(state))
        self.assertIn('source', exported)
        self.assertIn('audit', exported)
        rows = list(csv.reader(io.StringIO(app.export_csv(state))))
        self.assertEqual(rows[0], list(app.FIELDS))
        self.assertTrue(rows[1][0].startswith("'="))
        self.assertEqual(rows[1][-1], '1000.30')
        for value in ['=1', '+1', '-1', '@SUM(A1)', '\r=1']:
            fixed = app.correct(self.state(), 'vendor', value, 'CSV test')
            self.assertTrue(list(csv.reader(io.StringIO(app.export_csv(fixed))))[1][0].startswith("'"))

    def test_input_limits(self):
        with self.assertRaises(ValueError): self.state('x' * (app.MAX_TEXT + 1))
        with self.assertRaises(ValueError): app.extract(123)

    def test_cli_import_review_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'invoice.txt').write_text(TEXT)
            def cli(*args):
                return subprocess.run([sys.executable, '-m', 'systems.document_workbench.app', *map(str, args)], capture_output=True, text=True)
            self.assertEqual(cli('extract', root/'invoice.txt', '--output', root/'state.json').returncode, 0)
            review = cli('review', root/'state.json')
            self.assertEqual(review.returncode, 0)
            self.assertIn('1000.30', review.stdout)
            result = cli('correct', root/'state.json', 'vendor', 'Reviewed', '--reason', 'Checked', '--output', root/'reviewed.json')
            self.assertEqual(result.returncode, 0, result.stderr)
            for kind in ['json', 'csv']:
                result = cli('export', root/'reviewed.json', '--format', kind, '--output', root/f'out.{kind}')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((root/f'out.{kind}').exists())
            self.assertNotEqual(cli('correct', root/'state.json', 'total', 'NaN', '--reason', 'bad', '--output', root/'bad.json').returncode, 0)


if __name__ == '__main__':
    unittest.main()

class EvaluationTests(unittest.TestCase):
    def test_synthetic_cases_and_evaluation(self):
        from systems.document_workbench.evaluate import evaluate
        cases = json.loads((Path(app.__file__).parent/'eval/cases.json').read_text())
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            state = app.extract(case['text'])
            self.assertEqual({f: state['fields'][f]['value'] for f in app.FIELDS}, case['fields'], case['id'])
            self.assertEqual(state['errors'], case['errors'], case['id'])
        result = evaluate()
        self.assertEqual(result['field_exact_match'], 1)
        self.assertEqual(result['validation_exact_match'], 1)
        self.assertEqual(result['evidence_slice_accuracy'], 1)

class EdgeTests(unittest.TestCase):
    def test_unicode_separator_blank_label_and_maximum_cents(self):
        text = TEXT.replace('Example Goods', 'Example\u2028Goods')
        state = app.extract(text)
        self.assertEqual(state['fields']['vendor']['value'], 'Example\u2028Goods')
        for e in state['fields']['vendor']['evidence']:
            self.assertEqual(text[e['start']:e['end']], e['snippet'])
        self.assertIsNone(app.extract('Vendor:   \r\n')['fields']['vendor']['value'])
        corrected = app.correct(state, 'total', '999999999999.99', 'Limit check')
        self.assertEqual(corrected['fields']['total']['value'], '999999999999.99')
        corrected = app.correct(corrected, 'total', '1000.30', 'Second check')
        self.assertEqual(len(app.import_state(app.export_json(corrected))['audit']), 2)

class StateSizeTests(unittest.TestCase):
    def test_repeated_unicode_evidence_rejected_before_state_is_returned(self):
        with self.assertRaisesRegex(ValueError, 'State too large'):
            app.extract('Tax:😀\n' * 33333)

    def test_near_limit_export_roundtrips_and_correction_rejects_atomically(self):
        low, high = 1, 33333
        while low + 1 < high:
            count = (low + high) // 2
            try:
                app.extract('Tax:😀\n' * count)
                low = count
            except ValueError:
                high = count
        state = app.extract('Tax:😀\n' * low)
        raw = app.export_json(state)
        self.assertLessEqual(len(raw), app.MAX_STATE)
        self.assertEqual(app.import_state(raw), state)
        with self.assertRaisesRegex(ValueError, 'State too large'):
            app.correct(state, 'vendor', 'Reviewed', '😀' * 1000)
        self.assertEqual(app.export_json(state), raw)
        oversized = dict(state, extra='😀' * app.MAX_STATE)
        with self.assertRaisesRegex(ValueError, 'State too large'):
            app.export_json(oversized)
