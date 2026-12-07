# Local Support Triage Desk

A complete local ticket workflow: import → rules-based intent/urgency suggestion →
human review with a reason → audit history → JSON backup or spreadsheet-safe CSV.
**This baseline is not an SLM**, does not call a model, and makes no model-quality claim.
Everything is synthetic, neutral, standalone, and runs without credentials.
Python uses only the standard library; the browser has zero runtime dependencies.
An optional CLI-only adapter can request a real already-running local model; it is
never activated by baseline imports or the browser.

## Quickstart

From the repository root, classify the included synthetic tickets with one command:

```bash
uv run --no-project --offline python -m systems.support_triage.app --state systems/support_triage/demo-state.json import systems/support_triage/sample-tickets.json
```

Python 3.10+ can also run `python3` in place of `uv run --no-project --offline python`.
The import command classifies immediately and saves an auditable JSON state file.
Use a fresh state filename when repeating the demo: duplicate IDs intentionally fail.

### Browser desk

Requires Node 20+ and the exact locked TypeScript build-time tools:

```bash
cd systems/support_triage/web
npm ci --offline
npm test
npm start
# Open http://127.0.0.1:4173
```

`npm ci --offline` requires these build tools to be cached. If not cached, provision
from `package-lock.json` separately; this product never fetches a model or data.
Once built, `node serve.mjs` serves the app without compilation or a network install.
Only loopback is bound; the server allowlists public assets and rejects traversal,
encoded traversal, malformed URLs, source files, and state files.

Paste a JSON array or select `sample-tickets.json`. Review each ticket, pick intent
and urgency, enter a required reason, then **Save human review**. The original
baseline remains visible in the expandable audit. Native labels, form controls,
keyboard focus indicators, a skip link, status/alert regions and responsive cards
support keyboard and small-screen use. Ticket data is rendered with `textContent`,
never interpreted as HTML.

### Complete CLI workflow

Run these from the repository root after the quickstart:

```bash
python3 -m systems.support_triage.app --state systems/support_triage/demo-state.json classify
python3 -m systems.support_triage.app --state systems/support_triage/demo-state.json review SYN-004 --intent account --urgency high --reason "Synthetic customer clarified an account lockout"
python3 -m systems.support_triage.app --state systems/support_triage/demo-state.json export --format json > systems/support_triage/demo-backup.json
python3 -m systems.support_triage.app --state systems/support_triage/demo-state.json export --format csv > systems/support_triage/demo-tickets.csv
# Restore/use an exported full state directly; browser JSON backups work too:
python3 -m systems.support_triage.app --state systems/support_triage/demo-backup.json classify
```

`import -` reads a ticket array from stdin. Imports add tickets; `classify` shows
saved baseline predictions/current labels and does not overwrite human reviews.
Unknown commands/labels or invalid data exit nonzero. Writes use same-directory
temporary files plus atomic replacement; a rejected batch never partially changes
state. Do not redirect an export onto the input state file (shell truncation occurs
before Python starts). Use different filenames. CLI import explicitly rejects a
source/state path collision, including symbolic and hard-link aliases, before
reading state. One writer at a time.

## Optional real local SLM proposals (CLI only)

Bring your **already provisioned, policy-approved** model and OpenAI-compatible
loopback server. No server, model ID, checkpoint, download or runtime dependency is
defaulted or installed here. The browser remains the rules baseline only. For
example, after importing the sample state above, explicitly set your served model ID:

```bash
export TRIAGE_MODEL_ID='YOUR_ALREADY_SERVED_APPROVED_MODEL_ID'
python3 -m systems.support_triage.app --state systems/support_triage/demo-state.json model-classify SYN-001 --endpoint http://127.0.0.1:8188/v1 --model "$TRIAGE_MODEL_ID" --timeout 10 --proposals systems/support_triage/model-proposals.json
```

This sends **one ticket** to `/v1/chat/completions` and prints/appends a proposal.
It never replaces baseline labels, original predictions, human reviews or audit
history. `--endpoint`, `--model` and `--proposals` are required. Endpoint must be
exactly `http://127.0.0.1:PORT/v1`, `http://localhost:PORT/v1`, or
`http://[::1]:PORT/v1` with an explicit port; localhost is pinned to 127.0.0.1
without DNS lookup. Proxy environment variables are ignored; redirects, external
hosts, credentials, URL queries/fragments and compressed responses are rejected.
A loopback server can itself call external services: **you** must ensure that your
chosen server really hosts approved local weights and does not relay/log sensitive
inputs. A model ID string is not proof of provenance or an attestation of size.

Transport bounds: one request, no retries, input ≤4201 characters/16804 UTF-8 bytes,
`max_tokens=128`, temperature 0, streaming disabled, socket timeout >0 and ≤30s
(default 10s), deadline-checked bounded body read ≤16 KiB, assistant content ≤2 KiB.
The endpoint must return JSON with exactly one choice, `finish_reason: "stop"`,
an assistant message and no tool calls/refusal. Content must be **exactly** a JSON
object with valid `intent`/`urgency` string enums, without extra fields, duplicate
keys, markdown or partial-output repair. Malformed/truncated/schema-invalid output
becomes `abstain / abstain` with `status: invalid`; transport/HTTP failures become
`abstain / abstain` with `status: error`. Every proposal has `requires_review: true`,
including schema-valid suggestions. Schema validity is not semantic correctness.
Invalid configuration fails nonzero before inference. Inference failures successfully
recorded as abstention proposals exit zero: inspect `status`, not just the exit code.

**JSON compatibility:** baseline `version: 1` state is completely unchanged and
remains interchangeable between Python and the browser. Proposals use a separate
`kind: support-triage-model-proposals`, `version: 1` sidecar containing sequence,
timestamp, ticket ID, SHA-256 of the exact `subject + "\\n" + body` input, explicit
model/endpoint, labels, status and review requirement. This is not a baseline state
file and cannot be restored into the browser. Keep both files for full provenance;
baseline JSON/CSV exports do not include model proposals. Repeated model calls append
snapshots (≤1000 events/2 MiB); malformed/full logs fail without overwriting them.
The proposal path cannot equal or alias the baseline path. Sidecar writes are atomic,
not concurrently locked or tamper-proof. Clear in the browser does not delete CLI
state/proposal files. No raw model response is stored in the routine sidecar.

To accept or correct a proposal, **a human** must use the existing `review` command
and provide a reason, ideally citing proposal sequence/model. There is no automatic
promotion, reply, tool execution, escalation or feedback training.

### Actual local smoke performed

[`eval/local-model-smoke.json`](eval/local-model-smoke.json) records one real,
main-thread `mlx_lm.generate` call using the owner's existing Meta
Llama-3.2-3B-Instruct weights, with both shard hashes checked against the prior
local provenance record. Offline environment flags were enabled; no weights or
packages were downloaded. MLX 0.32.4 / MLX-LM 0.31.1, greedy generation, seed 0,
128-token cap. Synthetic refund input returned
`{"intent":"billing","urgency":"low"}`, accepted by the same strict label validator.
The baseline would suggest normal urgency: this is not an oracle or quality result.
This was **direct MLX inference, not HTTP model-server integration**. The HTTP path
is tested against real synthetic loopback servers, separately. The existing MLX
background-thread server was not used because its GPU-stream thread setup fails.
MLX is not a product dependency, and this machine-specific smoke is not part of
portable tests, the baseline evaluation, or a performance benchmark.

## Input and classification contract

```json
[{"id":"SYN-1","subject":"Invoice question","body":"Refund please"}]
```

- Exactly `id`, `subject`, `body`, all strings. Body may be empty; ID and subject
  must be nonblank. ID has no edge whitespace or control characters.
- ID ≤64, subject ≤200, body ≤4000 Unicode code points; JSON import ≤1 MiB UTF-8.
- A batch must be nonempty. Duplicate IDs inside a batch or already in the queue,
  unknown fields, wrong types and invalid rows reject **the entire batch**.
- Maximum 500 tickets, 5000 audit events, 8 MiB serialized JSON state. Export and
  explicitly clear when full; browser quota may be lower.
- Intent: `billing`, `account`, `technical`, `abstain`. ASCII-normalized whole-word
  cues select exactly one category; multiple categories, no cues, or selected
  negations (`not`, `never`, `without`) abstain.
- Urgency: high cues `urgent/outage/breach/blocked`; low cues
  `whenever/no rush/low priority`; conflicting high/low cues abstain. Otherwise
  normal for recognized intent; unknown intent without urgency cues abstains.
  Urgency can remain high even when intent abstains. No confidence score or SLA.
- Human review may retain a label or set any valid label, including abstain.
  A nonblank reason ≤500 characters is required for each append-only review event.
  Sequence, timestamp, before/after labels and reason persist with the original
  rules prediction. State validation replays the label chain; this is **not** a
  cryptographically tamper-proof audit log or authenticated operator identity.

## Data lifecycle and recovery

Browser state is localStorage key `support-triage-v1`, scoped to this browser and
origin/port. Imports/reviews autosave. Nothing is uploaded; there are no analytics,
remote resources, network/model calls, or background customer actions in the browser.
Only the explicit optional CLI command sends a ticket to the selected loopback server. The app
needs a local static server, not direct `file://` module loading.

Malformed/inaccessible saved data is not overwritten. A clear alert allows raw
recovery download, export of the current temporary workspace, or explicit clear.
Quota/blocked-storage failures retain changes in memory, display an unsaved warning
and request JSON export; reload can lose unsaved changes. Another-tab changes stop
this tab from overwriting storage; simultaneous edits are not supported. Export
before changing tabs, restoring, or clearing. JSON backups can be restored through
the browser's validated file control (replacement requires confirmation), or passed
directly as a CLI `--state` file.

JSON contains original ticket text, baseline predictions, corrections and the full
audit. CSV contains current ticket text/labels/reviewed status only; all fields are
quoted, quotes/newlines escaped, and formula-leading `= + - @` including after
whitespace/control prefixes are apostrophe-prefixed. This deliberately changes
those spreadsheet cells: use JSON for lossless interchange. Do not remove the
prefix and re-enable formulas; CSV import behavior varies across spreadsheet tools.

Clear requires confirmation and removes this workspace's saved data and in-memory
queue/audit, not downloaded files or other origins' data. CLI state/export files,
localStorage, and downloads are not encrypted. Delete exported files separately.
No authentication, shared-device isolation, server backup, retention service,
concurrent-write lock or secure erase is provided. Use synthetic data, not sensitive
customer information, in this teaching product.

## Evaluate and test

From the repository root:

```bash
uv run --no-project --offline python -m unittest discover -s systems/support_triage -t . -v
uv run --no-project --offline python -m systems.support_triage.evaluate --write
cd systems/support_triage/web && npm ci --offline && npm test && npm run build
```

`--write` writes **only** this system's `eval/results.json`; no central registry or
README rendering is needed. Tests include atomic failures, duplicate IDs, bounds,
ambiguity/OOD, review chains, persistence, malformed audit data, CLI workflow,
formula injection, storage failures and traversal. TypeScript tests consume the
same fixture file as Python. No external browser test dependency is required.

## Results snapshot

[`eval/results.json`](eval/results.json) is generated from **14 original synthetic
English fixtures**, including deliberately exposed failures. Intent, urgency and
joint accuracy are **0.8571 (12/14)**; expected-abstention recall is **0.8333 (5/6)**.
The rules miss “I cannot enter the portal” and wrongly classify an invoice mentioned
in a poem. These are regression/learning fixtures, not a benchmark, held-out test,
or estimate of real support quality. No throughput or latency claim is made.

## Known limitations

- English lexical cues are brittle. Paraphrases, sarcasm, punctuation, contractions,
  quoting and mixed language can fail. OOD abstention is partial, not a safety guarantee.
  “Whenever” is intentionally a naive low-urgency cue and may misread ordinary prose.
- Negation handling is deliberately conservative and not semantic scope analysis;
  urgency negation is not reliably handled. Review all suggestions, not just abstentions.
- Bounded queues make this usable for small local exercises, not a production helpdesk.
- Audit history is editable JSON, not proof of who did what. Human review is not training.
- Baseline state is versioned and revalidated against its exact rules; changing rules
  requires a migration rather than silently reinterpreting historical predictions.
- The optional CLI model path is not a validated model-quality evaluation. Prompt
  injection, hallucinations and confidently wrong schema-valid labels remain possible.
  Provision/approve the local server separately; browser inference is not implemented.
- Do not use for autonomous replies, medical/safety/security response, SLA enforcement,
  regulated decisions, real customer data, multi-agent dispatch or unattended escalation.
