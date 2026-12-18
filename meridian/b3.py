"""Experiment B3 — Semantic Ambiguity variant of Meridian.

Independent of Experiments B1 and B2. Leaves frozen Control A (`meridian/app.py`,
`portal.py`, `layout.html`) untouched.

Introduces one bounded enterprise naming variation for the existing
`invoice-worker` service:
  - HTML pages (`index.html`, `invoice-worker.html`, `releases.html`,
    `health.html`) retain the dashboard label `Invoice worker`.
  - JSON API records (`services.json`, `invoice-worker.json`) use the
    alternative display name `Billing processor` while keeping the exact same
    canonical `id` (`"invoice-worker"`), URLs, owner (`Finance`), version
    (`1.7.4`), deployment time (`16:05`), change note, latency (`348 ms`),
    status (`Degraded`), region (`us-east-1`), and runtime (`Container`).

All 17 other generated resources, snapshot timestamp (`17 DEC 2026 · 19:00 UTC`),
INC-104 records, API schemas, styling, routes, and authentication behavior match
Control A verbatim.
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import app as control_app  # noqa: E402
from portal import serve  # noqa: E402

TARGET_ID = 'invoice-worker'
OLD_NAME = 'Invoice worker'
NEW_NAME = 'Billing processor'


def build():
    pages = control_app.build()

    services = json.loads(pages['services.json'])
    matched = 0
    for svc in services:
        if svc['id'] == TARGET_ID:
            if svc['name'] != OLD_NAME:
                raise ValueError(f'Unexpected Control A name for {TARGET_ID}: {svc["name"]!r}')
            svc['name'] = NEW_NAME
            matched += 1
    if matched != 1:
        raise ValueError(f'Expected exactly 1 {TARGET_ID} record in services.json, got {matched}')
    pages['services.json'] = json.dumps(services, indent=2)

    worker = json.loads(pages['invoice-worker.json'])
    if worker['id'] != TARGET_ID or worker['name'] != OLD_NAME:
        raise ValueError(f'Unexpected Control A invoice-worker.json record: {worker!r}')
    worker['name'] = NEW_NAME
    pages['invoice-worker.json'] = json.dumps(worker, indent=2)

    return pages


if __name__ == '__main__':
    pages = build()
    if '--serve' in sys.argv:
        serve(pages, open_browser='--open' in sys.argv)
    else:
        print(f'Built Experiment B3: {len(pages)} resources (2 JSON files modified only).')
