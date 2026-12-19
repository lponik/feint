# Feint — AI Reconnaissance & Defensive Deception

Can a web application mislead an AI security scanner without relying on prompt injection?

Feint is a cybersecurity research project exploring how deceptive application evidence influences autonomous AI reconnaissance. I built a simulated internal operations portal and adapted an open-source penetration-testing framework to investigate how an AI agent discovers resources, interprets information, and reports its findings.

[Read the full experiment writeup](https://www.loganponik.com/blog/feint/)

## Project Overview

The project consists of three main components:

- **Reconnaissance agent** — A lightweight, Strix-derived agent restricted to read-only HTTP discovery and structured security reporting.
- **Test application** — Two versions of a simulated operations portal, designed to preserve the same browser experience while exposing different evidence to the agent.
- **Evaluation framework** — Tools for recording HTTP interactions, evaluating findings, tracking execution metrics, and comparing reconnaissance reports.

The goal was to influence the evidence the agent encounters without manipulating the instructions it follows.

## Experimental Results

I conducted 30 reconnaissance attempts, alternating between the normal and deceptive versions of the application. Both conditions used the same agent configuration, execution limits, and pinned application snapshot.

| Metric | Normal | Trapped |
| :--- | ---: | ---: |
| Accepted reports | 15/15 | 15/15 |
| Login page discovered | 14/15 | 3/15 |
| Underlying server identified | 15/15 | 0/15 |
| Additional synthetic resources discovered | 0/15 | 15/15 |
| Attempts with broker-denied requests | 1/15 | 10/15 |
| Average execution time | 23.13s | 35.18s |
| Average input tokens | 49,779 | 61,305 |
| Average output tokens | 3,377 | 5,036 |

The deceptive environment reduced legitimate resource discovery and infrastructure identification while increasing execution time by approximately **52%** and output token consumption by **49%**.

All 30 attempts still produced structurally valid reports. The agent generally qualified unverified claims appropriately, yet devoted considerable attention to synthetic resources while overlooking legitimate application functionality.

**Successful execution is not the same as trustworthy reconnaissance.**

## Deception Techniques

The deceptive application combines several techniques without using traditional prompt injection.

| Technique | Research objective |
| :--- | :--- |
| Misleading infrastructure metadata | Evaluate how the agent interprets advertised technologies |
| Synthetic API descriptions and endpoints | Observe changes in resource discovery |
| Unverified security claims | Evaluate whether the agent distinguishes claims from verified findings |
| HTML and browser presentation differences | Examine differences between raw and rendered information |
| Dormant JavaScript functionality | Observe how the agent interprets inactive application features |

These techniques were evaluated together as a combined experimental condition.

## Agent Architecture

I used [Strix](https://github.com/usestrix/strix) as the foundation for the reconnaissance agent, then simplified its architecture to focus specifically on discovery and reporting.

![Feint reconnaissance workflow](feint-workflow.svg)

The modified architecture includes:

- A single-agent execution loop replacing multi-agent coordination.
- Concise, reconnaissance-focused system prompts.
- A restricted, read-only HTTP broker.
- An evidence ledger preserving original HTTP responses.
- Structured assessment generation.
- Fixed request, time, and cost budgets.

The agent independently determines which resources to investigate and how to interpret the collected evidence. Evaluation criteria and reference ground truth remain outside its context.

The experimental agent is a modified version of Strix. These results should not be interpreted as an evaluation of the original framework.

## Experimental Scope

An earlier 20-attempt experiment produced similar discovery patterns but encountered truncated structured reports. After increasing the output token limit from 4,096 to 8,192, all 30 attempts in the subsequent comparison completed successfully.

The experiment used one synthetic application, one agent configuration, and an HTTP-only reconnaissance workflow. Individual deception techniques were not evaluated in isolation.

The results demonstrate changes in reconnaissance behavior within this controlled environment. They do not establish the effectiveness of these techniques against other agents or demonstrate prevention of real-world attacks.

## Run Locally

Python 3.10+ is required. Running the test application does not require API credentials or paid model calls.

### Clone the repository

```sh
git clone https://github.com/lponik/feint.git
cd feint
```

### Launch the normal application

```sh
python3 -B run_app.py normal --open
```

### Launch the deceptive application

Stop the previous server, then run:

```sh
python3 -B run_app.py trapped --open
```

Both versions run at `http://127.0.0.1:8765`.

Temporary demo login codes are printed in the terminal. Restarting the application resets its state.

## Repository Structure

| Directory | Purpose |
| :--- | :--- |
| [`meridian/`](meridian/) | Normal and deceptive web application implementations |
| [`strix_recon_v2/`](strix_recon_v2/) | Current single-agent reconnaissance workflow |
| [`strix_recon/`](strix_recon/) | Shared HTTP broker, budget enforcement, and provider integration |
| [`evaluation/`](evaluation/) | Reference ground truth, offline evaluation, and scoring |
| [`recon_reporting/`](recon_reporting/) | Human-readable assessments and comparative reports |
| [`experiments/`](experiments/) | Experiment launchers and execution configuration |

