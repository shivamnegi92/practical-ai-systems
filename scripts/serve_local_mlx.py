"""Optional development-only loopback MLX bridge; never downloads model weights.

Run with an environment already containing mlx-lm. Core apps remain stdlib-only.
Single-threaded generation avoids a thread/Metal-stream failure observed in the
installed mlx-lm server. Not a production server, authentication or sandbox.
"""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path


def validate_model_path(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir() or not (path / "config.json").is_file() or not list(path.glob("*.safetensors")):
        raise ValueError("Model must be an existing local directory with config.json and safetensors; Hub IDs are not accepted.")
    return path


def create_server(host: str, port: int, model_id: str, generate) -> HTTPServer:
    if host != "127.0.0.1":
        raise ValueError("This development server binds only to 127.0.0.1.")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Never log document content or prompts.

        def send_json(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            if self.path != "/v1/models":
                self.send_json(404, {"error": "Unknown route"})
            else:
                self.send_json(200, {"object": "list", "data": [{"id": model_id, "object": "model"}]})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.send_json(404, {"error": "Unknown route"})
                return
            if self.headers.get("Origin"):
                self.send_json(403, {"error": "Browser cross-origin requests are not supported"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65_536:
                    self.send_json(413, {"error": "Request must be 1–65536 bytes"})
                    return
                self.connection.settimeout(10)
                data = json.loads(self.rfile.read(length))
                if data.get("model") != model_id or data.get("stream", False) is not False:
                    raise ValueError("Exact configured model and non-streaming requests required")
                limit = data.get("max_tokens", 256)
                if type(limit) is not int or not 1 <= limit <= 512:
                    raise ValueError("max_tokens must be 1–512")
                messages = data.get("messages")
                if not isinstance(messages, list) or not 1 <= len(messages) <= 10:
                    raise ValueError("Invalid messages")
                for message in messages:
                    if (not isinstance(message, dict) or message.get("role") not in {"system", "user", "assistant"}
                            or not isinstance(message.get("content"), str)):
                        raise ValueError("Invalid message")
                if sum(len(m["content"]) for m in messages) > 24_000:
                    raise ValueError("Prompt exceeds 24000 characters")
                content = generate(messages, limit)
                if not isinstance(content, str) or len(content) > 32_000:
                    raise ValueError("Invalid generation output")
                self.send_json(200, {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}], "model": model_id})
            except (ValueError, TypeError, KeyError, AttributeError, OSError):
                self.send_json(400, {"error": "Invalid request or generation failed"})
            except Exception:
                self.send_json(503, {"error": "Local inference unavailable"})

    return HTTPServer((host, port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path", required=True)
    parser.add_argument("--model-id", required=True, help="Explicit server-local alias, no automatic model selection")
    parser.add_argument("--port", type=int, default=8187)
    args = parser.parse_args()
    try:
        path = validate_model_path(args.model_path)
        if not args.model_id.strip() or len(args.model_id) > 200:
            raise ValueError("Choose a nonempty model alias up to 200 characters")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        from mlx_lm import generate, load
        from mlx_lm.sample_utils import make_sampler
        model, tokenizer = load(str(path), tokenizer_config={"trust_remote_code": False})
        def complete(messages, limit):
            prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            output = generate(model, tokenizer, prompt=prompt, max_tokens=limit, sampler=make_sampler(temp=0), verbose=False)
            if len(tokenizer.encode(output, add_special_tokens=False)) >= limit:
                raise ValueError("Generation reached its token budget; do not present it as complete")
            return output
        server = create_server("127.0.0.1", args.port, args.model_id, complete)
        print(f"Development-only local inference: http://127.0.0.1:{args.port}/v1 ; model alias {args.model_id}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
