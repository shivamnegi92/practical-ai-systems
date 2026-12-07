"""Small synthetic rules checks, including deliberately documented failures."""
import argparse
import json
from pathlib import Path

from systems.support_triage.app import run

EVAL_DIR = Path(__file__).parent / 'eval'


def evaluate() -> dict:
    cases = json.loads((EVAL_DIR / 'cases.json').read_text(encoding='utf-8'))
    predictions = [run(case['text']) for case in cases]
    count = len(cases)
    expected = sum(case['intent'] == 'abstain' or case['urgency'] == 'abstain' for case in cases)
    abstained = sum(p['intent'] == 'abstain' or p['urgency'] == 'abstain' for p in predictions)
    caught = sum((c['intent'] == 'abstain' or c['urgency'] == 'abstain') and
                 (p['intent'] == 'abstain' or p['urgency'] == 'abstain')
                 for c, p in zip(cases, predictions))
    def accuracy(fields):
        return round(sum(all(c[k] == p[k] for k in fields) for c, p in zip(cases, predictions)) / count, 4)
    return {'cases': count, 'intent_accuracy': accuracy(['intent']),
            'urgency_accuracy': accuracy(['urgency']), 'joint_accuracy': accuracy(['intent', 'urgency']),
            'expected_abstentions': expected, 'predicted_abstentions': abstained,
            'abstention_recall': round(caught / expected, 4),
            'scope': '14 original synthetic English examples, including two known lexical failures; not a benchmark',
            'failures': [{'text': c['text'], 'expected': {k: c[k] for k in ('intent', 'urgency')},
                          'actual': {k: p[k] for k in ('intent', 'urgency')}}
                         for c, p in zip(cases, predictions) if any(c[k] != p[k] for k in ('intent', 'urgency'))]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write only this system eval/results.json')
    args = parser.parse_args()
    raw = json.dumps(evaluate(), indent=2) + '\n'
    if args.write:
        (EVAL_DIR / 'results.json').write_text(raw, encoding='utf-8')
    print(raw, end='')
