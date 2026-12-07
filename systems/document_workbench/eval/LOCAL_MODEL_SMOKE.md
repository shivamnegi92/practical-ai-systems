# Local model smoke observation

This is one synthetic sample, not an accuracy evaluation or model recommendation.
The parent supplied an already-running bridge and identified its weights as
hash-verified Meta weights. This adapter session did not independently verify
weights or start/download a model. The API alias is not identity attestation.

## Exact CLI request

Run from the repository root with a new output path (existing outputs are refused):

```bash
uv run --no-project --offline python -m systems.document_workbench.app model-propose systems/document_workbench/sample.txt --endpoint http://127.0.0.1:8187/v1 --model reviewed-local-llama --max-tokens 512 --timeout 120 --output systems/document_workbench/eval/local-model-cli-response.json
```

Result: **exit 1, unavailable, accepted false**. The completion was returned and
preserved in `local-model-cli-response.json` under `model_response`:

- It surrounded the object with Markdown code fences, violating strict JSON-only output.
- It proposed total `$1,000.30`, but the source total is `1,000.30` without `$`.
  Even if fences were removed, that exact total string is not a source excerpt.
- The adapter did not relax the contract, fabricate evidence, or update canonical state.

The request uses a bounded configurable output budget of 512 tokens because this
server caps output at 512. Adapter maximum/default remains 1024; no server-specific
behavior or fallback was added.

## Additional preserved diagnostics

- `local-model-smoke.json`: first direct CLI attempt, unavailable before any
  completion was captured; generic transport/completion error does not establish why.
- `local-model-transport.json`: subsequent `/v1/models` response, HTTP 200 with alias.
- `local-model-response.json`: separate diagnostic HTTP request/response capture,
  HTTP 200. This diagnostic temporarily wrapped the transport in the test process
  only to preserve HTTP status/body; it did not modify production source.
- `local-model-observed-proposal.json`: adapter interpretation of that diagnostic
  completion, also unavailable.
- `local-model-cli-response.json`: final unmodified CLI adapter request, preserving
  the returned completion. This is the primary end-to-end observation.

Synthetic adapter tests cover compliant JSON and rejection paths. These live
observations show that this local model/server configuration did **not** satisfy
the proposal contract on this sample. They do not establish general model accuracy,
throughput, privacy guarantees, or a successful extraction product. Browser QA is
separate; no live model was integrated into the browser.

## Post-hoc development prompt revision (not held-out evaluation)

After observing the failures above, the parent tested a more explicit raw-JSON
prompt on this same sample and supplied that formulation. We added a failing
synthetic prompt-contract test, then revised the system prompt to require raw
JSON starting with `{` and ending with `}`, forbid backticks, and include one
synthetic few-shot example contrasting `Subtotal: $10.00` with `Total: 11.00`.
The revised prompt retains the untrusted-document instruction, missing/null rule,
fixed schema and no-invention requirement. Strict parsing, exact source matching,
money/date validation and canonical-state separation were **not relaxed**.

Exact subsequent command:

```bash
uv run --no-project --offline python -m systems.document_workbench.app model-propose systems/document_workbench/sample.txt --endpoint http://127.0.0.1:8187/v1 --model reviewed-local-llama --max-tokens 256 --timeout 120 --output systems/document_workbench/eval/local-model-prompt-revision.json
```

Observed result: **exit 0, status proposal, accepted false**, with all six exact
source strings and verified evidence spans. Subtotal was `$1,000.10`; total was
`1,000.30` without an inserted dollar sign. The raw returned completion is retained
under `model_response` in the new artifact. All prior failed artifacts are preserved.
No canonical review state was created or modified by this request.

This is **post-hoc prompt development on a previously observed sample**, not a
held-out benchmark or a controlled estimate of prompt improvement. The prompt,
few-shot context and output budget changed (512 to 256); their separate effects
were not isolated. One passing development example does not establish accuracy,
robustness, reproducibility across runs, or production readiness. Broader held-out
model evaluation and browser QA remain separate.
