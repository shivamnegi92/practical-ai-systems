# Three local products: acceptance and operating guide

**Status:** implemented and tested locally; not committed, pushed or deployed by this work. Public GitHub Pages remains unchanged until an approved deployment. These are bounded single-user products, not a claim of production readiness.

## Launch individually

From the repository root, Node 20+:

```bash
make serve SYSTEM=support_triage
make serve SYSTEM=document_workbench
make serve SYSTEM=documentation_desk
```

Each command uses port 4173; run one at a time, or set different ports:

```bash
PORT=4181 make serve SYSTEM=support_triage
PORT=4182 make serve SYSTEM=document_workbench
PORT=4183 make serve SYSTEM=documentation_desk
```

The local test session used http://localhost:4181/, http://localhost:4182/ and http://localhost:4183/ respectively. Servers bind to loopback. Node packages are build-time development dependencies; application runtime code has no third-party dependencies. First `npm ci` requires registry access unless dependencies are cached; built applications do not need network access.

## P1: Local Support Triage Desk

[Source and CLI instructions](../systems/support_triage/README.md)

**Accepted browser path:** sample tickets → import/classify → inspect assigned and abstained tickets → correct labels with a reason → retain original prediction and audit → export JSON/CSV → reload and recover autosaved workspace.

**Observed browser evidence:** two synthetic tickets; billing/normal for the refund ticket and abstention for the vague ticket. Changing the first ticket to account/normal recorded a human review with before/after/reason and retained baseline evidence. Malformed JSON showed an alert without changing the workspace. Reload preserved both tickets and audit.

**Baseline evaluation:** 12/14 joint outcomes; abstention recall 5/6. The failures are preserved in the fixtures/report, not removed to make a perfect score. Rules are not a general support-language classifier.

**Optional SLM mode:** CLI-only proposal sidecar, never overwrites baseline predictions or human decisions. Requires explicit loopback endpoint/model. A real local Meta Llama 3.2 3B request through the development bridge returned `billing / low`, schema-valid and still requiring human review. This is a single synthetic smoke, not accuracy qualification or urgency ground truth. Direct-generation evidence is also retained in the system evaluation folder.

## P2: Document-to-JSON Workbench

[Source and CLI instructions](../systems/document_workbench/README.md)

**Accepted browser path:** synthetic text invoice → extract fixed fields → inspect exact source evidence → correct a field with a reason → validate arithmetic → inspect audit → export JSON/CSV → explicitly save/reload/resume.

**Observed browser evidence:** sample invoice extracted with subtotal 1000.10, tax 0.20 and total 1000.30. A human edit to total 999.99 produced `mismatch:total`; correction back restored validation. Original evidence remained separate from corrected values. Saving, reloading and resuming recovered the review; malformed saved JSON was rejected.

**Baseline evaluation:** 14 authored fixtures, 84/84 field assertions, 14/14 validation outcomes and 78/78 source-evidence assertions. These exercise the fixed labelled schema, not arbitrary documents or model accuracy.

**Optional SLM mode:** CLI-only, unaccepted proposal artifact with exact source grounding and six strict fields. The first real-model prompt failed: Markdown fences and an inserted currency symbol were rejected. A documented **post-hoc development prompt revision on the same sample** produced six valid grounded values, still `accepted: false`. Failed and successful development artifacts are both retained. This is not held-out evidence that the model generalizes.

## P3: Private Documentation Answer Desk

[Source and CLI instructions](../systems/documentation_desk/README.md)

**Accepted browser path:** sample/import JSON documents → ask supported question → inspect exact passage and offsets → ask unsupported question and abstain → explicit save/reload/resume → export/restore workspace.

**Observed browser evidence:** two documents imported; Pro subscription question returned the unchanged `$8 per month` passage from billing.md. Interstellar teleportation question abstained. Two-answer history survived save/reload/resume. Invalid imports surfaced an alert and preserved the existing corpus/history. Export download was triggered.

**Baseline evaluation:** 7/8 authored workflow outcomes; source-offset integrity 8/8. The missed answerable paraphrase remains a documented conservative abstention, not silently relabeled as success. Source-offset integrity does not establish semantic support or factual correctness.

**Optional SLM mode:** local model selects a retrieved passage; it cannot write a new factual answer. One real HTTP smoke selected `accounts.md#0` for the password-reset question and returned the correct unchanged 30-minute passage. Observed response time was about 0.76 seconds on the development machine, a single warm observation—not a latency benchmark. Model-mode history roundtrips without rerunning inference.

## Browser QA scope

All three products were tested individually in a real browser using synthetic data and DOM-first assertions. Each completed its main workflow, error recovery, persistence and export trigger checks. At 390×844, DOM layout measurements reported no horizontal overflow. Controls inspected had labels and keyboard focusability; errors/status used semantic feedback.

This is **not a complete WCAG audit**, screen-reader certification, cross-browser matrix or visual-regression suite. Browser download bytes were not inspected by the browser agent; Python/TypeScript export unit tests check serialization, audit/evidence consistency and CSV formula protection. Browser file-upload controls were not exercised by the QA agent; file reading handlers are separate from tested paste imports. No credentials, real customer data or employer data were used.

Read-only code review identified export-size roundtrip, Unicode-limit parity, silent-resume replacement and transport completion/deadline risks. Targeted regression tests and fixes accompany the implementation. See each system's tests and the validation commands below rather than treating a review as a safety certification.

## Validation

```bash
make check PY='uv run --no-project --offline python'
make web-test
uv run --no-project --offline python scripts/build_site.py
```

Final observed validation: **226 Python tests** (11 common, 164 system, 47 repository, 4 example) and **181 Node tests across all 33 browser apps** passed. All 33 apps built; the static gallery assembled successfully. The focused reviewer rechecked the five original defects and reported no remaining blocker within that scope.

`make check` runs standalone contracts, catalog checks, common/system/repository/example tests, reproducible fixture reports and generated README-index checks. `make web-test` builds and tests every browser app; each selected product has its own independent test suite. `build_site.py` assembles the static gallery after those builds. Generated `site/` is ignored and is not a publication.

## Optional real local-model setup

The application packages remain Python-stdlib-only. Model hosting is a **separate, optional developer environment**, not a hidden runtime dependency. Bring an already-reviewed, already-installed local model and runtime; no code here downloads model weights or chooses a new default.

For an existing Apple Silicon environment containing `mlx-lm`:

```bash
uv run --no-project --offline --python /path/to/model-env/bin/python python scripts/serve_local_mlx.py \
  --model-path /path/to/reviewed/local/model \
  --model-id explicit-local-alias --port 8187
```

Then use the product README's CLI model command with endpoint `http://127.0.0.1:8187/v1` and model `explicit-local-alias`. Core baseline setup does not require MLX. This bridge is loopback-only, serial and development-only; it has no authentication or production hardening. It rejects browser-origin POSTs, unknown model IDs, streaming, oversized input and unsupported routes. No CORS integration or browser SLM mode is claimed.

The installed upstream MLX server initially failed in a generation thread with a missing GPU stream; that failure caused safe abstention after timeout. Direct main-thread generation worked; the optional serial bridge keeps loading/generation on its main thread and was exercised through real HTTP. No existing environment was modified.

### Model used for local development smokes

- Meta Llama 3.2 3B Instruct, existing BF16 checkpoint distributed by Unsloth; no fine-tuned employer checkpoint or adapter.
- Base: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct
- Existing distribution revision: `006f5dcd1393c3add266de40994ba96225e9689d`, https://huggingface.co/unsloth/Llama-3.2-3B-Instruct
- Custom [Llama 3.2 Community License](https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/LICENSE), not MIT/Apache. No weights are redistributed or made a product default.
- Both shard SHA-256 values were rechecked before use: `13cbd6d16e927a0c5bad54102514e6e18b4a47b3a6eb911e39d678d328d19f55`, `7b770216613ac5c34d7c54bdff1fa616bc4e338a9d0b20af6303e48c295ee23c`.
- No new models, embeddings or dependencies were downloaded for model execution. No Chinese-origin model/vendor was used. These facts do not approve arbitrary model catalogs or transitive defaults.

## Data lifecycle and deployment limits

All local snapshots/exports are unencrypted. P1 autosaves; P2/P3 save explicitly. UI copy describes clearing memory versus deleting saved copies. Exports can contain full source documents or ticket text and must be handled accordingly. Audit replay detects inconsistent structure, not an attacker who edits both source and history. No shared-user access control, cloud fallback, automatic external submission or unrestricted tools.

GitHub Pages can serve the browser baselines only. CLI and model hosting require local/service execution. Publication, deployment and model redistribution require their own approval/review; none was performed here.
