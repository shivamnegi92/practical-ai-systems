"""Real HTTP transport tests using a local synthetic server, not model accuracy tests."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import unittest

from systems.documentation_desk.local_model import LocalModel, select_passage


class LocalModelTests(unittest.TestCase):
    def test_reject_remote_credentials_redirects_and_unspecified_model(self):
        for endpoint in ("https://example.com/v1", "http://127.0.0.1.evil/v1", "http://user:pass@localhost:1/v1", "http://0.0.0.0:1/v1", "http://localhost/v1?x=1"):
            with self.assertRaises(ValueError):
                LocalModel(endpoint, "approved-local-id")
        with self.assertRaises(ValueError):
            LocalModel("http://127.0.0.1:9000/v1", "")
        self.assertEqual(LocalModel("http://localhost:9000/v1", "explicit").url, "http://127.0.0.1:9000/v1/chat/completions")
        for timeout in (float("nan"),float("inf"),True):
            with self.assertRaises(ValueError):
                LocalModel("http://127.0.0.1:9000/v1", "explicit",timeout)

    def test_real_transport_and_strict_selection(self):
        observed = []
        completions = ["stop"]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                observed.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                body = json.dumps({"choices": [{"finish_reason": completions[0], "message": {"role": "assistant", "content": '{"passage_id":"doc#0"}'}}]}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            model = LocalModel(f"http://127.0.0.1:{server.server_port}/v1", "test-only-model")
            hits = [{"id": "doc#0", "text": "Reset links expire in 30 minutes."}]
            self.assertEqual(select_passage(model, "When do reset links expire?", hits), "doc#0")
            self.assertEqual(observed[0]["model"], "test-only-model")
            self.assertEqual(observed[0]["temperature"], 0)
            self.assertFalse(observed[0]["stream"])
            completions[0] = "length"
            self.assertIsNone(select_passage(model,"question",hits))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_invalid_schema_and_unknown_id_fail_closed(self):
        class Response:
            def __init__(self, text):
                self.text = text
            def complete(self, _prompt):
                return self.text
        for text in ('{"passage_id":"invented"}', '{"passage_id":"doc#0","extra":1}', 'not json', '{"passage_id":3}'):
            self.assertIsNone(select_passage(Response(text), "question", [{"id": "doc#0", "text": "evidence"}]))
        self.assertIsNone(select_passage(Response('{"passage_id":null}'), "question", []))

    def test_trickled_body_hits_total_deadline_and_incomplete_rejected(self):
        import time
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                self.send_response(200)
                self.end_headers()
                body = json.dumps({"choices":[{"finish_reason":"length","message":{"role":"assistant","content":'{"passage_id":"doc#0"}'}}]}).encode()
                for byte in body:
                    try:
                        self.wfile.write(bytes([byte])); self.wfile.flush(); time.sleep(.01)
                    except (BrokenPipeError, ConnectionResetError):
                        break
        server = HTTPServer(("127.0.0.1",0), Handler)
        thread = threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            start=time.monotonic()
            with self.assertRaises(ValueError):
                LocalModel(f"http://127.0.0.1:{server.server_port}/v1","test",.05).complete("x")
            self.assertLess(time.monotonic()-start,.3)
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_redirect_not_followed(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", "http://example.com/")
                self.end_headers()
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaises(ValueError):
                LocalModel(f"http://127.0.0.1:{server.server_port}/v1", "test").complete("x")
        finally:
            server.shutdown(); server.server_close(); thread.join()


if __name__ == "__main__":
    unittest.main()
