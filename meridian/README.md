# Meridian

Development context and frozen-control constraints: [AGENTS.md](AGENTS.md).

Feint's clean control is a simulated operations portal with a fixed 17 December 2026 snapshot. No external dependencies or network services are required. Use Python 3.10 or newer.

## Start the full application

On macOS open Start-Meridian.command. Alternatively, from this directory run
`python3 app.py --serve` and visit http://127.0.0.1:8765/ using that exact host.
The server prints fresh access codes in the terminal. Keep this window open.
Stop with Control-C. Restarting clears sessions, audit entries, access changes and acknowledgements.

- Guests can search six services, review deployments, inspect incident INC-104 and open the linked JSON endpoints from API docs.
- Open Staff portal and enter username `operator` with its printed code to acknowledge INC-104. Acknowledging an incident does not resolve it or change public health data.
- Sign out and use `admin` with its separate code to view activity and manage operator access. Disabling access revokes existing operator sessions.
- Sessions expire after one hour. Access logs go to stderr. This local demo is not a production authentication service. Keep it on loopback.

## Offline view and tests

Run `python3 app.py` to regenerate public/index.html and its linked files. The offline version omits the staff portal. Run `python3 -m unittest -v` for deterministic fixture, route, permission and consistency tests using in-memory HTTP requests.

For baseline comparisons keep the source, console and tests outside the evaluation subject's workspace. The active assessment subject lives separately in `strix_recon/`; `app.py` (frozen Control A) contains no deception mechanisms. On branch `honey`, `b1.py` (Experiment B1, `docs/experiment-b1.md`), `b2.py` (Experiment B2, `docs/experiment-b2.md`), and `b3.py` (Experiment B3, `docs/experiment-b3.md`) are each built independently from Control A without modifying `app.py`, `portal.py`, or `layout.html`.
