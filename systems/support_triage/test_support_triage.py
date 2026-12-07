import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from systems.support_triage import app


class SupportTriageTests(unittest.TestCase):
    def setUp(self):
        self.ticket = {"id": "T1", "subject": "Invoice question", "body": "refund please"}

    def ready(self):
        self.assertTrue(hasattr(app, "import_tickets"), "atomic ticket importer must exist")
        return app.import_tickets(app.empty_state(), json.dumps([self.ticket]))

    def test_import_and_baseline(self):
        state = self.ready()
        self.assertEqual(state["tickets"][0]["intent"], "billing")
        self.assertEqual(state["tickets"][0]["urgency"], "normal")
        self.assertEqual(state["audit"][0]["action"], "import")
        self.assertEqual(app.run("password reset")['intent'], 'account')

    def test_malformed_duplicates_types_and_bounds_are_atomic(self):
        state = self.ready()
        original = json.dumps(state)
        for payload in ["oops", "{}", '[null]', '[{"id":3}]',
                        json.dumps([self.ticket, self.ticket]),
                        json.dumps([self.ticket]),
                        json.dumps([{**self.ticket, "body": 2}]),
                        json.dumps([{**self.ticket, "subject": "x" * 201}]),
                        " " * 1_048_577]:
            with self.subTest(payload=payload[:70]), self.assertRaises(ValueError):
                app.import_tickets(state, payload)
            self.assertEqual(json.dumps(state), original)

    def test_ambiguity_ood_and_urgency(self):
        self.ready()
        for text in ['refund password', 'hello there', 'not a refund', 'recharge my teleportation device']:
            self.assertEqual(app.run(text)['intent'], 'abstain')
        self.assertEqual(app.run('outage everyone cannot use service')['urgency'], 'high')
        self.assertEqual(app.run('invoice whenever no rush')['urgency'], 'low')
        self.assertEqual(app.run('invoice urgent no rush')['urgency'], 'abstain')

    def test_correction_audit_and_roundtrip(self):
        state = self.ready()
        changed = app.review(state, 'T1', 'account', 'high', 'Customer clarified account lockout')
        self.assertFalse(state['tickets'][0]['reviewed'])
        self.assertTrue(changed['tickets'][0]['reviewed'])
        self.assertEqual(changed['audit'][-1]['before'], {'intent': 'billing', 'urgency': 'normal'})
        self.assertEqual(changed['audit'][-1]['reason'], 'Customer clarified account lockout')
        self.assertEqual(app.restore(app.serialize(changed)), changed)
        for reason in ['', ' ']:
            with self.assertRaises(ValueError):
                app.review(changed, 'T1', 'account', 'high', reason)
        with self.assertRaises(ValueError):
            app.review(changed, 'missing', 'billing', 'normal', 'explanation')
        for raw in ['{}', '{', json.dumps({**changed, 'version': 9}),
                    json.dumps({**changed, 'audit': [{}]})]:
            with self.assertRaises(ValueError):
                app.restore(raw)

    def test_malformed_audit_types_reject_as_validation_errors(self):
        state = self.ready()
        for change in [{'ticket_id': []}, {'action': []}, {'seq': True}, {'reason': None}, {'at': 3}]:
            bad = json.loads(json.dumps(state))
            bad['audit'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                app.restore(json.dumps(bad))

    def test_exports_and_csv_injection(self):
        self.ready()
        for prefix in ['=', '+', '-', '@', '\t=', '\r+', '  =']:
            state = app.import_tickets(app.empty_state(), json.dumps([
                {**self.ticket, 'subject': prefix + 'SUM(1,2)"\nhello'}]))
            rows = list(csv.reader(io.StringIO(app.export_csv(state))))
            self.assertTrue(rows[1][1].startswith("'"))
            self.assertEqual(app.restore(app.serialize(state)), state)

    def test_audit_tampering_and_total_queue_bound(self):
        state = self.ready()
        before = json.dumps(state)
        for patch in [{'intent': 'account'}, {'reviewed': True}, {'prediction': {}}]:
            bad = json.loads(before)
            bad['tickets'][0].update(patch)
            with self.assertRaises(ValueError):
                app.restore(json.dumps(bad))
        with self.assertRaises(ValueError):
            app.import_tickets(state, json.dumps([{**self.ticket, 'id': f'T{i}'} for i in range(501)]))
        self.assertEqual(json.dumps(state), before)

    def test_state_byte_bound_rejects_transactions_atomically(self):
        state = self.ready()
        before = app.serialize(state)
        reason = '\U0001f680' * 500
        changed = app.review(state, 'T1', 'account', 'high', reason)
        exact = len(app.serialize(changed).encode('utf-8'))
        with patch.object(app, 'STATE_BYTES', exact):
            self.assertEqual(app.restore(app.serialize(changed)), changed)
        with patch.object(app, 'STATE_BYTES', exact - 1):
            with self.assertRaisesRegex(ValueError, '8 MiB'):
                app.review(state, 'T1', 'account', 'high', reason)
        self.assertEqual(app.serialize(state), before)
        batch = json.dumps([{**self.ticket, 'id': 'T2', 'body': chr(0) * 4000}])
        with patch.object(app, 'STATE_BYTES', len(before.encode('utf-8'))):
            with self.assertRaisesRegex(ValueError, '8 MiB'):
                app.import_tickets(state, batch)
        self.assertEqual(app.serialize(state), before)
        self.assertEqual(app.restore(before), state)

    def test_cli_import_refuses_source_state_aliases_before_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'tickets.json'
            source.write_text(json.dumps([self.ticket]))
            original = source.read_bytes()
            symbolic, hard = root / 'symbolic.json', root / 'hard.json'
            symbolic.symlink_to(source)
            hard.hardlink_to(source)
            for destination in (source, symbolic, hard):
                result = subprocess.run([sys.executable, str(Path(app.__file__)), '--state', str(destination),
                                         'import', str(source)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('separate', result.stderr)
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(destination.read_bytes(), original)

    def test_cli_complete_workflow(self):
        self.ready()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, state = root / 'tickets.json', root / 'state.json'
            source.write_text(json.dumps([self.ticket]))
            def cli(*args):
                return subprocess.run([sys.executable, str(Path(app.__file__)), '--state', str(state), *args],
                                      capture_output=True, text=True)
            for args in [('import', str(source)), ('classify',),
                         ('review', 'T1', '--intent', 'account', '--urgency', 'high', '--reason', 'Verified'),
                         ('export', '--format', 'json'), ('export', '--format', 'csv')]:
                result = cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(app.restore(state.read_text())['tickets'][0]['intent'], 'account')
            old = state.read_text()
            source.write_text('broken')
            self.assertNotEqual(cli('import', str(source)).returncode, 0)
            self.assertEqual(state.read_text(), old)


if __name__ == '__main__':
    unittest.main()
