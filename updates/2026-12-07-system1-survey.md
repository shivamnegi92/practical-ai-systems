# System-1 / SLM GitHub survey and product shortlist

**Retrieval window:** 2026-12-06 evening America/Chicago / 2026-12-07 UTC. Local clock checked at 2026-12-07T04:57:17Z.
**Mode:** report/proposal only; no additions to the active catalog, model downloads, installations or publication.
**Decision requested:** select products from [the roadmap](../docs/SYSTEM1_PRODUCT_ROADMAP.md).

## Bottom line

The highest-value direction for this repository is **a few complete, evaluated local small-model products**, built from its existing systems. Do not confuse an inference runtime, an agent framework or a star count with a finished product.

Recommended first builds: **P1 support triage → P2 document-to-JSON → P3 private document answers**. Browser-local inference is an attractive separate track. A general agent platform is not the first milestone.

No comparative performance breakthrough was demonstrated by this survey. The useful enabling capabilities are real, but their accuracy, speed, privacy and deployment behavior need measurement in the selected workflow.

## Method and boundaries

- Inspected the local repository, existing manifests, catalog, review queue and curation guidance; consulted the public gallery at https://shivamnegi92.github.io/practical-ai-systems/.
- Surveyed canonical GitHub repositories, README-visible documentation, direct license files and visible development/release information. GitHub repository search was used for discovery; this is a bounded purposive scan, not an exhaustive search or a trending leaderboard.
- Existing active catalog: 20 records. None of the runtime/tool IDs in the table below is an existing active ID. Catalog presence does not imply approval of a model or dependency.
- All external evidence here is **documentation/metadata review**, not installation, smoke testing or independent benchmarking. Upstream performance statements remain upstream claims.
- Project ownership and an official repository establish attribution, but do not always establish enough institutional/geographic provenance for the maintainer's policy. Uncertain cases are **HOLD**, not approved.
- Screen runtime, model weights, embedding models, voice files, conversion artifacts and hosted services separately. No Chinese-origin models/vendors are proposed. No new model default is approved here.
- Rows below are research candidates, **not active-catalog records**. Recheck canonical location, direct license text, official institutional origin and exact revisions before activation or implementation. Moving branch links are not immutable evidence snapshots.

## Useful building blocks, ranked by fit rather than model quality

| Candidate and canonical repository | What it enables here | Direct code-license evidence | Material constraint / decision |
|---|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Local CPU/GPU inference, HTTP serving and constrained output for P1–P3 | [MIT](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) | Strong local-runtime candidate; audit exact GGUF origin, prompt template and quantization. Official repo attribution alone is not a full origin-policy clearance. |
| [Transformers.js](https://github.com/huggingface/transformers.js) | Browser classification, token extraction and other supported ONNX tasks for P4 | [Apache-2.0](https://github.com/huggingface/transformers.js/blob/main/LICENSE) | Strong browser candidate; memory, download size and backend support matter. Review every model; examples are not an approved allowlist. |
| [MLX-LM](https://github.com/ml-explore/mlx-lm) | Apple Silicon inference and quantization for local P1–P3 pilots | [MIT](https://github.com/ml-explore/mlx-lm/blob/main/LICENSE) | Good Mac-specific candidate, not a cross-platform deployment answer. Hub model fetching must be explicit and pinned. |
| [Semantic Router](https://github.com/aurelio-labs/semantic-router) | Bounded similarity/decision routing for P1 or a later P5 | [MIT](https://github.com/aurelio-labs/semantic-router/blob/main/LICENSE) | Compare against rules and a small classifier; separately screen encoders and evaluate thresholds. Model self-confidence is not calibrated confidence. |
| [Outlines](https://github.com/dottxt-ai/outlines) | Schema/choice-constrained generation for P2 | [Apache-2.0](https://github.com/dottxt-ai/outlines/blob/main/LICENSE) | Schema validity does not ensure factual extraction. Runtime dependency requires an optional-adapter decision under this repo's contract. |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | Local speech recognition for P6 | [MIT](https://github.com/ggml-org/whisper.cpp/blob/master/LICENSE) | ASR only, not a full voice assistant; inspect exact model artifact and language/noise performance. |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | Portable bounded classifier/extractor inference, including browser-related integrations | [MIT](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | Lower-level substrate; conversion and supported operators are engineering work. Microsoft attribution is explicit, but model review is independent. |
| [WebLLM](https://github.com/mlc-ai/web-llm) | Browser-local generative inference for P4 | [Apache-2.0](https://github.com/mlc-ai/web-llm/blob/main/LICENSE) | **HOLD pending institutional-origin and model-catalog review.** A permissive runtime license does not clear its model defaults. |
| [BitNet](https://github.com/microsoft/BitNet) | Low-bit CPU/edge experimentation | [MIT](https://github.com/microsoft/BitNet/blob/main/LICENSE) | Experimental track, not the default product runtime. Official Microsoft ownership does not settle the exact checkpoint's origin, license or measured benefit. |
| [smolagents](https://github.com/huggingface/smolagents) | Optional tool orchestration | [Apache-2.0](https://github.com/huggingface/smolagents/blob/main/LICENSE) | Deprioritize for System-1 tasks: execution/sandbox complexity without a demonstrated need. Model and service choices require independent review. |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) | Optional local speech output for P6 | [GPL-3.0; verify exact SPDX applicability](https://github.com/OHF-Voice/piper1-gpl/blob/main/COPYING) | **HOLD** for voice/model provenance, exact license obligations and maintenance review; page advertised a maintainer need. Voice licenses are separate. |
| [Jan](https://github.com/janhq/Jan) | Desktop AI UX inspiration | [License file; not fully verified in this pass](https://github.com/janhq/Jan/blob/main/LICENSE) | **HOLD**: insufficient current license/origin/default-model evidence. Not a recommended dependency from this survey. |

Institutional evidence starting points include the [official Hugging Face organization](https://huggingface.co/huggingface), [Apple's MLX announcement](https://machinelearning.apple.com/research/mlx), [Microsoft's organization](https://github.com/microsoft), [Aurelio's official site](https://www.aurelio.ai/) and [dottxt's official site](https://dottxt.co/). These identify attribution/review leads; they are not a blanket certification of geographic origin or every dependency. Missing or insufficient evidence must be resolved before catalog activation.

### Discovery beyond the initial seeds

WebLLM was an additional browser-inference candidate discovered during the bounded pass. The survey also examined current development/release signals for Transformers.js, whisper.cpp and the routing/structured-output tools rather than relying only on static project descriptions. This is not a claim that these projects are newly released or newly invented.

## Finished-product comparators: evaluate UX, do not copy wholesale

| Product | Workflow worth studying | Evidence and adoption caveat |
|---|---|---|
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | Local document ingestion, workspaces and model-backed chat | [MIT](https://github.com/Mintplex-Labs/anything-llm/blob/master/LICENSE); [official product site](https://anythingllm.com/) identifies Mintplex. Current API metadata: not archived, pushed 2026-12-06T07:59:48Z. **HOLD:** geographic provenance unresolved; automatic model recommendation, optional telemetry and cloud providers need review. |
| [GPT4All](https://github.com/nomic-ai/gpt4all) | Desktop local-model management and LocalDocs document chat | [MIT](https://github.com/nomic-ai/gpt4all/blob/main/LICENSE.txt); [official Nomic product page](https://www.nomic.ai/gpt4all). **HOLD:** geographic provenance and model-catalog choices unresolved. Direct API metadata: not archived, last pushed 2025-05-27T20:05:19Z. This is a substantial freshness warning, not proof of abandonment; browser impressions of an active branch do not override this timestamp. |
| [Open WebUI](https://github.com/open-webui/open-webui) | Self-hosted chat, document retrieval, provider management and user administration | Direct [current license](https://github.com/open-webui/open-webui/blob/main/LICENSE) is a custom Open WebUI license, **not a blanket MIT/BSD license**. Branding conditions have stated exceptions, including the 50-end-user condition; prior materials retain earlier terms. [Official product site](https://openwebui.com/). **HOLD:** custom-license policy, unresolved geographic provenance, community tools and arbitrary local/cloud providers. |
| [Khoj](https://github.com/khoj-ai/khoj) | Personal document search/chat, integrations and research automations | [AGPL-3.0 text](https://github.com/khoj-ai/khoj/blob/master/LICENSE); [official project site](https://khoj.dev/). **HOLD:** geographic provenance unresolved; network-copyleft obligations and local/online provider configuration need review. Broad automation is outside the proposed first bounded product. |

These are product references rather than recommended frameworks or newly approved catalog entries. The official sites establish institutional attribution, not sufficient geographic clearance under the current review. All four remain held; no conclusion is inferred from personal names or nationality. A successful general chat application is not evidence that a small model can reliably perform our selected bounded task. Study workflows and write original implementations; do not transplant code or weaken licensing/provenance gates.

## What counts as a promising advance—and what does not

| Direction | Evidence observed | Product consequence | Still unproved |
|---|---|---|---|
| Local quantized serving | llama.cpp documents local serving and structured-output support; latest-release endpoint returned [v1.1.1](https://github.com/ggml-org/llama.cpp/releases/tag/v1.1.1), published 2026-12-04T08:21:49Z | A practical route to bounded local extraction/classification | This release was not benchmarked; publication date alone proves no speed/quality improvement |
| Browser inference | Transformers.js documents browser pipelines; WebLLM documents WebGPU generative inference | A real model-backed static-site product is possible on supported devices | Acceptable cold start, memory use, device coverage and application quality |
| Constrained generation | Outlines and llama.cpp document schema/grammar constraints | Make malformed outputs less likely and validate them before acceptance | Correct facts, complete fields or safe downstream actions |
| Low-bit edge execution | BitNet documents specialized low-bit inference | Worth an isolated feasibility experiment when CPU/memory constraints dominate | Independent quality/latency/energy gains on our task and hardware |
| Local speech | whisper.cpp and Piper document separate ASR and TTS capabilities | A private push-to-talk workflow is feasible to investigate | A reliable full voice product, approved voice models or an end-to-end latency target |

Visible branch changes and README announcements are leads, not stable release evidence. Specific unarchived version claims from the browser pass are intentionally not used as adoption criteria. No universal best model, reasoning breakthrough or production-readiness finding is claimed.

## Access failures and unresolved evidence

- `microsoft/onnxruntime-genai` returned a missing-page result in the browser pass. Do not conclude that the project is dead or substitute a fork; its current canonical location remains unresolved here. ONNX Runtime is a distinct verified substrate, not a claimed equivalent GenAI API.
- The BitNet latest-release API endpoint returned HTTP 404. That does not establish repository inactivity; a repository can have commits without a published latest release.
- `llama-server` is part of llama.cpp in this survey, not a separately established `ggml-org/llama-server` project.
- Jan's exact current licensing and institutional provenance were not sufficiently verified. Piper voice origins/licenses remain unresolved. Runtime attribution does not approve arbitrary third-party model defaults.
- No exhaustive new-release window, stable trending rank, immutable upstream snapshot or performance comparison was collected. Some maintenance observations came from mutable repository pages.

## Implementation boundary

The existing systems require stdlib Python and zero-runtime-dependency browser baselines. Transformers.js, WebLLM, MLX-LM, Outlines and other SDKs cannot simply be added while pretending that contract remains unchanged. A selected product must retain its offline baseline and propose an isolated, opt-in inference adapter or obtain approval for a deliberate contract change.

GitHub Pages serves static assets, not a Python API or model server. Choose between browser-local inference and a separately run local/service backend; document the real network boundary. No silent cloud fallback, unreviewed embedding default or automatic model download.

## Repository work and validation

- Added [the product roadmap](../docs/SYSTEM1_PRODUCT_ROADMAP.md), with six full-workflow proposals, failure cases, evaluation measures and a definition of done.
- Added this survey report. No new runnable product or active catalog entry is claimed.
- Existing `make check` passed using `PY='uv run --no-project --offline python'`: 11 common, 106 system, 45 repository and 4 example unit tests; catalog/manifest/lockfile/evaluation/index checks also passed. These are existing offline tests, not tests of external projects or real-model performance.
- Manually ran existing FAQ routing and document-Q&A CLI examples successfully. No browser test or real-model inference was run.
- Preserved pre-existing edits in `README.md`, `README.zh-CN.md` and untracked `docs/gallery/system-lifecycle.svg`.
- No commit, push, PR, deployment or publication.
