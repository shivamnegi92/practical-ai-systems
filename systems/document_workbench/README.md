# Document-to-JSON Workbench

An end-to-end **deterministic regex baseline, not an SLM**: UTF-8 invoice text → fixed-schema extraction → evidence review → reasoned human corrections → complete JSON or spreadsheet-safe CSV.

Standalone Python standard library and a matching zero-runtime-dependency TypeScript browser baseline. The baseline needs no model, network inference, credentials, OCR, or document uploads. An **optional CLI-only local model proposal pathway** is described below; it does not change the browser or canonical review state. `invoice_extract` was inspected as a conceptual foundation; this system does not import it or another system.

## Quickstart

From the repository root, extract the included **synthetic** invoice. Python entry points use package/module execution (`python -m`), not direct script paths:

```bash
uv run --no-project --offline python -m systems.document_workbench.app extract systems/document_workbench/sample.txt --output /tmp/invoice-state.json
```

Or use Python 3.10+ directly in place of `uv run --no-project --offline python`. No pip install needed. Continue the full saved-state workflow:

```bash
python3 -m systems.document_workbench.app review /tmp/invoice-state.json
python3 -m systems.document_workbench.app correct /tmp/invoice-state.json vendor "Reviewed Example Goods" --reason "Checked original document" --output /tmp/invoice-reviewed.json
python3 -m systems.document_workbench.app export /tmp/invoice-reviewed.json --format json --output /tmp/invoice-export.json
python3 -m systems.document_workbench.app export /tmp/invoice-reviewed.json --format csv --output /tmp/invoice-export.csv
```

Commands require a **new output path** and refuse existing files, input aliases, symlinks and hardlinks. Outputs are written to a same-directory temporary file, flushed/fsynced, then atomically published using a no-clobber hard link. Temporary files are cleaned after ordinary failures; unsupported filesystems fail closed. This is not a full crash-durability/secure-erasure guarantee (a process crash can leave a temporary file). Exit 0 means the command succeeded, **not** that the invoice is valid; saved state and console output expose unresolved errors. Bad files, malformed JSON and invalid corrections exit nonzero. `review` prints original text, fields, source evidence, errors and audit. The same JSON file can be imported by the browser.

### Browser workflow

Node 20+ and npm are build-time tools only:

```bash
cd systems/document_workbench/web
npm ci
npm test
npm start
# Open http://127.0.0.1:4173
```

`npm ci` installs only the pinned TypeScript compiler and Node types; it may access the package registry if not cached. There are **no runtime packages or model downloads**. The local development server binds loopback and only serves the page and two compiled app modules. For static hosting, publish `index.html`, `dist/app.js`, and `dist/main.js`; do not expose source documents.

1. Paste text or load a UTF-8 `.txt` file, then select **Extract and start review**. Alternatively import complete workbench JSON.
2. Inspect each original value and every source evidence occurrence. Each offset is a **Unicode code-point index**, `[start,end)`, into `source.text`, not UTF-16 or byte offsets. Imported file CRLF is preserved; once edited, the textarea's text becomes the source.
3. Apply individual field corrections with a required reason. This marks that field human-corrected, retains original values/evidence unchanged, and records sequential before/after audit entries. A missing field corrected by a human has **no source evidence**.
4. Download JSON or CSV even when issues remain (they are not approval). Optionally explicitly save a snapshot, then explicitly resume it later. No automatic save or automatic resume.

## Optional real local model proposal (CLI only)

This is an actual OpenAI-compatible chat-completions HTTP adapter, **not a rules fallback**. You must independently provide an already-running local inference server and an explicitly chosen model identifier. No model/server is bundled, started, recommended, downloaded or approved by this system. Synthetic transport tests do not establish model extraction accuracy or SLM suitability.

```bash
# Replace the model identifier with the one served by YOUR existing local server.
python3 -m systems.document_workbench.app model-propose systems/document_workbench/sample.txt \
  --endpoint http://127.0.0.1:8080/v1 --model YOUR_EXPLICIT_MODEL_ID \
  --timeout 30 --output /tmp/invoice-proposal.json
```

Only exact `http://127.0.0.1:PORT/v1`, `http://localhost:PORT/v1`, or `http://[::1]:PORT/v1` endpoints are accepted. Explicit port 1–65535 is required. `localhost` is pinned to `127.0.0.1`, bypassing DNS; proxies are not used and redirects are never followed. No authentication headers or API keys are supported. Loopback transport **does not guarantee** that your server itself is offline: verify its implementation, model provenance, telemetry and data retention separately.

The adapter posts to `/v1/chat/completions`, requests JSON-object output, temperature 0, non-streaming, and at most 1,024 output tokens (default; lower with `--max-tokens`, integer 1–1024, for a stricter local server budget). Limits: 16,000 input Unicode code points, 32,768 response bytes, 500 code points per field, finite timeout greater than 0 and at most 120 seconds (default 30). A socket deadline bounds the total request including trickled bodies. No retries, remote fallback, model auto-selection or truncation. Servers that don't support this request contract are explicitly unavailable.

The model must return **exactly the six invoice keys**, each a string or null, without markdown/extra keys. Duplicate JSON keys and nonfinite constants are rejected. Non-null strings must be exact excerpts from the source; normalized or invented strings are rejected even if plausible. The adapter independently locates the first exact occurrence and records its Unicode `[start,end)` offsets/snippet. This proves substring presence only, not that this occurrence is semantically the correct field. Model-provided offsets are never trusted. Normal amount/date/text and invoice-total checks still apply. Missing/null, invalid, ungrounded, incomplete, oversized, timeout, connection and HTTP-error results are **`status: unavailable`**, never claimed success. Validated partial fields may remain inspectable in unavailable artifacts; their status and `accepted: false` still apply.

`invoice-model-proposal-v1` JSON is a **separate unaccepted review artifact**, containing source, configured endpoint/model, proposed fields/evidence, errors and review instructions. A received bounded JSON response is preserved as `model_response` for inspection even when completion validation fails; treat that content as untrusted data. `status: proposal` means only that the response passed these checks—not approved, accurate, or accepted. The configured model name is not authenticated proof of what the server ran. CLI exit is 0 only for a structurally valid grounded proposal; unavailable artifacts exit 1. File/size/write failures also exit nonzero. No canonical state is mutated, no field is auto-accepted, and browser/canonical JSON import deliberately rejects proposal artifacts.

To use a proposal, inspect its evidence against the original document, then make explicit reasoned human corrections through the existing canonical CLI/browser review workflow. There is no automatic proposal importer. Canonical evidence remains the original baseline evidence; a human-supplied correction never acquires fabricated source evidence. The browser remains the deterministic baseline with no model/network integration.

The full invoice is sent to your selected local process and saved in the proposal artifact. Treat server logs, proposal files and temporary files as sensitive; deleting browser storage does not delete them. Synthetic HTTP-server tests cover adapter behavior. The [local-model smoke record](eval/LOCAL_MODEL_SMOKE.md) preserves both the prior failed completions and a subsequent passing proposal after a **post-hoc development prompt revision on the same synthetic sample**. The revised prompt produced six exact source strings with `accepted: false`; this is not held-out accuracy evidence. Strict parsing and grounding were not weakened. Browser QA remains separate.

## Fixed schema and validation

| JSON field | Recognized line label | Validation |
|---|---|---|
| `vendor` | `Vendor:` | Required nonempty text, ≤500 code points, no embedded ASCII controls |
| `invoice_number` | `Invoice:`, `Invoice No:`, `Invoice No.:`, `Invoice Number:` | Same text checks |
| `invoice_date` | `Date:` | Actual Gregorian calendar date, `YYYY-MM-DD`, years 0001–9999 |
| `subtotal`, `tax`, `total` | `Subtotal:`, `Tax:`, `Total:` | Nonnegative two-decimal amount, optional `$`, correct comma groups, ≤999999999999.99 |

Labels are case-insensitive, with optional indentation/horizontal spacing. Fields must occupy separate LF/CRLF lines. All six fields are required; tax must explicitly be `0.00` if zero. First recognized nonempty occurrence selects the original value. All occurrences remain evidence. Different normalized duplicate values yield `conflict:<field>` until an explicit correction resolves the field; equal duplicates are not conflicts. Invalid raw matches remain inspectable instead of being silently dropped.

Money is normalized to ungrouped decimal strings. Python uses `Decimal`; TypeScript parses integer cents without binary fractional arithmetic. The maximum keeps cents and their sum below JavaScript's safe-integer range. `subtotal + tax == total` must hold exactly. Error codes distinguish missing, invalid, conflicting and mismatched values.

JSON version 1 includes source name/text, schema, engine provenance, original/current values, evidence, corrections and current errors. Imports **re-extract the source and replay every audit entry**, rejecting inconsistent evidence, field values, errors, unknown keys and unsupported state versions. This is consistency checking, not a signature: a person who rewrites both the source and audit can create a different valid state. Audit sequence numbers deliberately avoid pretending to provide authenticated identity or trustworthy wall-clock timestamps.

CSV has one header and one current-value row; standard quoting escapes delimiters/quotes/newlines, and leading `=`, `+`, `-`, `@` formula prefixes (after whitespace) get an apostrophe. CSV is intentionally flat and loses evidence/audit; **keep JSON as the review record**. Spreadsheet software varies; don't remove the apostrophe safety prefix when opening untrusted values.

## Data lifecycle

- Parsing and review happen in browser memory; the page makes no application network requests. CSP blocks connections. There is no analytics or employer branding.
- Optional **Save locally** stores full text, evidence and audit unencrypted in one versioned `localStorage` key on this origin. Quota/blocked-storage and malformed snapshots produce visible errors. Saving replaces the prior snapshot; later edits require saving again. Shared profiles, extensions and other same-origin scripts may access it.
- **Discard in-memory work** clears the active state/input; **Delete local snapshot** clears the stored snapshot only. Neither deletes source files, downloads, browser backups, or CLI files. Remove those separately. There is no secure-erasure guarantee.
- JSON exports contain the entire document and human reasons; treat them as sensitive. CLI saves plain files at user-provided paths. Text limit: 200,000 code points; JSON import limit: 4,000,000; up to 1,000 correction entries. Both ports also enforce a 4,000,000-character ASCII-escaped JSON budget (including evidence, audit, formatting and final newline) before returning extracted/corrected state and before export/save. Evidence expansion can reject an otherwise short-enough document. Oversized corrections fail atomically without changing the prior state; oversized CLI extraction publishes no output. TypeScript uses the same Unicode escaping as Python so export-size acceptance agrees across ports.
- Synthetic fixtures are supplied solely for learning. Do not use private/employer documents without authorization.

## Evaluate and test

```bash
uv run --no-project --offline python -m unittest discover -s systems/document_workbench -t . -v
uv run --no-project --offline python -m systems.document_workbench.evaluate
cd systems/document_workbench/web && npm ci && npm test && npm run build
```

[`eval/cases.json`](eval/cases.json) contains 14 hand-authored synthetic cases: grouped money, Unicode/CRLF, missing fields, bad dates, malformed/negative/overprecision amounts, unequal totals, conflicting/equal duplicates and unsupported labels. Both ports test the same fixtures. [`eval/results.json`](eval/results.json) records 84/84 exact field assertions, 14/14 exact validation results, and 78/78 exact evidence slices. These are narrow regression checks, **not real-invoice accuracy**. Unit tests additionally exercise corrections, malformed imports, CSV escaping, CLI saved-state round trips, and browser persistence error handling. UI checks are static contracts, not a real-browser accessibility audit.

## Known limitations

- **Not arbitrary document extraction:** the browser/canonical baseline uses fixed English labels and six invoice fields only, without learned semantics. The optional CLI model may propose the same six fields from other text layouts, but is unaccepted and has no demonstrated real-model accuracy here. Neither pathway supports OCR, PDFs, images, tables, line items, discounts, credits, negative balances, currency inference/conversion, or multi-invoice splitting.
- Unrecognized layouts abstain as missing fields. A recognised but incorrect label can still extract incorrect data. Unknown lines are ignored; matching totals do not establish authenticity or accounting correctness.
- Amounts use two decimals and an optional literal `$` marker; no currency code is inferred or exported. Only use when the monetary unit is independently established.
- Corrections require a valid nonempty value; clearing a field or undo is not supported. Apply another correction to restore a previous value, retaining the audit. One field's correction can leave invoice-level issues unresolved.
- Local storage is neither encrypted nor authenticated. Import validation detects internal inconsistencies, not intentional rewriting. No multi-user review, identity, authorization, server sync, or durable database.
- Keyboard labels, live status, focus restoration, safe `textContent` rendering and responsive CSS are implemented, but no screen-reader or real-browser visual verification is claimed.
- Use this for bounded local learning and auditable manual review—not unattended payments, tax/compliance decisions or production document processing.
