"""Real loopback HTTP transport tests; no model or external network required."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from systems.support_triage import app

MODULE = Path(__file__).with_name('local_model.py')


@contextmanager
def endpoint(content=None, status=200, delay=0, raw=None, content_length=False):
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            requests.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            time.sleep(delay)
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            if status == 302:
                self.send_header('Location', '/redirect-target')
            payload = raw if raw is not None else json.dumps({'choices': [{'finish_reason': 'stop', 'message': {
                'role': 'assistant', 'content': content}}]}).encode()
            if content_length:
                self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/v1', requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class LocalModelTests(unittest.TestCase):
    def api(self):
        self.assertTrue(MODULE.exists(), 'optional local_model adapter must exist')
        spec = importlib.util.spec_from_file_location('triage_local_model', MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_actual_http_and_proxy_environment_are_isolated(self):
        model = self.api()
        with endpoint('{"intent":"billing","urgency":"normal"}') as (url, requests):
            previous = os.environ.get('http_proxy')
            os.environ['http_proxy'] = 'http://127.0.0.1:1'
            try:
                proposal = model.classify('Refund please', url, 'explicit-local-model', timeout=2)
            finally:
                if previous is None:
                    os.environ.pop('http_proxy', None)
                else:
                    os.environ['http_proxy'] = previous
            self.assertEqual(proposal['intent'], 'billing')
            self.assertEqual(proposal['status'], 'valid')
            self.assertTrue(proposal['requires_review'])
            self.assertEqual(requests[0][0], '/v1/chat/completions')
            self.assertEqual(requests[0][1]['model'], 'explicit-local-model')
            self.assertLessEqual(requests[0][1]['max_tokens'], 128)
            self.assertFalse(requests[0][1]['stream'])

    def test_http_content_length_response(self):
        model = self.api()
        with endpoint('{"intent":"billing","urgency":"normal"}', content_length=True) as (url, _):
            self.assertEqual(model.classify('refund', url, 'test-model')['status'], 'valid')

    def test_strict_response_schema_enums_and_bounds(self):
        model = self.api()
        bad = ['not json', '```json\n{"intent":"billing","urgency":"normal"}\n```',
               '{"intent":"sales","urgency":"normal"}', '{"intent":"billing","urgency":3}',
               '{"intent":"billing","urgency":"normal","reason":"hello"}',
               '{"intent":"billing","intent":"account","urgency":"normal"}', 'null']
        for value in bad:
            with self.subTest(value=value), endpoint(value) as (url, _):
                result = model.classify('refund', url, 'test-model')
                self.assertEqual((result['intent'], result['urgency']), ('abstain', 'abstain'))
                self.assertEqual(result['status'], 'invalid')
        for raw in [b'{' , b'x' * 16385, json.dumps({'choices': []}).encode(),
                    json.dumps({'choices': [{'finish_reason':'stop', 'message':{'role':'assistant', 'content':'{}', 'tool_calls':[{}]}}]}).encode(),
                    json.dumps({'choices': [{'finish_reason':'length', 'message':{'content':'{}'}}]}).encode()]:
            with endpoint(raw=raw) as (url, _):
                self.assertNotEqual(model.classify('refund', url, 'test-model')['status'], 'valid')

    def test_redirect_timeout_and_bad_endpoints(self):
        model = self.api()
        with endpoint(status=302) as (url, requests):
            self.assertEqual(model.classify('refund', url, 'test-model')['status'], 'error')
            self.assertEqual(len(requests), 1)
        with endpoint(delay=.2) as (url, _):
            start = time.monotonic()
            self.assertEqual(model.classify('refund', url, 'test-model', timeout=.05)['status'], 'error')
            self.assertLess(time.monotonic() - start, .18)
        for url in ['https://127.0.0.1:8187/v1', 'http://example.com:80/v1',
                    'http://127.0.0.2:80/v1', 'http://127.0.0.1/v1', 'http://user@localhost:80/v1',
                    'http://localhost:80/v1?x=1', 'http://localhost:80/v1#x', 'http://localhost:80/other']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                model.classify('refund', url, 'explicit')
        for host in ['127.0.0.1', 'localhost', '[::1]']:
            self.assertIsNotNone(model.validate_endpoint(f'http://{host}:12345/v1'))
        for text, identifier, timeout in [('x'*4202, 'id', 1), ('refund', '', 1), ('refund', 'id', 31), ('refund', 'id', float('nan'))]:
            with self.assertRaises(ValueError):
                model.classify(text, 'http://127.0.0.1:12345/v1', identifier, timeout)

    def test_cli_records_sidecar_never_rewrites_reviewed_state(self):
        self.api()
        ticket = {'id':'S1', 'subject':'Refund', 'body':'Invoice'}
        state = app.review(app.import_tickets(app.empty_state(), json.dumps([ticket])), 'S1', 'account', 'high', 'Verified')
        with tempfile.TemporaryDirectory() as directory, endpoint('{"intent":"billing","urgency":"normal"}') as (url, _):
            root = Path(directory)
            path, proposals = root/'state.json', root/'proposals.json'
            path.write_text(app.serialize(state))
            original = path.read_bytes()
            command = [sys.executable, str(Path(app.__file__)), '--state', str(path), 'model-classify', 'S1',
                       '--endpoint', url, '--model', 'explicit-test-model', '--proposals', str(proposals)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(path.read_bytes(), original)
            log = json.loads(proposals.read_text())
            self.assertEqual(len(log['proposals']), 2)
            self.assertEqual(log['proposals'][1]['seq'], 2)
            self.assertEqual(log['proposals'][0]['ticket_id'], 'S1')
            self.assertEqual(len(log['proposals'][0]['input_sha256']), 64)
            proposals.write_text('{}')
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(proposals.read_text(), '{}')
            alias_command = command[:-1] + [str(path)]
            self.assertNotEqual(subprocess.run(alias_command, capture_output=True).returncode, 0)
            self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
