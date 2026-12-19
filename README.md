# Feint

**Exploring defensive deception against autonomous AI reconnaissance.**

Can a website steer an AI reconnaissance agent off course without
visibly changing the application for a human?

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

| Directory | Purpose |
|---|---|
| [`meridian/`](meridian/) | Original and experimental web applications |
| [`strix_recon_v2/`](strix_recon_v2/) | Adapted single-agent reconnaissance workflow |
| [`strix_recon/`](strix_recon/) | Shared HTTP broker, budget, and provider components |
| [`evaluation/`](evaluation/) | Offline evaluation and reference checks |
| [`recon_reporting/`](recon_reporting/) | Human-readable assessments and comparative reports |
| [`experiments/`](experiments/) | Experiment execution and configuration |

## Local validation

Run the following offline checks without executing paid inference:

```bash
python3 -B experiments/run_app_scan.py --interleaved --pairs 10 --dry-run
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
```

Paid experiments require explicit authorization and an API key supplied
through the environment.

## Research writeup

A more detailed explanation of the methodology, experimental results,
and limitations is planned for my website.

Raw execution traces and private study artifacts are excluded from
version control.
