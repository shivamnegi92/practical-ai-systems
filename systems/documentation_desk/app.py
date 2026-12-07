"""Private Documentation Answer Desk: bounded, extractive local document search.

No network calls, dependencies or hidden model. This is an honest lexical baseline.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import tempfile

MAX_DOCUMENTS = 50
MAX_TEXT = 100_000
MAX_TOTAL = 500_000
MAX_HISTORY = 200
ABSTAIN = "I can't find a sufficiently matching passage in these documents."
STOP = frozenset("a an and are as at be by can do does for from has have how i in is it its much of on or our that the their this to was we what when where which who why will with you your".split())


def tokens(text: str) -> set[str]:
    result = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOP:
            continue
        for suffix in ("ing", "ed", "es", "s"):
            if len(word) > len(suffix) + 2 and word.endswith(suffix):
                word = word[:-len(suffix)]
                break
        result.add(word)
    return result


def parse_documents(raw: str) -> list[dict]:
    if len(raw) > 4_000_000:
        raise ValueError("Import exceeds 4 MB text limit.")
    try:
        value = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError("Import must be a JSON array of {id, text} documents.") from exc
    return validate_documents(value)


def validate_documents(value: object) -> list[dict]:
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_DOCUMENTS:
        raise ValueError("Import between 1 and 50 documents.")
    result, ids = [], set()
    for doc in value:
        if not isinstance(doc, dict) or set(doc) != {"id", "text"}:
            raise ValueError("Each document needs exactly id and text fields.")
        name, text = doc["id"], doc["text"]
        if not isinstance(name, str) or not name.strip() or len(name) > 120 or any(ord(c) < 32 for c in name):
            raise ValueError("Document IDs must be nonempty printable text up to 120 characters.")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            raise ValueError("Each document needs nonempty text up to 100,000 characters.")
        if name in ids:
            raise ValueError(f"Duplicate document ID: {name}")
        ids.add(name)
        result.append({"id": name, "text": text})
    if sum(len(doc["text"]) for doc in result) > MAX_TOTAL:
        raise ValueError("Combined document text exceeds 500,000 characters.")
    return result


def passages(documents: list[dict]) -> list[dict]:
    """Keep offsets in the original text; split into individual evidence sentences."""
    result = []
    for doc in documents:
        for match in re.finditer(r"[^\n.!?]+(?:[.!?]+|(?=\n|$))", doc["text"]):
            raw = match.group()
            text = raw.strip()
            if text and len(text) <= 2_000:
                start = match.start() + len(raw) - len(raw.lstrip())
                result.append({"id": f"{doc['id']}#{start}", "document_id": doc["id"],
                               "start": start, "end": start + len(text), "text": text})
    return result


class Desk:
    def __init__(self, documents: list[dict] | None = None):
        self.documents: list[dict] = []
        self.history: list[dict] = []
        self.revision = 0
        self._passages: list[dict] = []
        if documents is not None:
            self.import_documents(documents)

    def import_documents(self, value: object, replace: bool = False) -> None:
        incoming = validate_documents(value)
        combined = incoming if replace else self.documents + incoming
        validated = validate_documents(combined)
        candidates = passages(validated)
        if len(candidates) > 5_000:
            raise ValueError("Too many sentences; use fewer than 5,000 passages.")
        self.documents = validated
        self._passages = candidates
        self.history = []
        self.revision += 1

    def answer(self, question: str) -> dict:
        if not isinstance(question, str) or not question.strip() or len(question) > 1_000:
            raise ValueError("Ask a nonempty question up to 1,000 characters.")
        query = tokens(question)
        candidates = self._passages
        indexed = [tokens(p["text"]) for p in candidates]
        frequencies = {word: sum(word in bag for bag in indexed) for word in query}
        ranked = []
        for passage, bag in zip(candidates, indexed):
            shared = query & bag
            coverage = len(shared) / len(query) if query else 0
            score = sum(math.log(1 + (len(indexed) + 1) / (frequencies[word] + 1)) for word in shared)
            if shared:
                ranked.append((score, coverage, passage))
        ranked.sort(key=lambda row: (-row[0], row[2]["id"]))
        hits = [{**p, "score": round(score, 6), "coverage": round(coverage, 6)} for score, coverage, p in ranked[:3]]
        accepted = bool(hits and len(query) >= 2 and hits[0]["coverage"] >= 0.8 and len(query & tokens(hits[0]["text"])) >= 2)
        return {"question": question.strip(), "text": hits[0]["text"] if accepted else ABSTAIN,
                "abstained": not accepted, "evidence": hits[:1] if accepted else [],
                "retrieved": hits, "mode": "lexical-extractive-baseline", "revision": self.revision}

    def ask(self, question: str) -> dict:
        result = self.answer(question)
        self.history = (self.history + [result])[-MAX_HISTORY:]
        return result

    def ask_selected(self, question: str, selector, model_id: str) -> dict:
        result = self.answer(question)
        selected = selector(question, result["retrieved"])
        eligible = [hit for hit in result["retrieved"] if hit["id"] == selected and hit["coverage"] >= 0.8]
        result.update({"mode": "local-model-passage-selection", "model": model_id,
                       "selected_id": eligible[0]["id"] if eligible else None,
                       "text": eligible[0]["text"] if eligible else ABSTAIN,
                       "evidence": eligible[:1], "abstained": not bool(eligible)})
        self.history = (self.history + [result])[-MAX_HISTORY:]
        return result

    def to_json(self) -> str:
        return json.dumps({"version": 1, "revision": self.revision, "documents": self.documents,
                           "history": self.history}, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, raw: str) -> Desk:
        if not isinstance(raw, str) or len(raw) > 12_000_000:
            raise ValueError("Saved workspace exceeds size limit.")
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise ValueError("Saved workspace is not valid JSON.") from exc
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("Unsupported workspace version.")
        revision = data.get("revision")
        if type(revision) is not int or revision < 0:
            raise ValueError("Invalid workspace revision.")
        docs = data.get("documents")
        desk = cls(docs) if docs else cls()
        if docs != desk.documents or (docs and revision < 1):
            raise ValueError("Invalid saved documents.")
        desk.revision = revision
        history = data.get("history")
        if not isinstance(history, list) or len(history) > MAX_HISTORY:
            raise ValueError("Invalid saved answer history.")
        for answer in history:
            if not isinstance(answer, dict):
                raise ValueError("Invalid saved answer.")
            if answer.get("mode") == "local-model-passage-selection":
                model = answer.get("model")
                if not isinstance(model, str) or not model.strip() or len(model) > 200:
                    raise ValueError("Invalid saved model ID.")
                expected = desk.ask_selected(answer.get("question"), lambda _q, _h: answer.get("selected_id"), model)
            else:
                expected = desk.answer(answer.get("question"))
            if answer != expected:
                raise ValueError("Saved answer failed evidence verification.")
        desk.history = history
        return desk


def save_state(path: Path, desk: Desk) -> None:
    """Atomic state replacement: preserve the prior workspace on write failure."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(desk.to_json() + "\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("import", help="Import a JSON array of {id,text} documents")
    ingest.add_argument("file", type=Path)
    ingest.add_argument("--replace", action="store_true", help="Replace docs and clear answer history")
    ask = sub.add_parser("ask")
    ask.add_argument("question")
    ask.add_argument("--endpoint", help="Optional loopback OpenAI-compatible /v1 endpoint")
    ask.add_argument("--model", help="Exact already-installed model ID; required with endpoint")
    sub.add_parser("export")
    for command in sub.choices.values():
        command.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.state.exists():
            desk = Desk.from_json(args.state.read_text(encoding="utf-8"))
        elif args.command == "import":
            desk = Desk()
        else:
            raise ValueError("Workspace not found; import documents first.")
        if args.command == "import":
            desk.import_documents(parse_documents(args.file.read_text(encoding="utf-8")), args.replace)
            save_state(args.state, desk)
            print(json.dumps({"documents": len(desk.documents), "revision": desk.revision}))
        elif args.command == "ask":
            if bool(args.endpoint) != bool(args.model):
                raise ValueError("Specify both --endpoint and --model for local model mode.")
            if args.endpoint:
                from .local_model import LocalModel, select_passage
                model = LocalModel(args.endpoint, args.model)
                result = desk.ask_selected(args.question, lambda question, hits: select_passage(model, question, hits), args.model)
            else:
                result = desk.ask(args.question)
            save_state(args.state, desk)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(desk.to_json())
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
