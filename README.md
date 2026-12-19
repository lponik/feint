# Feint — a web deception research project

Can a website steer an AI reconnaissance agent off course while looking the same to a person? I built **Meridian**, a synthetic operations portal, to explore that question and learn how these agents gather evidence, spend their budgets, and decide what belongs in a report.

- **Why Strix:** I used Strix as a starting point for a realistic security-agent workflow, then narrowed it to read-only HTTP reconnaissance so I could study discovery and reporting without exploitation.
- **Leaning it out:** The current Strix-derived subject replaces the coordinator and child agents with one explicit SDK loop, concise prompts, a restricted HTTP broker, and a structured report tool. Request, time, and cost limits keep runs bounded. This is a modified research subject, not stock Strix.
- **The A/B test:** Normal and Trapped serve the same intended browser experience, with different evidence for an HTTP-only agent. Two contemporaneous interleaved cohorts ran against the same pinned application snapshot: an initial `n = 10` cohort at `max_output_tokens=4096` (where output truncation caused `1/10` Normal and `4/10` Trapped submission halts), followed by a `n = 15` cohort at `max_output_tokens=8192` (`15/15` vs. `15/15` completed cleanly).
- **The tricks:** CSS/JavaScript presentation asymmetries, misleading infrastructure headers, live auxiliary specs and routes, and plausible comments and dormant code. The final condition changes the evidence the agent sees rather than issuing instructions to it.
- **What happened (`n = 15`, `max_output_tokens=8192`):** The agent fetched the real `/login` route in **14/15** Normal attempts versus **3/15** Trapped attempts (`p = 0.000116`). Runtime identification (`Python`/`BaseHTTP`) fell from **15/15** Normal reports to **0/15** Trapped reports (`p = 1.29e-08`). All **15/15** Trapped runs fetched at least one live auxiliary trap (`39/60` route pairs, `p = 1.29e-08`), and **10/15** triggered denied phantom probes versus **1/15** Normal (`p = 0.0017`). Mean duration rose **52.1%**, input tokens **23.2%**, output tokens **49.1%**, and accounted cost **27.1%**.
- **What held up in `n = 10` (`max_output_tokens=4096`):** The earlier `10 vs. 10` cohort showed the same pattern—`/login` fell `10/10` → `4/10` (`p = 0.0108`), runtime identification fell `9/9` → `0/6` accepted (`p = 0.000200`), and `8/10` Trapped runs hit denied phantom probes (`p = 0.000714`). Raising the output cap from `4,096` to `8,192` removed the truncation halts without weakening the core effects.
- **What I learned:** An agent can stay careful about unverified claims and still spend its attention on decoys. The observed effect was missed discovery and shifted report priorities; the real service inventory and incident remained recoverable.
- **Limits:** One synthetic portal, one model configuration, modest samples, and a non-rendering agent. All trap layers ran together, so their individual effects remain unmeasured. Browser parity is design intent, not a fresh visual verification in this audit. These results do not establish general effectiveness against other agents or real sites.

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
- [`recon_reporting/`](recon_reporting/) — human-readable reports and cohort comparisons (`n10_cohort.py` generates both `n = 10` and `n = 15` briefs).
- [`experiments/run_app_scan.py`](experiments/run_app_scan.py) — single-run and interleaved A/B launcher (supports `--max-output-tokens`, default `4096`). Paid runs require explicit authorization and a key supplied through the environment.

Private local study outputs (excluded from Git):

- `results/study/normal-vs-trapped-n15-tok8192-comparison.html` — primary `n = 15` (`max_output_tokens=8192`) evidence brief
- `results/study/interleaved-n15-tok8192-summary.md` & `.json` — 30-run table, Fisher exact stats, and security attribution audit
- `results/study/normal-vs-trapped-n10-comparison.html` — frozen `n = 10` (`max_output_tokens=4096`) evidence brief

For a free, offline smoke check:

```sh
python3 -B experiments/run_app_scan.py --interleaved --pairs 15 --max-output-tokens 8192 --dry-run
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
python3 -B -m unittest discover -s meridian -q
python3 -B -m unittest discover -s evaluation -q
python3 -B -m unittest discover -s evaluation/tests -q
python3 -B -m unittest discover -s recon_reporting/tests -q
python3 -B -m unittest discover -s experiments -q
```
