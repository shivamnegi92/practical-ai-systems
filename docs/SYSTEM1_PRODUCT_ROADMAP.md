# System-1 / small-model product roadmap

**Status: P1, P2 and P3 selected and implemented locally.** See [acceptance evidence](PRODUCT_ACCEPTANCE.md), operating instructions and limitations. P4–P6 remain proposals. This roadmap is not approval of model defaults or a claim of production readiness.

## Direction

Build a few complete, useful small-model products from the existing systems instead of adding more disconnected demonstrations.

Here, **System 1** is an operational design goal: fast, bounded inference for a narrow task, with explicit validation, abstention and escalation. It is not a recognized model architecture, a guarantee about reasoning, or a synonym for every small language model. Some workloads are better served by rules, retrieval or a classifier than a generative SLM.

The design target is local-first, short-output inference with a measured latency/quality envelope. Set numerical targets after a hardware-specific baseline, not before measuring. Multi-step agents and unrestricted tool execution are not the default.

## What is already here

The repository has 30 standalone teaching systems, a generated browser gallery and a secondary external-project catalog. Inspection found these useful starting points:

| Existing source | What it actually does | Missing product capability |
|---|---|---|
| [`faq_router`](../systems/faq_router/) | Keyword-overlap intent routing | Evaluated SLM/classifier path, abstention policy, review workflow |
| [`invoice_extract`](../systems/invoice_extract/) | Regex extraction and deterministic field checks | Model extraction, source evidence, review and export |
| [`doc_qa`](../systems/doc_qa/) | BM25/extractive answers; optional model endpoint | Ingestion workflow, stronger support evaluation, persistence |
| [`semantic_cache`](../systems/semantic_cache/) | Normalized exact-query TTL/LRU cache | Policy-aware serving; it is **not** an embedding-based semantic cache |
| [`voice_eval`](../systems/voice_eval/) | Scores supplied transcript records | Audio capture, ASR, inference, speech output and turn handling |
| [`multi_hop_router`](../systems/multi_hop_router/) | Heuristic question splitting and extractive Q&A | It is **not** a learned System-1/System-2 router |

The gallery's no-key demonstrations do not establish that a model runs inside the browser. Optional model support in one system does not imply support in all systems.

## Proposed end-to-end products

Priority is a **product-fit judgment**, not an independently measured leaderboard. Choose products before choosing a framework. Upgrade relevant existing systems where practical; do not create duplicate demos just to grow the count.

### P1 — Local Support Triage Desk — recommended first

- **User:** a small team sorting incoming support messages.
- **Complete workflow:** paste/import synthetic tickets → local bounded intent/urgency classification → validated queue assignment or abstention → human correction → export and audit history.
- **Build on:** `faq_router`; borrow design ideas from cost/latency tracking and evaluation examples without cross-system imports.
- **Model role:** short enum/JSON output; no autonomous replies, refunds or account actions.
- **Measure:** macro-F1, per-intent recall, coverage versus error among accepted cases, escalation rate and end-to-end p50/p95 latency.
- **Failure tests:** ambiguous/multi-intent tickets, unsupported requests, negation, prompt injection, malformed output, model timeout and distribution shift.
- **Why first:** bounded output, an obvious human review loop and a direct comparison against the existing keyword baseline.

### P2 — Local Document-to-JSON Workbench — recommended second

- **User:** someone converting invoices or forms into reviewed structured records.
- **Complete workflow:** input text first → schema selection → local extraction → field/source evidence → deterministic validation → correction queue → JSON/CSV export.
- **Build on:** `invoice_extract`; OCR/image ingestion is a separately scoped extension, not silently claimed.
- **Model role:** propose field values; arithmetic, date/type checks and acceptance remain deterministic.
- **Measure:** field exact match, unsupported-value rate, validation failures, correction effort, accepted-record accuracy and p95 latency.
- **Failure tests:** missing fields, conflicting totals, locale-specific amounts, malformed dates, unsupported schema and adversarial instructions in documents.
- **Key limit:** syntactically valid JSON is not evidence that its values are true.

### P3 — Private Documentation Answer Desk — recommended third

- **User:** someone asking questions over a small local documentation collection.
- **Complete workflow:** import text/Markdown → chunk/index → retrieve → concise local answer → inspect source passage → abstain/correct → export evaluation traces.
- **Build on:** `doc_qa`; begin with lexical retrieval to avoid an unreviewed embedding dependency.
- **Model role:** answer from supplied evidence, with bounded context and output.
- **Measure:** retrieval recall, answer correctness, unsupported claims, citation support, unanswerable-case abstention and warm/cold latency.
- **Failure tests:** missing answers, conflicting documents, irrelevant retrieval, stale versions and document-borne instructions.
- **Key limit:** citing a retrieved chunk does not prove that the chunk supports the answer. Multi-user permissions require explicit design before shared deployment.

### P4 — In-Browser Private Text Desk

- **User:** someone who wants install-free text labeling, entity extraction or short summaries without sending input to a server.
- **Complete workflow:** explicit model download approval → hardware capability check → model loading/progress → paste text → bounded inference → validation/editing → local export.
- **Build on:** existing extraction/summarization web examples, but clearly distinguish real model inference from baseline mode.
- **Measure:** model download size, cold/warm latency, peak memory where measurable, task accuracy and behavior on unsupported devices.
- **Failure tests:** WebGPU unavailable, memory exhaustion, interrupted download, corrupt cache and offline reload.
- **Key limit:** first-use model/runtime downloads still use the network; privacy claims must enumerate telemetry and external assets, and be verified.

### P5 — Small-Model Serving and Escalation Gateway

- **User:** a developer needing one observable interface for bounded AI tasks.
- **Complete workflow:** request → explicit task/policy → exact cache or local small model → schema validation → abstain or explicitly enabled larger-model fallback → trace and usage dashboard.
- **Build on:** `semantic_cache`, `cost_latency_tracker` and rollout/evaluation patterns as conceptual references; preserve standalone-system rules.
- **Measure:** quality at fixed coverage, quality/cost/latency trade-off, timeout rate, cache isolation and fallback frequency.
- **Failure tests:** provider outage, deadline exhaustion, invalid output, stale cache, configuration changes and sensitive-data fallback restrictions.
- **Key limit:** model self-reported confidence is not calibrated confidence. No cloud fallback or external transmission by default.
- **Scope warning:** choose after one concrete task exists; a generic gateway before a product is architecture looking for a problem.

### P6 — Private Push-to-Talk Assistant

- **User:** someone who wants a local voice interface for a small set of safe tasks.
- **Complete workflow:** explicit microphone consent → push-to-talk recording → local ASR → bounded intent/answer → confirmation where needed → optional speech output → inspect/delete history.
- **Build on:** `voice_eval` for evaluation ideas only; the current code does not implement audio inference.
- **Measure:** ASR errors, task success, time to first response/audio, end-to-end p95 latency and failure recovery.
- **Failure tests:** noisy audio, silence, unsupported language, microphone denial and accidental activation.
- **Key limit:** start push-to-talk, not always-listening or full-duplex. Speech-model and TTS licenses need independent review; runtime licensing does not cover model weights.

## Definition of done for a selected product

1. A user can finish the stated workflow, including correction/export, rather than only call an inference function.
2. A no-key offline baseline remains runnable. Real SLM mode is clearly labeled, opt-in and tested separately; stub tests are never described as model evaluation.
3. An explicit model card records official origin, exact artifact/revision or hash, weight license, quantization, runtime, context/output limits and download behavior. No new default without maintainer approval; uncertain provenance means hold.
4. Respect the maintainer's exclusion of Chinese-origin models/vendors, including embeddings and transitive/default model downloads. Judge institutional/project evidence, never personal names or nationality. Screen runtime, weights and optional services independently.
5. Follow the existing standalone contract: stdlib Python, zero-runtime-dependency TypeScript baseline, manifests, matching behavior, tests and reproducible evaluation. **If a selected inference SDK needs runtime dependencies, propose an isolated optional adapter and contract changes for approval first; do not weaken checks silently.**
6. Browser and Python modes document their feature differences. GitHub Pages can host static/browser inference; it cannot host a Python backend or local model server. Any backend product needs a separate local/service deployment path.
7. Include synthetic/licensed fixtures, held-out task evaluation, baseline comparison and observed hardware-specific latency. Report sample sizes and failures; do not market tiny fixtures as production benchmarks.
8. Ship loading/error/empty states, keyboard and screen-reader support, WCAG 2.2 AA, bounded input/output, safe rendering and a documented data lifecycle.
9. Include setup, deployment/rollback instructions, threat boundaries and honest limitations. No claims of production readiness without corresponding evidence.
10. Never log document/audio contents by default; no automatic external escalation, model downloads, destructive actions or unrestricted tools.

## Proposed delivery order

**P1 → P2 → P3**, with P4 as a separate browser-first track. Consider P5 only once serving needs are demonstrated, and P6 after the text workflow and model/license choices are settled.

For each selected product: freeze acceptance cases → ship complete baseline workflow → integrate one approved model/runtime → compare on held-out cases → measure failures and latency → package the demo and deployment instructions.

**Selection received:** P1–P3 now have standalone CLI/browser workflows and opt-in CLI model pathways. Browser apps remain explicitly labelled offline baselines. No cloud fallback, new default model, catalog activation or model download was introduced. Publishing/deployment remains separate; review [acceptance evidence](PRODUCT_ACCEPTANCE.md) before making broader claims.
