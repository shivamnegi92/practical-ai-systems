"""Offline support triage: deterministic rules, not an SLM or calibrated model."""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile

IMPORT_BYTES = 1_048_576
STATE_BYTES = 8_388_608
MAX_TICKETS = 500
MAX_AUDIT = 5000
INTENTS = ('billing', 'account', 'technical', 'abstain')
URGENCIES = ('low', 'normal', 'high', 'abstain')
RULES = {
    'billing': ('invoice', 'refund', 'payment', 'charged', 'billing'),
    'account': ('password', 'login', 'signin', 'account', 'locked'),
    'technical': ('crash', 'error', 'bug', 'outage', 'broken'),
}
HIGH = ('urgent', 'outage', 'breach', 'blocked')
LOW = ('whenever', 'no rush', 'low priority')
METHOD = 'rules-baseline-v1 (not an SLM)'


def bounded_string(value, limit, name, nonempty=True):
    if not isinstance(value, str) or len(value) > limit or (nonempty and not value.strip()):
        raise ValueError(f'{name} must be a string of 1–{limit} characters')
    return value


def parse(raw, limit):
    if not isinstance(raw, str) or len(raw.encode('utf-8')) > limit:
        raise ValueError(f'JSON exceeds {limit} UTF-8 bytes')
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError('Malformed JSON') from exc


def run(text: str) -> dict:
    """Conservative lexical classifier; abstention is not reliable OOD detection."""
    bounded_string(text, 4201, 'text')
    normalized = re.sub('[^a-z0-9]+', ' ', text.translate(str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                                                                         'abcdefghijklmnopqrstuvwxyz'))).strip()
    padded = f' {normalized} '
    matches = {label: [word for word in words if f' {word} ' in padded]
               for label, words in RULES.items()}
    labels = [label for label, words in matches.items() if words]
    negated = any(f' {word} ' in padded for word in ('not', 'never', 'without'))
    intent = labels[0] if len(labels) == 1 and not negated else 'abstain'
    high = any(f' {word} ' in padded for word in HIGH)
    low = any(f' {word} ' in padded for word in LOW)
    urgency = 'abstain' if high and low else 'high' if high else 'low' if low else 'normal'
    if intent == 'abstain' and not high and not low:
        urgency = 'abstain'
    return {'intent': intent, 'urgency': urgency, 'method': METHOD,
            'evidence': [word for words in matches.values() for word in words],
            'reason': 'Single intent cue' if intent != 'abstain' else 'Missing, conflicting or negated intent cues'}


def empty_state() -> dict:
    return {'version': 1, 'tickets': [], 'audit': []}


def ticket_input(value):
    if not isinstance(value, dict) or set(value) != {'id', 'subject', 'body'}:
        raise ValueError('Each ticket requires exactly id, subject and body')
    for key, limit in [('id', 64), ('subject', 200), ('body', 4000)]:
        bounded_string(value[key], limit, key, nonempty=key != 'body')
    if value['id'] != value['id'].strip() or re.search(r'[\x00-\x1f\x7f]', value['id']):
        raise ValueError('IDs cannot contain control characters or edge whitespace')


def labels(value):
    return (isinstance(value, dict) and set(value) == {'intent', 'urgency'}
            and value['intent'] in INTENTS and value['urgency'] in URGENCIES)


def validate_state(state):
    if not isinstance(state, dict) or set(state) != {'version', 'tickets', 'audit'} or type(state['version']) is not int or state['version'] != 1:
        raise ValueError('Unsupported saved state')
    tickets, audit = state['tickets'], state['audit']
    if not isinstance(tickets, list) or len(tickets) > MAX_TICKETS or not isinstance(audit, list) or len(audit) > MAX_AUDIT:
        raise ValueError('State exceeds ticket or audit bounds')
    ids = set()
    for ticket in tickets:
        if not isinstance(ticket, dict) or set(ticket) != {'id', 'subject', 'body', 'intent', 'urgency', 'prediction', 'reviewed'}:
            raise ValueError('Malformed stored ticket')
        ticket_input({key: ticket[key] for key in ('id', 'subject', 'body')})
        if ticket['id'] in ids or not labels({key: ticket[key] for key in ('intent', 'urgency')}) or type(ticket['reviewed']) is not bool:
            raise ValueError('Duplicate ID or invalid stored labels')
        ids.add(ticket['id'])
        if ticket['prediction'] != run(ticket['subject'] + '\n' + ticket['body']):
            raise ValueError('Stored baseline does not match rules version')
    for index, event in enumerate(audit):
        if not isinstance(event, dict) or set(event) != {'seq', 'at', 'action', 'ticket_id', 'before', 'after', 'reason'}:
            raise ValueError('Malformed audit event')
        if type(event['seq']) is not int or event['seq'] != index + 1 or not isinstance(event['ticket_id'], str) or event['ticket_id'] not in ids or event['action'] not in ('import', 'review'):
            raise ValueError('Invalid audit sequence or ticket')
        bounded_string(event['at'], 40, 'audit timestamp')
        if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z', event['at']):
            raise ValueError('Invalid audit timestamp')
        bounded_string(event['reason'], 500, 'audit reason')
        if not labels(event['after']) or (event['action'] == 'import' and event['before'] is not None) or (event['action'] == 'review' and not labels(event['before'])):
            raise ValueError('Invalid audit labels')
    # Replay enforces that persisted corrections and current labels agree.
    latest, reviewed = {}, set()
    for event in audit:
        ident = event['ticket_id']
        if event['action'] == 'import':
            if ident in latest:
                raise ValueError('Repeated audit import')
            ticket = next(t for t in tickets if t['id'] == ident)
            if event['after'] != {key: ticket['prediction'][key] for key in ('intent', 'urgency')}:
                raise ValueError('Audit import disagrees with baseline')
        else:
            if latest.get(ident) != event['before']:
                raise ValueError('Broken review audit chain')
            reviewed.add(ident)
        latest[ident] = event['after']
    for ticket in tickets:
        if latest.get(ticket['id']) != {key: ticket[key] for key in ('intent', 'urgency')} or ticket['reviewed'] != (ticket['id'] in reviewed):
            raise ValueError('Saved labels disagree with audit')
    return state


def serialize(state) -> str:
    validate_state(state)
    raw = json.dumps(state, ensure_ascii=False, indent=2) + '\n'
    if len(raw.encode('utf-8')) > STATE_BYTES:
        raise ValueError('Saved state exceeds 8 MiB; export and clear before continuing')
    return raw


def restore(raw) -> dict:
    return validate_state(parse(raw, STATE_BYTES))


def append_event(state, action, ticket, before, reason):
    state['audit'].append({'seq': len(state['audit']) + 1,
                           'at': datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                           'action': action, 'ticket_id': ticket['id'], 'before': before,
                           'after': {key: ticket[key] for key in ('intent', 'urgency')}, 'reason': reason})


def import_tickets(state, raw) -> dict:
    validate_state(state)
    batch = parse(raw, IMPORT_BYTES)
    if not isinstance(batch, list) or not batch or len(batch) + len(state['tickets']) > MAX_TICKETS:
        raise ValueError('Import a nonempty array; maximum 500 total tickets')
    result = copy.deepcopy(state)
    ids = {ticket['id'] for ticket in result['tickets']}
    for source in batch:
        ticket_input(source)
        if source['id'] in ids:
            raise ValueError(f'Duplicate ID: {source["id"]}')
        ids.add(source['id'])
        prediction = run(source['subject'] + '\n' + source['body'])
        ticket = {**source, 'prediction': prediction, 'intent': prediction['intent'],
                  'urgency': prediction['urgency'], 'reviewed': False}
        result['tickets'].append(ticket)
        append_event(result, 'import', ticket, None, 'Imported; deterministic baseline applied')
    serialize(result)
    return result


def review(state, ticket_id, intent, urgency, reason) -> dict:
    validate_state(state)
    bounded_string(reason, 500, 'Review reason')
    if not labels({'intent': intent, 'urgency': urgency}):
        raise ValueError('Unknown intent or urgency')
    result = copy.deepcopy(state)
    ticket = next((ticket for ticket in result['tickets'] if ticket['id'] == ticket_id), None)
    if ticket is None:
        raise ValueError('Ticket ID not found')
    before = {key: ticket[key] for key in ('intent', 'urgency')}
    ticket.update(intent=intent, urgency=urgency, reviewed=True)
    append_event(result, 'review', ticket, before, reason.strip())
    serialize(result)
    return result


def export_csv(state) -> str:
    validate_state(state)
    fields = ['id', 'subject', 'body', 'intent', 'urgency', 'reviewed']
    output = io.StringIO(newline='')
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    writer.writerow(fields)
    for ticket in state['tickets']:
        values = [str(ticket[field]).lower() if isinstance(ticket[field], bool) else str(ticket[field]) for field in fields]
        writer.writerow(["'" + value if re.match(r'^[\s\x00-\x1f]*[=+@-]', value) or value.startswith(('\t', '\r', '\n')) else value for value in values])
    return output.getvalue()


def save_file(path, state):
    raw = serialize(state)
    path = Path(path)
    # Same-directory replace: invalid imports and failed writes leave old state intact.
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
            name = stream.name
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', default='triage-state.json', help='Local JSON state; not encrypted')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('import').add_argument('file', help='Ticket array JSON; use - for stdin')
    commands.add_parser('classify', help='Show saved baseline predictions/current reviewed labels')
    model_command = commands.add_parser('model-classify', help='Record optional local SLM proposal; baseline state unchanged')
    model_command.add_argument('id', help='One existing ticket ID; no unattended batch escalation')
    model_command.add_argument('--endpoint', required=True, help='Explicit loopback http://HOST:PORT/v1')
    model_command.add_argument('--model', required=True, help='Explicit already-served, approved model ID')
    model_command.add_argument('--timeout', type=float, default=10, help='Request timeout in seconds (0 < t <= 30)')
    model_command.add_argument('--proposals', required=True, help='Separate JSON proposal log; never the baseline state path')
    correction = commands.add_parser('review')
    correction.add_argument('id')
    correction.add_argument('--intent', required=True, choices=INTENTS)
    correction.add_argument('--urgency', required=True, choices=URGENCIES)
    correction.add_argument('--reason', required=True)
    export = commands.add_parser('export')
    export.add_argument('--format', choices=('json', 'csv'), default='json')
    args = parser.parse_args()
    try:
        path = Path(args.state)
        if args.command == 'import' and args.file != '-':
            source = Path(args.file)
            if source.resolve() == path.resolve() or (source.exists() and path.exists() and os.path.samefile(source, path)):
                raise ValueError('Ticket source and state must use separate files (including aliases)')
        if path.exists() and path.stat().st_size > STATE_BYTES:
            raise ValueError('State exceeds 8 MiB')
        state = restore(path.read_text(encoding='utf-8')) if path.exists() else empty_state()
        if args.command == 'import':
            if args.file != '-' and Path(args.file).stat().st_size > IMPORT_BYTES:
                raise ValueError('Ticket import exceeds 1 MiB')
            raw = sys.stdin.read(IMPORT_BYTES + 1) if args.file == '-' else Path(args.file).read_text(encoding='utf-8')
            state = import_tickets(state, raw)
            save_file(path, state)
        elif args.command == 'model-classify':
            if __package__:
                from . import local_model
            else:
                sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
                from systems.support_triage import local_model
            proposal_path = Path(args.proposals)
            if proposal_path.resolve() == path.resolve() or (proposal_path.exists() and path.exists() and os.path.samefile(proposal_path, path)):
                raise ValueError('Model proposals must use a separate file, never baseline state')
            ticket = next((ticket for ticket in state['tickets'] if ticket['id'] == args.id), None)
            if ticket is None:
                raise ValueError('Ticket ID not found')
            text = ticket['subject'] + '\n' + ticket['body']
            proposal = local_model.classify(text, args.endpoint, args.model, args.timeout)
            event = local_model.record_proposal(proposal_path, ticket['id'], text, proposal)
            sys.stdout.write(json.dumps(event, indent=2) + '\n')
            return
        elif args.command == 'review':
            state = review(state, args.id, args.intent, args.urgency, args.reason)
            save_file(path, state)
        output = export_csv(state) if args.command == 'export' and args.format == 'csv' else serialize(state)
        sys.stdout.write(output)
    except (ValueError, OSError, UnicodeError) as exc:
        parser.exit(2, f'error: {exc}\n')


if __name__ == '__main__':
    main()
