"""Reproducible synthetic workflow evaluation, not a model benchmark."""
import json
from pathlib import Path
from systems.documentation_desk.app import Desk

SAMPLE = [
    {"id": "billing.md", "text": "The Pro subscription costs $8 per month.\n\nAnnual subscriptions receive a 20 percent discount."},
    {"id": "accounts.md", "text": "Password reset links expire after 30 minutes."},
]


def evaluate() -> dict:
    cases = json.loads((Path(__file__).parent / "eval/cases.json").read_text())
    desk = Desk(SAMPLE)
    correct = evidence_correct = 0
    for case in cases:
        answer = desk.ask(case["question"])
        correct += answer["abstained"] == case["abstained"] and case["contains"] in answer["text"]
        evidence_correct += all(next(d["text"] for d in SAMPLE if d["id"] == e["document_id"])[e["start"]:e["end"]] == e["text"] for e in answer["evidence"])
    return {"cases": len(cases), "workflow_accuracy": correct / len(cases),
            "source_offset_integrity": evidence_correct / len(cases),
            "scope": "Eight authored synthetic cases, lexical/extractive baseline only; offset integrity is not factual support."}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
