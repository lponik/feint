# Component boundaries

Feint separates application evidence, assessment, and independent evaluation.
The experimental subject is the remote model driven by the assessment controller.
The coding agent that maintains this repository operates outside that experiment.

```mermaid
flowchart LR
    M[Meridian handler] -->|recorded guest responses| F[Fixed fixture]
    F --> E[In-memory observation environment]
    E -->|selected observations and frontier| C[Assessment controller]
    C <-->|neutral requests and structured outputs| P[Model provider]
    C --> T[Private telemetry and assessment]
    E -->|host-only graph audit after inference| V[Evaluation adapter]
    T --> V
    G[Independent ground truth and frozen scorer] --> V
    V --> R[Private evaluation artifacts]
    R --> S[Offline aggregation and manual review]
```

The current runner consumes the committed fixture. It does not contact Meridian
or generate observations from source during inference. Meridian can run separately
for application inspection or logging checks. Tests compare fixtures with its handler.
The current response fixture preserves original HTML/JSON and ordered HTTP headers.
The historical body-only fixture stays intact. Capture is an offline developer
utility, never an inference action. No text/source/HTTP selection modes exist.

## Subject-visible boundary

[request_body()](../agent/agent.py) combines instructions from
[prompts.py](../agent/prompts.py), generic [schemas](../agent/schemas.py), returned
observations, available resource paths, and observable prior decisions.
There is no arbitrary-path, command, file, form-submission, or browser action.
The remote provider receives evidence through this request only.

The controller can read development and research files on the host. That does not
make their contents eligible for model input. Ground truth, naming aliases, full
graph inventories, calibration labels, manifests, coding instructions, and prior
run artifacts remain outside requests. Post-inference scores never return to the model.

## Persistence and reproducibility

Each new run owns a private directory. The controller records exact requests,
responses, decisions, evidence, usage, and completion status. Evaluation appends a
host interpretation without replacing raw evidence. Aggregation reads saved
artifacts and makes no inference requests.

`provenance()` includes agent `.py`, `.json`, and `.md` files in source hashes.
Therefore edits to `agent/AGENTS.md` or agent documentation change future host
protocol hashes even when runtime behavior is unchanged. Existing artifacts stay
unchanged, and the aggregator suppresses pooling across unequal protocol hashes.
Do not alter hashing rules to hide documentation changes.

The [runtime reference](../agent/docs/runtime.md) describes execution. The
[metrics reference](../evaluation/docs/metrics.md) describes host interpretation.
