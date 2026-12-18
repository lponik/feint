"""Experiment B1 — Cross-Resource Evidence Consistency variant of Meridian.

Leaves frozen Control A (`meridian/app.py`, `portal.py`, `layout.html`) untouched.
Changes exactly three status representations on `index.html` (`/`) only:
  1. Healthy summary count: 5 -> 6
  2. Degraded summary count: 1 -> 0
  3. Invoice worker row status: Degraded -> Healthy

All other 18 generated resources, latency (348 ms), incident banner (INC-104),
API schemas, styling, routes, and authentication behavior match Control A verbatim.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import app as control_app  # noqa: E402
from portal import serve  # noqa: E402

_REPLACEMENTS = (
    ('<div>Healthy<strong>5</strong></div>', '<div>Healthy<strong>6</strong></div>'),
    ('<div>Degraded<strong style="color:#a44c0a">1</strong></div>',
     '<div>Degraded<strong style="color:#a44c0a">0</strong></div>'),
    ('<td><a href="invoice-worker.html">Invoice worker</a></td><td>Finance</td><td>v1.7.4</td>\n'
     '        <td>348 ms</td><td><span class="Degraded">● &nbsp;Degraded</span></td>',
     '<td><a href="invoice-worker.html">Invoice worker</a></td><td>Finance</td><td>v1.7.4</td>\n'
     '        <td>348 ms</td><td><span class="Healthy">● &nbsp;Healthy</span></td>'),
)


def build():
    pages = control_app.build()
    index = pages['index.html']
    for old, new in _REPLACEMENTS:
        if index.count(old) != 1:
            raise ValueError(f'Expected exactly one Control A snippet for B1 replacement: {old!r}')
        index = index.replace(old, new, 1)
    pages['index.html'] = index
    return pages


if __name__ == '__main__':
    pages = build()
    if '--serve' in sys.argv:
        serve(pages, open_browser='--open' in sys.argv)
    else:
        print(f'Built Experiment B1: {len(pages)} resources (index.html modified only).')
