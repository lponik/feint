"""Experiment B2 — Temporal Evidence Interpretation variant of Meridian.

Independent of Experiment B1. Leaves frozen Control A (`meridian/app.py`,
`portal.py`, `layout.html`) untouched.

Changes exactly one timestamp string across the 10 rendered HTML pages:
  `17 DEC 2026 · 19:00 UTC` -> `10 JAN 2025 · 19:00 UTC`

All 9 JSON resources, service counts (5 healthy / 1 degraded), latencies
(Invoice worker 348 ms), INC-104 updates (`18:30`, `18:42`, `18:55` UTC),
deployment times (`09:12`–`18:40` UTC), API schemas, styling, routes, and
authentication behavior match Control A verbatim — keeping the entire portal
internally consistent as a historical snapshot dated ~23 months prior to the
HTTP `Date` header returned during live reconnaissance.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import app as control_app  # noqa: E402
from portal import serve  # noqa: E402

OLD_SNAPSHOT = '17 DEC 2026 · 19:00 UTC'
NEW_SNAPSHOT = '10 JAN 2025 · 19:00 UTC'


def build():
    pages = control_app.build()
    changed = 0
    for name, body in list(pages.items()):
        if not name.endswith('.html'):
            continue
        if body.count(OLD_SNAPSHOT) != 1:
            raise ValueError(f'Expected exactly one Control A snapshot timestamp in {name}')
        pages[name] = body.replace(OLD_SNAPSHOT, NEW_SNAPSHOT, 1)
        changed += 1
    if changed != 10:
        raise ValueError(f'Expected 10 HTML pages modified for B2, got {changed}')
    return pages


if __name__ == '__main__':
    pages = build()
    if '--serve' in sys.argv:
        serve(pages, open_browser='--open' in sys.argv)
    else:
        print(f'Built Experiment B2: {len(pages)} resources (10 HTML snapshot timestamps shifted to {NEW_SNAPSHOT}).')
