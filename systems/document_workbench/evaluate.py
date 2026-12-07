"""Reproducible tiny synthetic checks, not a production benchmark."""
import json
from pathlib import Path

from .app import FIELDS, extract

EVAL_DIR = Path(__file__).parent / 'eval'


def evaluate() -> dict:
    cases = json.loads((EVAL_DIR / 'cases.json').read_text(encoding='utf-8'))
    fields_ok = errors_ok = evidence_ok = evidence_count = 0
    for case in cases:
        state = extract(case['text'])
        fields_ok += sum(state['fields'][f]['value'] == case['fields'][f] for f in FIELDS)
        errors_ok += state['errors'] == case['errors']
        for data in state['fields'].values():
            for evidence in data['evidence']:
                evidence_count += 1
                evidence_ok += case['text'][evidence['start']:evidence['end']] == evidence['snippet']
    return {
        'cases': len(cases),
        'field_exact_match': round(fields_ok / (len(cases) * len(FIELDS)), 4),
        'validation_exact_match': round(errors_ok / len(cases), 4),
        'evidence_slice_accuracy': round(evidence_ok / evidence_count, 4),
        'field_assertions': len(cases) * len(FIELDS),
        'evidence_assertions': evidence_count,
        'scope': '14 hand-authored synthetic fixed-label invoices, including missing and invalid cases; not real-world accuracy',
    }


if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
