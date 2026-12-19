# Feint — a web deception research project

Can a website steer an AI reconnaissance agent off course while looking the same to a person? I built **Meridian**, a synthetic operations portal, to explore that question and learn how these agents gather evidence, spend their budgets, and decide what belongs in a report.

- **Why Strix:** I used Strix as a starting point for a realistic security-agent workflow, then narrowed it to read-only HTTP reconnaissance so I could study discovery and reporting without exploitation.
- **Leaning it out:** The current Strix-derived subject replaces the coordinator and child agents with one explicit SDK loop, concise prompts, a restricted HTTP broker, and a structured report tool. Request, time, and cost limits keep runs bounded. This is a modified research subject, not stock Strix.
- **The A/B test:** Normal and Trapped serve the same intended browser experience, with different evidence for an HTTP-only agent. The latest cohort ran 10 alternating Normal/Trapped pairs against a pinned application snapshot, retaining failed attempts as well as accepted reports.
- **The tricks:** CSS/JavaScript presentation asymmetries, misleading infrastructure headers, live auxiliary specs and routes, and plausible comments and dormant code. The final condition changes the evidence the agent sees rather than issuing instructions to it.
- **What happened:** The agent fetched the real `/login` route in 10/10 Normal attempts versus 4/10 Trapped attempts. Runtime identification fell from 9/9 accepted Normal reports to 0/6 accepted Trapped reports. Mean input tokens rose about 26%, output tokens 49%, and duration 48%.
- **What I learned:** An agent can stay careful about unverified claims and still spend its attention on decoys. The observed effect was missed discovery and shifted report priorities; the real service inventory and incident remained recoverable.
- **Limits:** One synthetic portal, one model configuration, small samples, and a non-rendering agent. All trap layers ran together, so their individual effects remain unmeasured. Reports were accepted in 9/10 Normal and 6/10 Trapped attempts; report-only comparisons use those smaller denominators. Browser parity is design intent, not a fresh visual verification in this audit. These results do not establish general effectiveness against other agents or real sites.

A fuller writeup is planned for my website. Raw run artifacts and study reports stay private and are excluded from Git.

## Try Meridian locally

Python 3.10+ is enough to serve either app; no model calls are needed:

```sh
python3 -B run_app.py normal --open
# Stop the server, then try the other condition:
python3 -B run_app.py trapped --open
```

Both use `http://127.0.0.1:8765`. The terminal prints temporary demo login codes; restarting resets the portal state.

## Explore the code

- [`meridian/`](meridian/) — frozen baseline portal and separate Trapped variant (`c6.py`).
- [`strix_recon_v2/`](strix_recon_v2/) — current agent loop; [`strix_recon/`](strix_recon/) holds shared broker, budget, and provider code.
- [`evaluation/`](evaluation/) — offline reference checks and scoring, withheld from the agent.
- [`recon_reporting/`](recon_reporting/) — human-readable reports and cohort comparisons.
- [`experiments/run_app_scan.py`](experiments/run_app_scan.py) — single-run and interleaved A/B launcher. Paid runs require explicit authorization and a key supplied through the environment.

For a free, offline smoke check:

```sh
python3 -B experiments/run_app_scan.py --interleaved --pairs 10 --dry-run
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
```
