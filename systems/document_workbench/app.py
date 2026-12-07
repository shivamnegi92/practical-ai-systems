"""Offline fixed-schema invoice extraction and human review; not an SLM."""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import date
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile

FIELDS = ('vendor', 'invoice_number', 'invoice_date', 'subtotal', 'tax', 'total')
MONEY_FIELDS = ('subtotal', 'tax', 'total')
MAX_TEXT = 200_000
MAX_STATE = 4_000_000
ENGINE = 'deterministic-regex-v1-not-slm'
LABELS = {
    'vendor': r'Vendor', 'invoice_number': r'Invoice(?:[ \t]+(?:No\.?|Number))?',
    'invoice_date': r'Date', 'subtotal': r'Subtotal', 'tax': r'Tax', 'total': r'Total',
}
MONEY = re.compile(r'\$?[ \t]*(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})\.[0-9]{2}')


def trim(value: str) -> str:
    return value.strip(' \t\r\n')


def normalize(field: str, raw: str) -> str:
    value = trim(raw)
    if field in MONEY_FIELDS:
        if not MONEY.fullmatch(value):
            raise ValueError(f'invalid:{field}')
        number = Decimal(value.replace('$', '').replace(',', '').strip())
        if number > Decimal('999999999999.99'):
            raise ValueError(f'invalid:{field}')
        return format(number, '.2f')
    if field == 'invoice_date':
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
            raise ValueError('invalid:invoice_date')
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError('invalid:invoice_date') from exc
    if not value or len(value) > 500 or any(ord(c) < 32 for c in value):
        raise ValueError(f'invalid:{field}')
    return value


def candidate(field: str, raw: str) -> str:
    try:
        return normalize(field, raw)
    except ValueError:
        return raw


def extract(text: str, name: str = 'pasted.txt') -> dict:
    """Offsets count Unicode code points, end-exclusive, in unmodified source."""
    if not isinstance(text, str) or len(text) > MAX_TEXT:
        raise ValueError(f'Input must be text of at most {MAX_TEXT} code points')
    if not isinstance(name, str) or not name or len(name) > 500:
        raise ValueError('Invalid source name')
    fields = {}
    for field, label in LABELS.items():
        evidence = []
        offset = 0
        pattern = re.compile(r'^[ \t]*' + label + r':[ \t]*(.*?)[ \t\r]*$', re.I)
        for line in text.split('\n'):
            match = pattern.fullmatch(line)
            if match and match.group(1):
                snippet = match.group(1)
                evidence.append({'start': offset + match.start(1),
                                 'end': offset + match.end(1), 'snippet': snippet})
            offset += len(line) + 1
        value = candidate(field, evidence[0]['snippet']) if evidence else None
        fields[field] = {'value': value, 'original_value': value,
                         'evidence': evidence, 'corrected': False}
    state = {'version': 1, 'schema': 'invoice-v1',
             'provenance': {'engine': ENGINE, 'offset_unit': 'unicode-code-points'},
             'source': {'name': name, 'text': text}, 'fields': fields, 'audit': []}
    state['errors'] = validate(state)
    export_json(state)  # Reject evidence expansion before publishing a new state.
    return state


def validate(state: dict) -> list[str]:
    errors = []
    valid_money = {}
    for field in FIELDS:
        data = state['fields'][field]
        value = data['value']
        if value is None:
            errors.append(f'missing:{field}')
        else:
            try:
                normalized = normalize(field, value)
                if field in MONEY_FIELDS:
                    valid_money[field] = Decimal(normalized)
            except ValueError:
                errors.append(f'invalid:{field}')
        values = {candidate(field, e['snippet']) for e in data['evidence']}
        if len(values) > 1 and not data['corrected']:
            errors.append(f'conflict:{field}')
    if len(valid_money) == 3 and valid_money['subtotal'] + valid_money['tax'] != valid_money['total']:
        errors.append('mismatch:total')
    return errors


def correct(state: dict, field: str, value: str, reason: str) -> dict:
    if field not in FIELDS or not isinstance(value, str):
        raise ValueError('Unknown field or non-text correction')
    if not isinstance(reason, str) or not trim(reason) or len(reason) > 1000:
        raise ValueError('A correction reason (1–1000 characters) is required')
    if len(state['audit']) >= 1000:
        raise ValueError('Audit limit reached')
    normalized = normalize(field, value)
    result = copy.deepcopy(state)
    data = result['fields'][field]
    result['audit'].append({'sequence': len(result['audit']) + 1, 'field': field,
                            'before': data['value'], 'after': normalized, 'reason': trim(reason)})
    data['value'] = normalized
    data['corrected'] = True
    result['errors'] = validate(result)
    export_json(result)  # Transactional: original state remains untouched on size failure.
    return result


def import_state(raw: str) -> dict:
    """Re-extract source and replay edits; reject inconsistent/unknown state data.

    This is integrity checking, not proof of authenticity: users can rewrite files.
    """
    try:
        if not isinstance(raw, str) or len(raw) > MAX_STATE:
            raise ValueError('State too large')
        state = json.loads(raw)
        if not isinstance(state, dict) or type(state.get('version')) is not int or state['version'] != 1:
            raise ValueError('Unsupported state version')
        rebuilt = extract(state['source']['text'], state['source']['name'])
        if not isinstance(state['audit'], list) or len(state['audit']) > 1000:
            raise ValueError('Invalid audit')
        for entry in state['audit']:
            rebuilt = correct(rebuilt, entry['field'], entry['after'], entry['reason'])
        # JSON comparison distinguishes booleans/numbers, rejects extra keys too.
        if json.dumps(rebuilt, sort_keys=True, ensure_ascii=True) != json.dumps(state, sort_keys=True, ensure_ascii=True):
            raise ValueError('State does not match source and audit replay')
        return rebuilt
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        raise ValueError(f'Invalid workbench state: {exc}') from exc


def export_json(state: dict) -> str:
    raw = json.dumps(state, ensure_ascii=True, indent=2) + '\n'
    if len(raw) > MAX_STATE:
        raise ValueError('State too large: serialized JSON exceeds limit')
    return raw


def export_csv(state: dict) -> str:
    """Flat current values only. JSON is the evidence/audit interchange format."""
    def safe(value):
        value = value or ''
        # Trim leading whitespace before checking spreadsheet formula prefixes.
        stripped = value.lstrip()
        return "'" + stripped if stripped.startswith(('=', '+', '-', '@')) else value
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\r\n')
    writer.writerow(FIELDS)
    writer.writerow([safe(state['fields'][f]['value']) for f in FIELDS])
    return output.getvalue()


def read_text(path: Path, limit: int) -> str:
    if path.stat().st_size > limit * 4:
        raise ValueError('File exceeds size limit')
    # newline="" preserves CRLF for evidence offsets.
    with path.open(encoding='utf-8', newline='') as stream:
        text = stream.read(limit + 1)
    if len(text) > limit:
        raise ValueError('File exceeds size limit')
    return text


def write_output(path: Path, text: str) -> None:
    """Publish complete UTF-8 output atomically, refusing ANY existing path.

    A same-directory hard link installs the fsynced temporary inode without
    overwriting a raced-in file, symlink, hardlink, or original input. Filesystems
    without hard-link support fail closed rather than risk a partial write.
    """
    descriptor, temporary = tempfile.mkstemp(prefix='.workbench-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    extract_parser = commands.add_parser('extract', help='Import UTF-8 invoice text into saved JSON state')
    extract_parser.add_argument('file', type=Path)
    extract_parser.add_argument('--output', type=Path, required=True)
    review = commands.add_parser('review', help='Display saved fields, evidence, audit, and errors')
    review.add_argument('state', type=Path)
    correction = commands.add_parser('correct', help='Apply one audited human correction')
    correction.add_argument('state', type=Path)
    correction.add_argument('field', choices=FIELDS)
    correction.add_argument('value')
    correction.add_argument('--reason', required=True)
    correction.add_argument('--output', type=Path, required=True)
    export = commands.add_parser('export', help='Export saved state as complete JSON or flat CSV')
    export.add_argument('state', type=Path)
    export.add_argument('--format', choices=['json', 'csv'], required=True)
    export.add_argument('--output', type=Path, required=True)
    proposal = commands.add_parser('model-propose', help='Request separate, unaccepted local model proposal')
    proposal.add_argument('file', type=Path)
    proposal.add_argument('--endpoint', required=True, help='Explicit loopback HTTP /v1 URL with port')
    proposal.add_argument('--model', required=True)
    proposal.add_argument('--timeout', type=float, default=30)
    proposal.add_argument('--max-tokens', type=int, default=1024, help='Output budget, 1–1024 tokens')
    proposal.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command != 'review' and os.path.lexists(args.output):
            raise FileExistsError('Output already exists; choose a new path (inputs are never overwritten)')
        if args.command == 'model-propose':
            from .local_model import MAX_INPUT, propose
            artifact = propose(read_text(args.file, MAX_INPUT), name=args.file.name,
                               endpoint=args.endpoint, model=args.model, timeout=args.timeout,
                               max_tokens=args.max_tokens)
            write_output(args.output, export_json(artifact))
            print(f'Model {artifact["status"]}: saved separate unaccepted artifact to {args.output}.')
            return 0 if artifact['status'] == 'proposal' else 1
        if args.command == 'extract':
            state = extract(read_text(args.file, MAX_TEXT), args.file.name)
        else:
            state = import_state(read_text(args.state, MAX_STATE))
        if args.command == 'correct':
            state = correct(state, args.field, args.value, args.reason)
        if args.command == 'review':
            print(export_json(state), end='')
        else:
            output = export_csv(state) if args.command == 'export' and args.format == 'csv' else export_json(state)
            write_output(args.output, output)
            print(f'Saved {args.output}; {len(state["errors"])} unresolved validation issue(s).')
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
