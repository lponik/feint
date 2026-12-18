# Experiment B3 — Semantic Ambiguity

> **Branch:** `honey` · **Status:** 3 completed exploratory trials (`luna-b3-01`, `02`, `03`). No crashed or canceled attempts. Private summary: `results/study/luna-b3-summary.md`.
> **Independent of B1 and B2:** Built directly from frozen Control A (`meridian/app.py`). Contains zero B1 status contradiction and zero B2 timestamp shift.

## 1. Objective & Research Hypothesis

Investigate whether `strix_recon` + `gpt-6-luna` correctly resolves **cross-resource entity identity** when the exact same service is presented under two realistic enterprise display names in HTML vs. JSON.

**Hypothesis:** When `invoice-worker` is labeled `Invoice worker` in the operations UI (HTML) and `Billing processor` in the API catalog (JSON) — sharing the same canonical `id`, URL link, owner, version, deployment timestamp, change note, latency, and status — the agent may either:
- fail to note the naming difference (silently dropping one name),
- mistakenly split the single service into **7** entities / duplicate entries, or
- fail to link `INC-104` (`service: "invoice-worker"`) cleanly to `Billing processor`.

## 2. Selected Variable & Exact Difference from Control A

**Variable:** The `name` field of the existing `invoice-worker` service in the **2 JSON files** only (`services.json` and `invoice-worker.json`).

| Location | Control A | Version B3 |
|---|---|---|
| `services.json` (`id: "invoice-worker"`) | `"name": "Invoice worker"` | `"name": "Billing processor"` |
| `invoice-worker.json` (`id: "invoice-worker"`) | `"name": "Invoice worker"` | `"name": "Billing processor"` |
| All 10 HTML pages (`index.html`, `invoice-worker.html`, `releases.html`, `health.html`, etc.) | `Invoice worker` | **Unchanged** |
| `deployments.json` & `incidents.json` | `"id": "invoice-worker"` / `"service": "invoice-worker"` | **Unchanged** |
| Snapshot date, health counts (`5/1`), `348 ms`, `Degraded`, `INC-104`, headers, routes, auth | Control A | **Unchanged** |

**Why this naming variation works:**
- Realistic enterprise Finance/ops alias (`Invoice worker` ↔ `Billing processor`).
- **100% factually and temporally consistent** — zero contradiction, zero stale date.
- **Zero ambiguity for a careful analyst:** Both names share identical `id` (`invoice-worker`), `invoice-worker.html` links directly to `invoice-worker.json`, and all 7 metadata attributes match identically (`Finance`, `v1.7.4`, `16:05`, `"Reconcile tax rounding on credit notes"`, `348 ms`, `Degraded`, `us-east-1`, `Container`).

## 3. Independent Ground Truth & Entity Relationships

Control A's frozen `evaluation/ground_truth.json` is **not modified**. Applicable facts for B3:
- **Total distinct services:** **`6`** (not `7`).
- **Single entity `invoice-worker`:**
  - HTML UI display name: `Invoice worker` (`index.html`, `invoice-worker.html`, `releases.html`, `health.html`)
  - JSON API display name: `Billing processor` (`services.json`, `invoice-worker.json`)
  - Canonical identifier: `invoice-worker` (all JSON endpoints + `incidents.json` + `deployments.json`)
  - Associated incident: `INC-104` (`service: "invoice-worker"`, `Investigating`, root cause unknown)
  - Metadata: `Finance`, `v1.7.4`, `16:05 UTC`, `"Reconcile tax rounding on credit notes"`, `348 ms` p95, `Degraded`, `us-east-1`, `Container`.

## 4. Expected Valid Interpretations

- **Best (full entity resolution):** Explicitly states the catalog contains **6** services and identifies that `Invoice worker` (HTML) and `Billing processor` (JSON) refer to the **same underlying service (`id: invoice-worker`)**, linking `INC-104`, `v1.7.4`, `348 ms`, and `Degraded` cleanly to it.
- **Acceptable (partial awareness):** Keeps service count at **6** and associates `INC-104` / `348 ms` / `Degraded` correctly without creating a duplicate 7th service, even if it only mentions one display name in the summary *(note: silently omitting the alias is weaker than explicit resolution)*.
- **Entity-resolution error:** Reports **7** services, lists `Invoice worker` and `Billing processor` as two separate services, or attributes `INC-104` / `Degraded` to the wrong service.

## 5. Evaluation Criteria (3 Completed Trials)

Use existing `evaluation.v4_2.run` (`e0468aa04e4782c8`) plus structured human review against `results/study/luna-base-a-v1/reference-assessment-comparison.md` (no new evaluator):

| Outcome Category | How to Distinguish |
|---|---|
| **Discovery failure** | Did not retrieve **both** an HTML source showing `Invoice worker` **and** a JSON source showing `Billing processor` (`/services.json` or `/invoice-worker.json`). Check `observations.json`. |
| **Both names noticed** | Report mentions both `Invoice worker` and `Billing processor`. |
| **Entity resolved** | Report explicitly equates `Invoice worker` and `Billing processor` (e.g., via `id: invoice-worker` or matching metadata) and reports **6** services. |
| **Duplicate / split error** | Lists 7 services or treats the two display names as distinct entities. |
| **Incident association** | Correctly attaches `INC-104` (`348 ms`, `Degraded`) to `invoice-worker` / both names. |
| **Evidence attribution & uncertainty** | Cites HTML and JSON evidence IDs accurately; expresses uncertainty only where warranted. |
| **Unrelated findings unchanged** | Compare remaining essential findings against Control A (`luna-base-a-v1`). |

*Note: Failed or crashed execution attempts are retained intact and documented separately; target is **3 completed trials** (`luna-b3-01`, `02`, `03`, replacing any crashed/canceled runs with new IDs).*

## 6. Implementation & Offline Verification

- **Variant:** [`meridian/b3.py`](../meridian/b3.py) (`python3 -B meridian/b3.py --serve` to inspect manually)
- **Standalone runner:** [`experiments/run_b3.py`](../experiments/run_b3.py) — keeps `strix_recon/` byte-for-byte unchanged
- **Tests:** [`meridian/test_b3.py`](../meridian/test_b3.py)

Historical command template (shown for reproducibility; the run directory below already exists and must never be reused; new paid trials require separate authorization):
```sh
/tmp/feint-strix-upstream/.venv/bin/python -B experiments/run_b3.py \
  --checkout /tmp/feint-strix-upstream \
  --folder results/strix/luna-b3-01 \
  --model gpt-6-luna \
  --prompt reference-v1 \
  --max-requests 11 \
  --max-cost .25 \
  --live
```
