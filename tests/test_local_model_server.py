"""Optional model bridge HTTP contract; synthetic generator, no MLX dependency."""
import http.client
from pathlib import Path
import tempfile
import threading
import unittest

from scripts.serve_local_mlx import create_server, validate_model_path


class LocalModelServerTests(unittest.TestCase):
    def test_http_contract_and_bounds(self):
        observed = []
        def generate(messages, limit):
            observed.append((messages, limit))
            return '{"passage_id":"x"}'
        server = create_server("127.0.0.1", 0, "test-model", generate)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
            import json
            payload = {"model": "test-model", "messages": [{"role": "user", "content": "hello"}], "max_tokens": 100, "stream": False}
            connection.request("POST", "/v1/chat/completions", json.dumps(payload), {"Content-Type": "application/json"})
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            choice = json.loads(response.read())["choices"][0]
            self.assertEqual(choice["message"]["content"], '{"passage_id":"x"}')
            self.assertEqual(choice["finish_reason"], "stop")
            self.assertEqual(observed[0][1], 100)
            payload["model"] = "unknown-download-risk"
            connection.request("POST", "/v1/chat/completions", json.dumps(payload))
            response = connection.getresponse()
            self.assertEqual(response.status, 400)
            response.read()
            self.assertEqual(len(observed), 1)
            connection.request("POST", "/v1/chat/completions", b"x"*70000)
            response = connection.getresponse()
            self.assertEqual(response.status, 413)
            response.read()
            connection.close()
        finally:
            server.shutdown(); server.server_close(); thread.join()

    def test_loopback_only_and_existing_local_model(self):
        with self.assertRaises(ValueError):
            create_server("0.0.0.0", 0, "x", lambda *_: "x")
        with self.assertRaises(ValueError):
            validate_model_path("unreviewed/model-id")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with self.assertRaises(ValueError):
                validate_model_path(str(path))
            (path / "config.json").write_text('{}')
            (path / "model.safetensors").write_bytes(b"synthetic")
            self.assertEqual(validate_model_path(str(path)), path.resolve())
