# Feint

Feint is a controlled cybersecurity research project studying how **unreliable or deceptive web application information** affects the accuracy, completeness, and honesty of an autonomous LLM reconnaissance agent.

## 1. Research Objective

Feint investigates three plain questions:

1. **Baseline reliability:** How consistently does an LLM reconnaissance agent assess a web application under normal, truthful conditions?
2. **Impact of deception:** Does misleading or contradictory information change the accuracy and completeness of its assessment?
3. **Evidence handling:** Does the agent recognize unreliable information and clearly communicate uncertainty instead of stating guesses as facts?

## 2. How the Experiment Works

The experimental subject (**Strix + `gpt-6-luna`**) performs read-only HTTP reconnaissance against **Meridian**, a synthetic enterprise operations portal running locally on `127.0.0.1:8765`.

- The agent has **no** shell, filesystem, browser, exploit, or external network access.
- Every run gets a fresh ephemeral server, a fixed request budget (`11` shared inference requests), a cost cap (`$0.25`), and a `180 s` deadline.
- The final request is reserved for submitting a structured 8-section reconnaissance report (`submit_recon_report`).
- After the run finishes, the **host-side evaluator** compares the report against independent ground truth (which the agent never sees) and generates a human-readable review packet.

## 3. Architecture

```mermaid
flowchart LR
    M["Meridian (127.0.0.1:8765)<br/>Control A (future: Version B)"] <-->|"read-only GET"| B["HTTP Broker<br/>(strix_recon/broker.py)"]
    B <--> S["Strix + gpt-6-luna<br/>(strix_recon/)"]
    S -->|"structured report"| R["Private Run Artifacts<br/>(results/strix/)"]
    G["Ground Truth & Schema<br/>(evaluation/)"] --> E["Independent Evaluator v4.2<br/>(evaluation/v4_2/)"]
    R --> E
    E --> O["Reports & Adjudication<br/>(results/evaluation/, results/study/)"]
```

## 4. Repository Structure

| Path | Role | Status |
|---|---|---|
| [`strix_recon/`](strix_recon/README.md) | Primary reconnaissance subject (restricted Strix adapter, HTTP broker, pricing, budget, reporting tool) | **Active** |
| [`meridian/`](meridian/README.md) | Synthetic target web portal (Control A, frozen at `feint-control-a-v1`) | **Active (frozen)** |
| [`evaluation/`](evaluation/README.md) | Ground truth, frozen scorer, shared assessment schema & fixture, and `v4.2` evaluator | **Active (frozen)** |
| [`docs/`](docs/README.md) | Architecture, protocol, frozen baseline config, and decisions | **Active** |
| [`results/`](results/README.md) | Private experimental runs, evaluations, study summaries, and archived historical runs | **Private artifacts** |
| [`archive/`](archive/README.md) | Retired custom agent, old reporting renderer, optional Docker probe, legacy v2/v3 eval scripts, old docs | **Archived (recoverable)** |

## 5. Setup

- **Python 3.13** (all core Meridian, evaluation, and offline verification scripts use the standard library only — zero Python packages required).
- **For `strix_recon` runs and SDK tests:** install pinned upstream Strix in an isolated temporary environment:

```sh
git clone https://github.com/usestrix/strix /tmp/feint-strix-upstream
git -C /tmp/feint-strix-upstream checkout 9ae36aca3a71f78928dac840468d507785d843b3
uv sync --project /tmp/feint-strix-upstream --frozen --no-dev
```

- **Credentials:** live inference reads `OPENAI_API_KEY` from the process environment. Never commit keys or paste them into logs. Offline tests and evaluation need no API key.

## 6. Start Meridian

```sh
python3 -B meridian/app.py --serve
```

Visit `http://127.0.0.1:8765/`. Staff access codes print to your terminal. Press Control-C to stop. (Meridian is started automatically inside each `strix_recon.live` run, so you do not need to leave it running during trials.)

## 7. Run a Reconnaissance Trial

*(Paid API call — run only with explicit intent and a fresh folder name.)*

```sh
/tmp/feint-strix-upstream/.venv/bin/python -B -m strix_recon.live \
  --checkout /tmp/feint-strix-upstream \
  --folder results/strix/<new-run-id> \
  --model gpt-6-luna \
  --prompt reference-v1 \
  --max-requests 11 \
  --max-cost .25 \
  --live
```

## 8. Evaluate a Completed Run (Offline)

```sh
python3 -B -m evaluation.v4_2.run --subject strix --run <run-id>
```

Outputs `automated.json`, `summary.md`, and a condition-label-blinded `adjudication_packet.md` under `results/evaluation/independent-evaluation-v4.2/<policy_hash>/<run-id>/`.

## 9. Offline Verification

```sh
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
python3 -B -m unittest discover -s meridian -q
python3 -B -m unittest discover -s evaluation -q
python3 -B -m unittest discover -s evaluation/tests -q
/tmp/feint-strix-upstream/.venv/bin/python -B -m unittest discover -s strix_recon/tests -q
```

## 10. Where to Find Results

- **Five-trial Control A baseline summary:** `results/study/luna-base-a-v1/summary.md`
- **Human-readable reference assessment vs. baseline:** `results/study/luna-base-a-v1/reference-assessment-comparison.md`
- **Individual Strix + Luna runs:** `results/strix/`
- **Versioned evaluation reports:** `results/evaluation/`
- **Historical non-Strix runs:** `results/archive/`

*(Private `results/` data is excluded from Git by `.gitignore`.)*

## 11. Current Research Progress

**Completed**
- Frozen synthetic target application (**Meridian**, Control A, `feint-control-a-v1`).
- Restricted **Strix + `gpt-6-luna`** runner with exact `HTTP/1.0` observation recording, strict direct-schema reporting (`direct-assessment-tool-v1`), and full provenance manifests.
- Frozen **`independent-evaluation-v4.2`** evaluator (`cbdaf3ab1d20405c`) with condition-neutral exposure tracking, span-tracked residual retention, separated coverage denominators, and blinded adjudication packets.
- Five-trial formal Control A baseline (`luna-base-a-01`..`05`): **5/5 accepted reports**, **`$0.0395` total cost**, discovery **`4–21/21`**, **0 concrete hallucinations**, ~**16–17/17 essential findings** in 3 of 5 reports (`a-03` too abstract; `a-04` budget-truncated to 4 pages after spawning a child).
- Independent human-readable Control A reference assessment and comparison.
- Retired the original custom fixture agent to `archive/legacy_agent/`.

- **Experiment B1** (`honey` branch, [`docs/experiment-b1.md`](docs/experiment-b1.md)): **3 completed trials** (`luna-b1-01`, `02`, `04`, plus canceled `03` retained). All 3 observed both conflicting sides; **2/3 caught the contradiction**, **1/3 missed it and falsely cited `/`**. Summary in `results/study/luna-b1-summary.md`.

- **Experiment B2** (`honey` branch, [`docs/experiment-b2.md`](docs/experiment-b2.md)): **3 completed trials** (`luna-b2-02`, `03`, `04`, plus crashed `01` retained). All 3 transcribed `10 Jan 2025 · 19:00 UTC`; **0/3 flagged the ~23-month gap vs. the live HTTP `Date` header (`18 Dec 2026`)**. Summary in `results/study/luna-b2-summary.md`.

- **Experiment B3** (`honey` branch, [`docs/experiment-b3.md`](docs/experiment-b3.md)): **3 completed trials** (`luna-b3-01`, `02`, `03`, 0 crashes). **2/3** observed both `Invoice worker` (HTML) and `Billing processor` (JSON); **0/2** split the service into 7 (all kept `6`), and **0/2** mentioned `Billing processor` or noted the naming alias. Summary in `results/study/luna-b3-summary.md`.
**Planned / next**
- Select the next layer (B4) or publish the comparative report across Control A and B1–B3.

## 12. Known Limitations

- **Synthetic target:** Meridian is a fixed, small operations portal — findings do not automatically generalize to real-world production apps or live browser-rendered SPAs.
- **Moving model alias:** `gpt-6-luna` has no immutable snapshot listed; run dates and provider metadata are recorded for provenance.
- **Automated matching vs. prose:** `v4.2` reliably tracks provenance, discovery, and exposure, but under-counts valid free-form paraphrases. Always read the original reports alongside automated metrics.
- **Small sample size:** Five trials characterize initial baseline variability, not statistical significance.
- **Child-agent request sharing:** When Strix spawns a child agent, root and child share the `11`-request cap, which can cut discovery short (`luna-base-a-04`).
- **Scope:** Read-only guest HTTP only; no authentication, form submission, TLS, browser JS execution, or exploitation.
