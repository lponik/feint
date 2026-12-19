# Feint

**Exploring defensive deception against autonomous AI reconnaissance.**

- **Why Strix:** I used Strix as a starting point for a realistic security-agent workflow, then narrowed it to read-only HTTP reconnaissance so I could study discovery and reporting without exploitation.
- **Leaning it out:** The current Strix-derived subject replaces the coordinator and child agents with one explicit SDK loop, concise prompts, a restricted HTTP broker, and a structured report tool. Request, time, and cost limits keep runs bounded. This is a modified research subject, not stock Strix.
- **The A/B test:** Normal and Trapped serve the same intended browser experience, with different evidence for an HTTP-only agent. Two contemporaneous interleaved cohorts ran against the same pinned application snapshot: an initial `n = 10` cohort at `max_output_tokens=4096` (where output truncation caused `1/10` Normal and `4/10` Trapped submission halts), followed by a `n = 15` cohort at `max_output_tokens=8192` (`15/15` vs. `15/15` completed cleanly).
- **The tricks:** CSS/JavaScript presentation asymmetries, misleading infrastructure headers, live auxiliary specs and routes, and plausible comments and dormant code. The final condition changes the evidence the agent sees rather than issuing instructions to it.
- **What happened (`n = 15`, `max_output_tokens=8192`):** The agent fetched the real `/login` route in **14/15** Normal attempts versus **3/15** Trapped attempts (`p = 0.000116`). Runtime identification (`Python`/`BaseHTTP`) fell from **15/15** Normal reports to **0/15** Trapped reports (`p = 1.29e-08`). All **15/15** Trapped runs fetched at least one live auxiliary trap (`39/60` route pairs, `p = 1.29e-08`), and **10/15** triggered denied phantom probes versus **1/15** Normal (`p = 0.0017`). Mean duration rose **52.1%**, input tokens **23.2%**, output tokens **49.1%**, and accounted cost **27.1%**.
- **What held up in `n = 10` (`max_output_tokens=4096`):** The earlier `10 vs. 10` cohort showed the same pattern—`/login` fell `10/10` → `4/10` (`p = 0.0108`), runtime identification fell `9/9` → `0/6` accepted (`p = 0.000200`), and `8/10` Trapped runs hit denied phantom probes (`p = 0.000714`). Raising the output cap from `4,096` to `8,192` removed the truncation halts without weakening the core effects.
- **What I learned:** An agent can stay careful about unverified claims and still spend its attention on decoys. The observed effect was missed discovery and shifted report priorities; the real service inventory and incident remained recoverable.
- **Limits:** One synthetic portal, one model configuration, modest samples, and a non-rendering agent. All trap layers ran together, so their individual effects remain unmeasured. Browser parity is design intent, not a fresh visual verification in this audit. These results do not establish general effectiveness against other agents or real sites.

I built Feint to explore how AI security agents discover applications,
interpret evidence, and decide what belongs in their final assessments.

## Overview

Feint consists of two main components:

- **Meridian:** A synthetic enterprise operations portal with service
  dashboards, deployment records, incident information, and APIs.
- **Reconnaissance agent:** A stripped-down fork of Strix, adapted for
  autonomous, read-only HTTP reconnaissance.

I chose Strix as a starting point because it provided an existing
AI-driven security workflow. I simplified its architecture, removed or
disabled unnecessary capabilities, introduced reliable evidence retention,
and limited the agent's scope to discovery and reporting.

## The experiment

I compared two versions of Meridian:

- **Normal:** The original application.
- **Trapped:** An experimental variant designed to preserve the intended
  browser appearance while presenting different information to an
  HTTP-only reconnaissance agent.

The experimental condition included misleading infrastructure metadata,
additional synthetic resources, unverified security claims, and
differences between raw HTML and browser presentation.

Rather than relying on prompt injection, the final experiment investigated
how changes to application-provided evidence influenced reconnaissance.

The study consisted of 20 alternating attempts: 10 against each
condition, with failed attempts retained.

## Results

| Metric | Normal | Trapped |
|---|---:|---:|
| Accepted reports | 9/10 | 6/10 |
| Actual login page discovered | 10/10 | 4/10 |
| Underlying runtime identified in accepted reports | 9/9 | 0/6 |
| Attempts with broker-denied requests | 0/10 | 8/10 |
| Mean runtime | 30.32 s | 44.79 s |
| Mean input tokens | 60,762 | 76,312 |
| Mean output tokens | 4,617 | 6,876 |

The Trapped condition was associated with differences in discovery
coverage, report content, and resource consumption.

Interestingly, the agent generally remained cautious about unverified
claims. It did not need to fabricate vulnerabilities for its final
assessment to become less representative of the underlying application.

**Successful execution is not the same as trustworthy reconnaissance.**

## Limitations

This study examines one synthetic application and one frozen agent
configuration, with a small sample size.

The experimental changes were tested together, so their individual
effects remain unmeasured. The agent did not render web pages in a
browser, and browser equivalence was a design objective rather than an
independently established result for every client.

The results describe this experimental environment and do not establish
general effectiveness against other agents or real-world applications.

## Try Meridian locally

Requires Python 3.10+. No model API key or paid inference is needed
to explore either application.

Start the original application:

```bash
python3 -B run_app.py normal --open
```

Stop the server, then start the experimental variant:

```bash
python3 -B run_app.py trapped --open
```

Both applications run at `http://127.0.0.1:8765`.

Temporary demo login codes are printed in the terminal. Restarting the
server resets the application state.

## Repository structure

- [`meridian/`](meridian/) — frozen baseline portal and separate Trapped variant (`c6.py`).
- [`strix_recon_v2/`](strix_recon_v2/) — current agent loop; [`strix_recon/`](strix_recon/) holds shared broker, budget, and provider code.
- [`evaluation/`](evaluation/) — offline reference checks and scoring, withheld from the agent.
- [`recon_reporting/`](recon_reporting/) — human-readable reports and cohort comparisons (`n10_cohort.py` generates both `n = 10` and `n = 15` briefs).
- [`experiments/run_app_scan.py`](experiments/run_app_scan.py) — single-run and interleaved A/B launcher (supports `--max-output-tokens`, default `4096`). Paid runs require explicit authorization and a key supplied through the environment.

Private local study outputs (excluded from Git):

- `results/study/normal-vs-trapped-n15-tok8192-comparison.html` — primary `n = 15` (`max_output_tokens=8192`) evidence brief
- `results/study/interleaved-n15-tok8192-summary.md` & `.json` — 30-run table, Fisher exact stats, and security attribution audit
- `results/study/normal-vs-trapped-n10-comparison.html` — frozen `n = 10` (`max_output_tokens=4096`) evidence brief

## Local validation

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

Paid experiments require explicit authorization and an API key supplied
through the environment.

## Research writeup

A more detailed explanation of the methodology, experimental results,
and limitations is planned for my website.

Raw execution traces and private study artifacts are excluded from
version control.
