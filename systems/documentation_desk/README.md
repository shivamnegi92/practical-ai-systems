# Private Documentation Answer Desk

Import a small local text collection, ask questions, inspect exact source passages, save/resume, and export a verifiable answer history. Standalone Python CLI and browser application; no account or required model.

## Quickstart

From the repository root, start the browser application:

```bash
cd systems/documentation_desk/web
npm ci
npm start
# Open http://localhost:4173
```

Choose **Load synthetic sample → Import documents**, ask **How much does the Pro subscription cost?**, inspect the `$8` answer and billing source, then **Save on this browser** or **Export workspace JSON**. Ask about interstellar teleportation to exercise abstention. File input reads JSON locally; it never uploads it.

Offline CLI, from the repository root:

```bash
uv run --no-project --offline python -m systems.documentation_desk.app import systems/documentation_desk/sample_documents.json --state /tmp/documentation-desk.json
uv run --no-project --offline python -m systems.documentation_desk.app ask 'When do password reset links expire?' --state /tmp/documentation-desk.json
uv run --no-project --offline python -m systems.documentation_desk.app export --state /tmp/documentation-desk.json
```

Use any writable state path on your platform instead of `/tmp`. Import accepts JSON arrays containing exactly `id` and `text` per document. Duplicate IDs reject the entire import. Additional imports add documents and clear stale answer history. `import --replace` replaces documents explicitly. Writes replace the state file atomically.

## Modes and model boundary

**Browser and default CLI:** lexical/extractive baseline, not an SLM. Ranked individual sentences and a conservative lexical-coverage threshold produce an unchanged source passage or abstention. The displayed overlap is not calibrated confidence.

**Optional CLI local-model mode:** an already-running, explicitly selected loopback OpenAI-compatible server can select one retrieved passage. No free-form factual generation, remote endpoints, redirects, automatic downloads or default model IDs.

```bash
uv run --no-project --offline python -m systems.documentation_desk.app ask 'When do password reset links expire?' --state /tmp/documentation-desk.json --endpoint http://127.0.0.1:8081/v1 --model YOUR_ALREADY_INSTALLED_APPROVED_MODEL_ID
```

Review origin, weights license, exact revision, quantization and runtime yourself before starting a server. Do not use unreviewed models, embeddings or automatic default downloads. The adapter validates a strict passage-ID response; missing/invalid output, transport failure or low lexical coverage abstains. The optional model mode is **not available in the static browser UI**. Its history can be exported, evidence-checked and restored by either implementation without re-invoking a model. Browser questions still run the labeled baseline.

## Complete workflow and storage

- Import JSON through paste or a local file; up to 50 documents, 100,000 characters per document, 500,000 total, 5,000 sentence passages. Questions are limited to 1,000 characters, history to the latest 200 answers.
- Inspect original document ID, offsets, exact passage, lexical score and overlap. Each answer records the corpus revision.
- Save/resume is explicit; page reload starts empty until Resume. Corrupt saved histories are rejected by recalculating baseline evidence/results. This is integrity checking, **not a signature or protection against a malicious editor**.
- Export includes full documents, evidence and history. Restore a browser baseline export by pasting it in the restore section; validation is atomic.
- Clear affects memory only. Forget saved copy affects this origin's localStorage only. Neither deletes downloaded exports. Both require confirmation.
- localStorage and exported JSON are unencrypted. Do not use sensitive information on shared browsers. Documents are rendered with textContent, not interpreted as HTML. No external assets or application network requests.

## Evaluate and test

```bash
uv run --no-project --offline python -m unittest discover -s systems/documentation_desk -t . -v
uv run --no-project --offline python -m systems.documentation_desk.evaluate
cd systems/documentation_desk/web && npm ci && npm test
```

See [`eval/results.json`](eval/results.json). Eight authored synthetic cases test answers and abstentions; scores are workflow checks, not a representative factuality or SLM benchmark. Tests cover imports, exact offsets, atomic rejection, stale-history invalidation, corrupt state, CLI subprocesses, strict model-output validation and real loopback HTTP transport using a synthetic server. A synthetic HTTP server is **not model evaluation**.

## Known limitations

- English lexical matching is brittle to synonyms and paraphrases; single-term questions deliberately abstain. A high-overlap wrong or outdated passage can still be accepted. No contradiction detection or semantic support proof.
- No PDF/Office parsing, OCR, embeddings, multi-user access controls or unrestricted agent actions.
- Sentences longer than 2,000 characters are excluded from retrieval; simplistic splitting mishandles abbreviations and decimal numbers. Inspect imported sources.
- Evidence offsets count Unicode code points in both implementations, including non-BMP characters. The browser converts its native UTF-16 indices before exporting. Raw JSON formatting may differ; evidence text and positions must agree.
- Static GitHub Pages can run the browser baseline, not the Python CLI or model server. Local model mode does not imply a hosted service or production readiness.
- Save/resume/export errors are shown rather than discarded. Storage availability and browser quotas vary; keep an explicit export for important work.
